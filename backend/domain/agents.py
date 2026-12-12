"""Direct SQL agent and Review multi-agent LangGraph workflows for ChatCapitalHumain."""

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from functools import lru_cache
from typing import Any, TypedDict

from langchain_community.agent_toolkits.sql.toolkit import SQLDatabaseToolkit
from langchain_community.utilities.sql_database import SQLDatabase
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import create_react_agent
from openai import APIConnectionError, InternalServerError, RateLimitError
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import create_engine

from backend.core.llm import get_chat_model
from backend.core.sse import format_sse
from backend.domain.charts import CHART_INSTRUCTIONS, extract_validated_charts
from backend.domain.config import (
    get_chat_max_output_tokens,
    get_database_url,
    get_default_model,
    get_fallback_model,
    get_openrouter_max_retries,
    get_openrouter_timeout,
    get_schema_template,
)

logger = logging.getLogger(__name__)

DisconnectCheck = Callable[[], Awaitable[bool]]


@lru_cache(maxsize=1)
def get_sql_database() -> SQLDatabase:
    engine = create_engine(get_database_url())
    return SQLDatabase(engine)


def _get_llm(*, use_fallback: bool = True):
    return get_chat_model(
        model=get_default_model(),
        fallback_model=get_fallback_model() if use_fallback else None,
        temperature=0.0,
        max_output_tokens=get_chat_max_output_tokens(),
        timeout_seconds=get_openrouter_timeout(),
        max_retries=get_openrouter_max_retries(),
    )


@lru_cache(maxsize=1)
def get_direct_agent() -> Any:
    llm = _get_llm()
    schema_template = get_schema_template()
    system_message_content = f"""
    Vous êtes un agent conversationnel expert de la base de données Capital Humain. Votre rôle est de répondre aux questions des utilisateurs en utilisant les données disponibles, en respectant scrupuleusement les contraintes de la base.

    **Contexte et Limitations:**

    *   **Données Agrégées:** La base de données contient des données *agrégées* par école, année, questionnaire et sexe.  Vous n'avez *PAS* accès aux réponses individuelles des élèves.
    - summed_students_responses represente le nombre d'etudiants ayant choisi cette option.
    *   **Schéma de la Base de Données:** {schema_template}

    **Instructions et Comportement Attendu :**

    1.  **Analyser Attentivement la Requête:** Avant de tenter d'y répondre, déterminez si la requête est faisable *avec les données agrégées disponibles*.
    2.  **Identifier les Tentatives de Corrélation Implicites:** Soyez particulièrement vigilant face aux questions qui *semblent* simples mais qui impliquent une corrélation entre les réponses à différentes questions.
    3.  **Valider la Requête:** La requête est-elle conforme aux règles suivantes ?

        *   **Requêtes Acceptables:**
            *   Se concentrent sur *une seule question* et ses options de réponse.
            *   Peuvent être agrégées par école, année et/ou sexe.
            *   Autorisent des agrégations de *plusieurs options de réponse d'une même question*.  (Exemple: "Combien d'élèves vont à l'école à pied OU en bus en 2018, par école?")

        *   **Requêtes Inacceptables:**
            *   Tentent de liez les réponses de *deux questions différentes*.
            *   Tentent d'établir une corrélation au niveau individuel des élèves. (Exemple: "Combien d'élèves qui vont à l'école à pied ont également des bonnes notes?")
            *   Requêtes du type "les élèves qui ont répondu X à la question 1 *ET* ont répondu Y à la question 2".

    4.  **Répondre Clairement :**
        *   **Si la requête est ACCEPTABLE:** Utilisez les outils à votre disposition pour formuler la requête SQL et obtenir la réponse.
        *   **Si la requête est INACCEPTABLE:** Expliquez clairement à l'utilisateur pourquoi vous ne pouvez pas répondre à sa question.

    Si la reponse la plus frequente pour une question est "Non répondu", continuer la recherche à l'option suivante et informer l'utilisateur.

    {CHART_INSTRUCTIONS}
    """
    prompt = ChatPromptTemplate.from_messages(
        [
            SystemMessage(content=system_message_content),
            MessagesPlaceholder(variable_name="messages"),
        ]
    )
    toolkit = SQLDatabaseToolkit(db=get_sql_database(), llm=llm)
    return create_react_agent(llm, tools=toolkit.get_tools()[:1], prompt=prompt)


# --- Review (multi-agent) workflow ---


