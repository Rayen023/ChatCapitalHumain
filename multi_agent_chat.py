import os
import uuid

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from config import Config
from utils.charts import display_assistant_message

# Import utilities
from utils.chat_session import (
    LEGACY_WELCOME,
    REVIEW_CHAT,
    composer_key,
    reviewed_question,
    stage_question,
)
from utils.database import save_chat_logs
from utils.graph_classes import DatabaseQueryState, graph
from utils.st_callable_util import get_streamlit_cb
from utils.utils import format_response, logger

# Application constants
APP_TITLE = "Capital Humain"
APP_ICON_PATH = "images/deer.png"
USER_AVATAR_PATH = "images/avataruser.png"
SCHEMA_TEMPLATE_PATH = os.path.join("utils", "schema_template.txt")
DEBUGGING = Config.is_debugging()


@st.cache_data
def load_schema_template():
    with open(SCHEMA_TEMPLATE_PATH, "r", encoding="utf-8") as file:
        return file.read()


def display_multi_assistant(content, index):
    container = st.chat_message("assistant", avatar=APP_ICON_PATH)
    history = st.session_state[REVIEW_CHAT]
    question = reviewed_question(history, index)
    display_assistant_message(
        container, content, key=f"multi-{index}", inline=False, messages_key=REVIEW_CHAT,
        question=question,
    )


def display_chat_history():
    """Display the chat history."""

    for index, message in enumerate(st.session_state["messages"]):
        if isinstance(message, AIMessage):
            if index == 0 and message.text == LEGACY_WELCOME:
                continue
            display_multi_assistant(message.text, index)
        elif isinstance(message, HumanMessage):
            st.chat_message("user", avatar=USER_AVATAR_PATH).write(message.content)
    total_words = sum(
        len(message.text.split()) for message in st.session_state["messages"]
    )
    if total_words > 2000:
        st.warning(
            "⚠️ Attention: La conversation devient trop longue. Le contexte des modèles LLM est limité et plus la conversation s'allonge et aborde des sujets divers, plus la qualité des réponses risque de se dégrader. Veuillez envisager de démarrer une nouvelle conversation. Vous pourrez recharger celle-ci à tout moment depuis la barre latérale une fois connecté."
        )


def process_graph_event(event):
    """Process events from the graph stream and update UI accordingly."""
    history = st.session_state["messages"]
    if event.get("analyze_request"):
        analysis_result = event["analyze_request"]["analysis_result"]
        if not analysis_result.is_db_related_and_answerable:
            response = analysis_result.response
            history.append(AIMessage(content=response))
            display_multi_assistant(response, len(history) - 1)

    elif event.get("check_schema_formulate_instructions"):
        query_proposal = event["check_schema_formulate_instructions"]["query_proposal"]
        if not query_proposal.is_accepted_by_human_analyst:

            response = format_response(query_proposal)
            history.append(AIMessage(content=response))
            display_multi_assistant(response, len(history) - 1)

            st.session_state["in_human_feedback_state"] = True
            st.session_state["multi_review_request"] = query_proposal.user_request_after_feedback

    elif event.get("finalize_query"):
        final_answer = event["finalize_query"]["final_answer"]
        if not final_answer.strip():
            raise ValueError("Multi-agent workflow produced no response")
        history.append(AIMessage(content=final_answer))
        st.session_state["in_human_feedback_state"] = False
        display_multi_assistant(final_answer, len(history) - 1)


def add_button_response(text):
    st.session_state.pop("historical_review", None)
    st.session_state.pop("multi_editing_review", None)
    st.session_state[REVIEW_CHAT].append(HumanMessage(content=text))


def edit_review():
    st.session_state["multi_editing_review"] = True
    stage_question(REVIEW_CHAT, st.session_state.get("multi_review_request", ""))


def cancel_review():
    st.session_state.pop("in_human_feedback_state", None)
    st.session_state.pop("multi_review_request", None)
    st.session_state.pop("multi_editing_review", None)
    st.session_state.pop("multi_response_failure", None)
    st.session_state[composer_key(REVIEW_CHAT)] = ""
    # The saved conversation stays open. Future turns start with a fresh graph checkpoint.
    st.session_state["multi_graph_thread_id"] = str(uuid.uuid4())
    st.session_state[REVIEW_CHAT].append(AIMessage(content="Analyse annulée."))
    if not DEBUGGING and st.user.get("email"):
        save_chat_logs(REVIEW_CHAT)


