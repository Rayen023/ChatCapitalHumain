import os
import uuid

import streamlit as st
from config import Config

APP_TITLE = "Capital Humain"
APP_ICON_PATH = "images/deer.png"


from langchain_core.messages import AIMessage, HumanMessage

# Import utilities
from utils.database import save_chat_logs
from utils.graph_classes import graph
from utils.st_callable_util import get_streamlit_cb
from utils.utils import add_visualization_buttons_to_message, format_response, logger

# Application constants
USER_AVATAR_PATH = "images/avataruser.png"
WELCOME_MESSAGE = "Comment puis-je vous aider ? | How can I help you ?"
SCHEMA_TEMPLATE_PATH = os.path.join("utils", "schema_template.txt")
DEBUGGING = Config.is_debugging()


@st.cache_data
def load_schema_template():
    with open(SCHEMA_TEMPLATE_PATH, "r", encoding="utf-8") as file:
        return file.read()


def display_chat_history():
    """Display the chat history."""

    for message in st.session_state["messages"]:
        if isinstance(message, AIMessage):
            add_visualization_buttons_to_message(st.empty(), message.content)
        elif isinstance(message, HumanMessage):
            st.chat_message("user", avatar=USER_AVATAR_PATH).write(message.content)
    total_words = sum(
        len(message.content.split()) for message in st.session_state["messages"]
    )
    if total_words > 2000:
        st.warning(
            "⚠️ Attention: La conversation devient trop longue. Le contexte des modèles LLM est limité et plus la conversation s'allonge et aborde des sujets divers, plus la qualité des réponses risque de se dégrader. Veuillez envisager de démarrer une nouvelle conversation. Vous pourrez recharger celle-ci à tout moment depuis la barre latérale une fois connecté."
        )


def process_graph_event(event, response_placeholder):
    """Process events from the graph stream and update UI accordingly."""
    if event.get("analyze_request"):
        analysis_result = event["analyze_request"]["analysis_result"]
        if not analysis_result.is_db_related_and_answerable:
            response = analysis_result.response
            st.session_state["messages"].append(AIMessage(content=response))
            add_visualization_buttons_to_message(response_placeholder, response)

    elif event.get("check_schema_formulate_instructions"):
        query_proposal = event["check_schema_formulate_instructions"]["query_proposal"]
        if not query_proposal.is_accepted_by_human_analyst:

            response = format_response(query_proposal)
            st.session_state["messages"].append(AIMessage(content=response))
            add_visualization_buttons_to_message(response_placeholder, response)

            st.session_state["in_human_feedback_state"] = True

    elif event.get("finalize_query"):
        final_answer = event["finalize_query"]["final_answer"]
        if not final_answer.strip():
            raise ValueError("Multi-agent workflow produced no response")
        st.session_state["messages"].append(AIMessage(content=final_answer))
        st.session_state["in_human_feedback_state"] = False
        add_visualization_buttons_to_message(response_placeholder, final_answer)


def display_feedback_buttons():
    col1, col2 = st.columns(2)
    with col1:
        st.button(
            "Oui/Correct",
            on_click=add_button_response,
            args=("Oui, c'est correct.",),
            key="yes_button",
            width="stretch",
        )
    with col2:
        st.button(
            "Rechercher des questions similaires",
            on_click=add_button_response,
            args=(
                "Rechercher des questions similaires qui pourraient également répondre à ma demande.",
            ),
            key="search_similar",
            width="stretch",
        )


def add_button_response(button_str):
    """Add the button response as a user message"""
    st.session_state["messages"].append(HumanMessage(content=button_str))


def retry_last_question():
    st.session_state["multi_response_failure"]["retry"] = True


def run_turn(message, resume=False):
    history = st.session_state["messages"]
    config = {"configurable": {"thread_id": st.session_state["thread_id"]}}
    response_placeholder = st.empty()
    if DEBUGGING:
        config["callbacks"] = [get_streamlit_cb(st.empty())]

    try:
        with st.spinner("Réflexion en cours...", show_time=True):
            schema_template = load_schema_template()
            input_data = None
            if not resume:
                if st.session_state.get("in_human_feedback_state"):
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
                process_graph_event(event, response_placeholder)
            if history[-1] is message:
                raise ValueError("Multi-agent workflow did not respond to the latest message")
    except Exception as error:
        logger.error("Multi-agent turn failed (%s)", type(error).__name__)
        resume = False
        try:
            snapshot = graph.get_state(config)
            input_history = snapshot.values.get("message_history") or []
            if st.session_state.get("in_human_feedback_state"):
                started = snapshot.values.get("human_analyst_feedback") == message.content
            else:
                started = bool(input_history and input_history[-1].id == message.id)
            resume = bool(started and snapshot.next and snapshot.next != ("human_feedback",))
        except Exception as checkpoint_error:
            logger.error("Workflow checkpoint lookup failed (%s)", type(checkpoint_error).__name__)
        st.session_state["multi_response_failure"] = {
            "message_id": message.id,
            "resume": resume,
        }
        return

    st.session_state.pop("multi_response_failure", None)
    if not DEBUGGING and st.user.get("email"):
        save_chat_logs("messages")


# Display logo
st.logo(
    APP_ICON_PATH,
    icon_image=APP_ICON_PATH,
    size="large",
)

display_chat_history()

prompt = st.chat_input("Message ChatCapitalHumain...")
if prompt:
    st.session_state["messages"].append(HumanMessage(content=prompt))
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
    if st.session_state.get("multi_response_failure"):
        st.warning("La réponse n'a pas pu être générée. Veuillez réessayer.")
        st.button("Réessayer", on_click=retry_last_question)

if st.session_state.get("in_human_feedback_state") and isinstance(
    st.session_state["messages"][-1], AIMessage
):
    display_feedback_buttons()