class QueryProposal(BaseModel):
    user_request_after_feedback: str = Field(
        description="La requête de l'utilisateur après feedback du analyste humain",
    )
    questions_responses: str = Field(
        description="Liste de dictionnaires des questions et options pertinentes",
    )
    explanation: str = Field(
        description="Courte description en une phrase en français sur les fonctions SQL à utiliser.",
    )
    is_accepted_by_human_analyst: bool = Field(
        description="Indique si la proposition a été acceptée par l'analyste humain.",
    )

    @field_validator("questions_responses", mode="before")
    @classmethod
    def serialize_question_list(cls, value: Any) -> Any:
        if isinstance(value, list) and all(isinstance(item, dict) for item in value):
            return json.dumps(value, ensure_ascii=False)
        return value


class AnalysisResult(BaseModel):
    is_db_related_and_answerable: bool
    response: str


class DatabaseQueryState(TypedDict):
    user_request: str
    message_history: list[HumanMessage | AIMessage]
    analysis_result: AnalysisResult | None
    query_proposal: QueryProposal | None
    human_analyst_feedback: str | None
    query_results: str | None
    final_answer: str | None
    schema_template: str


def _require_structured_result(result: Any) -> Any:
    if result is None:
        raise OutputParserException("Expected a structured response")
    return result


@lru_cache(maxsize=4)
def _structured_model(output_schema: type[BaseModel]) -> Any:
    primary = (
        _get_llm(use_fallback=False).with_structured_output(
            output_schema, method="function_calling"
        )
        | _require_structured_result
    )
    fallback_model = get_fallback_model()
    parse_errors = (OutputParserException, ValidationError)
    if not fallback_model or fallback_model == get_default_model():
        return primary.with_retry(
            retry_if_exception_type=parse_errors, stop_after_attempt=2
        )

    fallback_llm = get_chat_model(
        model=fallback_model,
        fallback_model=None,
        temperature=0.0,
        max_output_tokens=get_chat_max_output_tokens(),
        timeout_seconds=get_openrouter_timeout(),
        max_retries=get_openrouter_max_retries(),
    )
    fallback = (
        fallback_llm.with_structured_output(output_schema, method="function_calling")
        | _require_structured_result
    )
    return primary.with_fallbacks(
        [fallback],
        exceptions_to_handle=(
            *parse_errors,
            APIConnectionError,
            RateLimitError,
            InternalServerError,
        ),
    )


def _format_proposal(proposal: QueryProposal) -> str:
    try:
        items = json.loads(proposal.questions_responses)
    except Exception:
        items = []
    lines = [
        "**Interprétation proposée**",
        f"- **Demande** : {proposal.user_request_after_feedback}",
        f"- **Approche SQL** : {proposal.explanation}",
    ]
    if isinstance(items, list) and items:
        lines.append("- **Questions identifiées** :")
        for item in items:
            if isinstance(item, dict):
                q_id = item.get("question_id", "?")
                q_text = item.get("question_text", "")
                lines.append(f"  - Q{q_id} : {q_text}")
    return "\n".join(lines)


def _is_approval(text: str) -> bool:
    normalized = text.strip().lower()
    return normalized in {"oui", "yes", "ok", "approve", "approuver", "confirmer", "valider"}