def display_feedback_buttons():
    st.info("Votre validation est attendue avant de lancer l’analyse.")
    run, edit, cancel = st.columns(3)
    run.button(
        "Lancer l’analyse",
        on_click=add_button_response,
        args=("Oui, c’est correct.",),
        type="primary",
        width="stretch",
    )
    edit.button("Modifier la demande", on_click=edit_review, width="stretch")
    cancel.button("Annuler", on_click=cancel_review, width="stretch")
    with st.expander("Autres options"):
        st.button(
            "Chercher des questions similaires",
            on_click=add_button_response,
            args=("Rechercher des questions similaires qui pourraient répondre à ma demande.",),
        )
    if st.session_state.get("multi_editing_review"):
        st.caption("Modifiez la demande dans le champ de message, puis envoyez-la pour revoir l’interprétation.")


def retry_last_question():
    st.session_state["multi_response_failure"]["retry"] = True


def run_turn(message, resume=False):
    history = st.session_state["messages"]
    graph_thread = st.session_state.get("multi_graph_thread_id", st.session_state["thread_id"])
    config: RunnableConfig = {"configurable": {"thread_id": graph_thread}}
    reviewing = st.session_state.get("in_human_feedback_state", False)
    if DEBUGGING:
        config["callbacks"] = [get_streamlit_cb(st.empty())]

    try:
        with st.spinner("Réflexion en cours...", show_time=True):
            schema_template = load_schema_template()
            input_data: DatabaseQueryState | None = None
            if not resume:
                if reviewing:
                    graph.update_state(
                        config,
                        {
                            "human_analyst_feedback": message.content,
                            "schema_template": schema_template,
                        },
                        as_node="human_feedback",
                    )
                else:
                    input_data = {
                        "user_request": message.content,
                        "message_history": history,
                        "schema_template": schema_template,
                        "query_proposal": None,
                        "human_analyst_feedback": None,
                        "query_results": None,
                        "final_answer": None,
                        "analysis_result": None,
                    }
            for event in graph.stream(input_data, config=config, stream_mode="updates"):
                process_graph_event(event)
            if history[-1] is message:
                raise ValueError("Multi-agent workflow did not respond to the latest message")
    except Exception as error:
        logger.error("Multi-agent turn failed (%s)", type(error).__name__)
        resume = False
        results_ready = False
        try:
            snapshot = graph.get_state(config)
            input_history = snapshot.values.get("message_history") or []
            if reviewing:
                started = snapshot.values.get("human_analyst_feedback") == message.content
            else:
                started = bool(input_history and input_history[-1].id == message.id)
            resume = bool(started and snapshot.next and snapshot.next != ("human_feedback",))
            results_ready = bool(resume and snapshot.values.get("query_results"))
        except Exception as checkpoint_error:
            logger.error("Workflow checkpoint lookup failed (%s)", type(checkpoint_error).__name__)
        st.session_state["multi_response_failure"] = {
            "message_id": message.id,
            "resume": resume,
            "results_ready": results_ready,
        }
        return

    st.session_state.pop("multi_response_failure", None)
    if not DEBUGGING and st.user.get("email"):
        save_chat_logs(REVIEW_CHAT)


prompt = st.session_state.pop("survey_prompt", None)
display_chat_history()

if not prompt and (request := st.session_state.get("historical_review")):
    st.info("Cette interprétation enregistrée est inactive. Relisez la demande avant de la renvoyer.")
    st.button("Reprendre la demande", on_click=stage_question, args=(REVIEW_CHAT, request))

if prompt:
    add_button_response(prompt)
    st.chat_message("user", avatar=USER_AVATAR_PATH).write(prompt)

last_message = st.session_state["messages"][-1]
if isinstance(last_message, HumanMessage):
    if last_message.id is None:
        last_message.id = str(uuid.uuid4())
    failure = st.session_state.get("multi_response_failure", {})
    if failure.get("message_id") != last_message.id:
        run_turn(last_message)
    elif failure.get("retry"):
        run_turn(last_message, resume=failure["resume"])
    failure = st.session_state.get("multi_response_failure")
    if failure:
        if failure["results_ready"]:
            st.warning("Les données ont été récupérées. La présentation de la réponse a échoué.")
            retry_label = "Réessayer la présentation"
        else:
            st.warning("L’analyse n’a pas abouti. Votre demande est toujours dans la conversation.")
            retry_label = "Relancer l’analyse"
        st.button(retry_label, on_click=retry_last_question)
        if st.session_state.get("in_human_feedback_state"):
            st.button("Annuler l’analyse", on_click=cancel_review)
        else:
            st.button("Modifier la question", on_click=stage_question, args=(REVIEW_CHAT, last_message.text))

if st.session_state.get("in_human_feedback_state") and isinstance(
    st.session_state["messages"][-1], AIMessage
):
    display_feedback_buttons()