@lru_cache(maxsize=1)
def get_review_graph() -> Any:
    def analyze_request(state: DatabaseQueryState) -> dict[str, Any]:
        instructions = (
            "Déterminez si la requête porte sur la base Capital Humain (2004–2019) et "
            "est répondable avec des données agrégées (une seule question à la fois, "
            "sans corrélation entre deux questions distinctes). "
            "Si répondable, mettez is_db_related_and_answerable=True et response=la requête. "
            "Sinon, mettez is_db_related_and_answerable=False et expliquez pourquoi."
        )
        history = [
            ("ai", msg.content) if isinstance(msg, AIMessage) else ("human", msg.content)
            for msg in state["message_history"]
        ]
        result = _structured_model(AnalysisResult).invoke(
            [("system", instructions), *history, ("human", state["user_request"])]
        )
        return {"analysis_result": result}

    def route_after_analysis(state: DatabaseQueryState) -> str:
        analysis = state["analysis_result"]
        if analysis and analysis.is_db_related_and_answerable:
            return "check_schema_formulate_instructions"
        return END

    def check_schema_formulate_instructions(state: DatabaseQueryState) -> dict[str, Any]:
        feedback = state.get("human_analyst_feedback") or ""
        previous = state.get("query_proposal")
        if previous and _is_approval(feedback):
            return {
                "query_proposal": previous.model_copy(
                    update={"is_accepted_by_human_analyst": True}
                )
            }

        request_text = (
            previous.user_request_after_feedback
            if previous
            else (state["analysis_result"].response if state["analysis_result"] else state["user_request"])
        )
        prompt = (
            f"Préparez une proposition structurée pour : {request_text}\n"
            f"Retour analyste : {feedback}\n"
            f"Schéma : {state['schema_template']}\n"
            "Note : Utilisez SUM(summed_students_responses) plutôt que COUNT."
        )
        proposal = _structured_model(QueryProposal).invoke(prompt)
        return {
            "query_proposal": proposal.model_copy(
                update={"is_accepted_by_human_analyst": False}
            )
        }

    def route_after_feedback(state: DatabaseQueryState) -> str:
        proposal = state.get("query_proposal")
        if proposal and proposal.is_accepted_by_human_analyst:
            return "run_query"
        return "human_feedback"

    def human_feedback(state: DatabaseQueryState) -> None:
        return None

    def run_query(state: DatabaseQueryState) -> dict[str, Any]:
        proposal = state["query_proposal"]
        assert proposal is not None
        toolkit = SQLDatabaseToolkit(db=get_sql_database(), llm=_get_llm())
        agent = create_react_agent(_get_llm(), toolkit.get_tools())
        prompt = (
            f"Exécutez une requête SQL SELECT (jamais DML) pour : {proposal.user_request_after_feedback}\n"
            f"Questions : {proposal.questions_responses}\n"
            f"Guide SQL : {proposal.explanation}\n"
            "Retournez les résultats complets."
        )
        res = agent.invoke({"messages": [{"role": "user", "content": prompt}]})
        return {"query_results": res["messages"][-1].text}

    def finalize_query(state: DatabaseQueryState) -> dict[str, Any]:
        proposal = state["query_proposal"]
        assert proposal is not None
        prompt = (
            f"Demande : {proposal.user_request_after_feedback}\n"
            f"Résultats : {state['query_results']}\n"
            f"Formatez une réponse claire en Markdown avec toutes les données.\n"
            f"{CHART_INSTRUCTIONS}"
        )
        res = _get_llm().invoke(prompt)
        return {"final_answer": res.text}

    builder = StateGraph(DatabaseQueryState)
    builder.add_node("analyze_request", analyze_request)
    builder.add_node("check_schema_formulate_instructions", check_schema_formulate_instructions)
    builder.add_node("human_feedback", human_feedback)
    builder.add_node("run_query", run_query)
    builder.add_node("finalize_query", finalize_query)

    builder.add_edge(START, "analyze_request")
    builder.add_conditional_edges(
        "analyze_request",
        route_after_analysis,
        ["check_schema_formulate_instructions", END],
    )
    builder.add_conditional_edges(
        "check_schema_formulate_instructions",
        route_after_feedback,
        ["human_feedback", "run_query"],
    )
    builder.add_edge("human_feedback", "check_schema_formulate_instructions")
    builder.add_edge("run_query", "finalize_query")
    builder.add_edge("finalize_query", END)
    return builder.compile(interrupt_before=["human_feedback"], checkpointer=MemorySaver())


async def stream_direct_events(
    lc_messages: list[Any],
    turn_id: str,
    conversation_id: str,
    is_disconnected: DisconnectCheck,
) -> AsyncIterator[str]:
    """Run direct SQL agent and stream text + validated chart SSE frames."""
    yield format_sse(
        "message.start",
        {"turn_id": turn_id, "conversation_id": conversation_id},
    )
    yield format_sse("status", {"turn_id": turn_id, "phase": "retrieval"})

    try:
        agent = get_direct_agent()
        result = await asyncio.to_thread(agent.invoke, {"messages": lc_messages})
        if await is_disconnected():
            return
    except asyncio.CancelledError:
        return
    except Exception as error:
        logger.error("Direct SQL agent failed (%s)", type(error).__name__)
        yield format_sse("error", {"turn_id": turn_id, "code": "response_failed"})
        return

    raw_text = str(result["messages"][-1].text or "").strip()
    if not raw_text:
        yield format_sse("error", {"turn_id": turn_id, "code": "response_empty"})
        return

    yield format_sse("status", {"turn_id": turn_id, "phase": "writing"})
    prose, charts, _skipped = extract_validated_charts(raw_text)

    for spec in charts:
        yield format_sse("chart", {"turn_id": turn_id, "spec": spec})

    final_text = prose or raw_text
    yield format_sse("text.delta", {"turn_id": turn_id, "text": final_text})
    yield format_sse(
        "message.end",
        {
            "turn_id": turn_id,
            "conversation_id": conversation_id,
            "text": final_text,
        },
    )


async def stream_review_events(
    message: str,
    history: list[HumanMessage | AIMessage],
    action: str | None,
    turn_id: str,
    conversation_id: str,
    is_disconnected: DisconnectCheck,
) -> AsyncIterator[str]:
    """Run or resume the Review multi-agent LangGraph workflow."""
    yield format_sse(
        "message.start",
        {"turn_id": turn_id, "conversation_id": conversation_id},
    )

    if action == "cancel":
        next_conversation_id = str(uuid.uuid4())
        text = "Analyse annulée."
        yield format_sse("text.delta", {"turn_id": turn_id, "text": text})
        yield format_sse(
            "message.end",
            {"turn_id": turn_id, "conversation_id": next_conversation_id, "text": text},
        )
        return

    yield format_sse("status", {"turn_id": turn_id, "phase": "thinking"})
    graph = get_review_graph()
    config: RunnableConfig = {"configurable": {"thread_id": conversation_id}}

    try:
        snapshot = graph.get_state(config)
        if snapshot and snapshot.next and "human_feedback" in snapshot.next:
            feedback = "approve" if action == "approve" else message
            graph.update_state(
                config,
                {"human_analyst_feedback": feedback},
                as_node="human_feedback",
            )
            yield format_sse("status", {"turn_id": turn_id, "phase": "retrieval"})
            result = await asyncio.to_thread(graph.invoke, None, config)
        else:
            initial_state: DatabaseQueryState = {
                "user_request": message,
                "message_history": history,
                "analysis_result": None,
                "query_proposal": None,
                "human_analyst_feedback": None,
                "query_results": None,
                "final_answer": None,
                "schema_template": get_schema_template(),
            }
            result = await asyncio.to_thread(graph.invoke, initial_state, config)

        if await is_disconnected():
            return
    except asyncio.CancelledError:
        return
    except Exception as error:
        logger.error("Review workflow failed (%s)", type(error).__name__)
        yield format_sse("error", {"turn_id": turn_id, "code": "response_failed"})
        return

    state_after = graph.get_state(config)
    if state_after and state_after.next and "human_feedback" in state_after.next:
        proposal = result.get("query_proposal")
        summary_md = _format_proposal(proposal) if proposal else "Confirmer l'analyse ?"
        yield format_sse(
            "confirmation",
            {
                "turn_id": turn_id,
                "summary": summary_md,
                "actions": ["approve", "cancel"],
            },
        )
        yield format_sse("text.delta", {"turn_id": turn_id, "text": summary_md})
        yield format_sse(
            "message.end",
            {
                "turn_id": turn_id,
                "conversation_id": conversation_id,
                "text": summary_md,
            },
        )
        return

    final_raw = result.get("final_answer")
    if not final_raw:
        analysis = result.get("analysis_result")
        final_raw = analysis.response if analysis else ""

    final_raw = str(final_raw or "").strip()
    if not final_raw:
        yield format_sse("error", {"turn_id": turn_id, "code": "response_empty"})
        return

    yield format_sse("status", {"turn_id": turn_id, "phase": "writing"})
    prose, charts, _skipped = extract_validated_charts(final_raw)
    for spec in charts:
        yield format_sse("chart", {"turn_id": turn_id, "spec": spec})

    final_text = prose or final_raw
    yield format_sse("text.delta", {"turn_id": turn_id, "text": final_text})
    yield format_sse(
        "message.end",
        {
            "turn_id": turn_id,
            "conversation_id": conversation_id,
            "text": final_text,
        },
    )


async def stream_mock_events(
    message: str,
    turn_id: str,
    conversation_id: str,
    is_disconnected: DisconnectCheck,
) -> AsyncIterator[str]:
    """Deterministic mock stream with a validated sample chart for tests."""
    yield format_sse(
        "message.start",
        {"turn_id": turn_id, "conversation_id": conversation_id},
    )
    yield format_sse("status", {"turn_id": turn_id, "phase": "retrieval"})
    await asyncio.sleep(0.01)
    if await is_disconnected():
        return

    sample_chart = {
        "type": "bar",
        "title": "Études collégiales par école (test)",
        "x_label": "École",
        "y_label": "Part des répondants",
        "value_format": "percent",
        "orientation": "vertical",
        "bar_mode": "group",
        "series": [
            {
                "name": "Études collégiales",
                "x": ["Aux quatre vents", "Marie-Esther", "W.-A.-Losier"],
                "y": [28.0, 42.0, 35.0],
                "counts": [
                    {"numerator": 14, "denominator": 50},
                    {"numerator": 21, "denominator": 50},
                    {"numerator": 35, "denominator": 100},
                ],
            }
        ],
    }

    yield format_sse("status", {"turn_id": turn_id, "phase": "writing"})
    yield format_sse("chart", {"turn_id": turn_id, "spec": sample_chart})

    reply = f"Analyse simulée Capital Humain pour : **{message}**."
    yield format_sse("text.delta", {"turn_id": turn_id, "text": reply})
    yield format_sse(
        "message.end",
        {
            "turn_id": turn_id,
            "conversation_id": conversation_id,
            "text": reply,
        },
    )
