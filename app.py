import asyncio
import uuid
from functools import wraps

import streamlit as st
from config import Config

APP_TITLE = "Capital Humain"
APP_ICON_PATH = "images/deer.png"

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON_PATH,
)


from langchain_core.messages import AIMessage, HumanMessage

from utils.schema import show_questions_in_sidebar, show_schema_in_sidebar
from utils.sidebar import enable_login
from utils.sidebar_search import search_documents, search_questions


# Constants (kept outside of functions for cleaner code)
WELCOME_MESSAGE = "Comment puis-je vous aider ? | How can I help you ?"
USER_AVATAR_PATH = "images/avataruser.png"
DEBUGGING = Config.is_debugging()


# Initialize session state variables
def initialize_session_state():
    if "initialized" not in st.session_state:
        if "single_messages" not in st.session_state:
            st.session_state["single_messages"] = [AIMessage(content=WELCOME_MESSAGE)]

        if "messages" not in st.session_state:
            st.session_state["messages"] = [AIMessage(content=WELCOME_MESSAGE)]

        if "thread_id" not in st.session_state:
            st.session_state["thread_id"] = str(uuid.uuid4())

        st.session_state["initialized"] = True


def reset_chat_history():
    st.session_state["single_messages"] = [AIMessage(content=WELCOME_MESSAGE)]
    st.session_state["messages"] = [AIMessage(content=WELCOME_MESSAGE)]
    st.session_state["thread_id"] = str(uuid.uuid4())

    for key in (
        "in_human_feedback_state",
        "multi_response_failure",
        "single_agent_context",
        "single_response_failed",
    ):
        st.session_state.pop(key, None)


def toggle_debug_panel():
    """Toggle the visibility of the debug panel."""
    st.session_state["show_debug_panel"] = not st.session_state.get(
        "show_debug_panel", False
    )


# Async wrapper for streamlit
def to_async(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        return await func(*args, **kwargs)

    return wrapper


def process_example_question(is_single_agent: bool):
    if "_example_question" in st.session_state:
        example_q = st.session_state["_example_question"]

        if is_single_agent:
            st.session_state["single_messages"].append(HumanMessage(content=example_q))
            st.session_state.pop("single_response_failed", None)
        else:
            st.session_state["messages"].append(HumanMessage(content=example_q))

        del st.session_state["_example_question"]


def get_sidebar_info(is_single_agent: bool):
    if is_single_agent:
        return "Chatbot utilisant un single agent pour l'interrogation du dataset 'Capital Humain' et la réponse aux questions posées."
    return "Chatbot utilisant une architecture multi-agent LangGraph avec human-in-the-loop pour l'interrogation du dataset 'Capital Humain' et la visualisation des workflows sous forme de graphs."


# Main function to run the app
def main():
    # Initialize session state
    initialize_session_state()

    # Page navigation
    single_agent_page = st.Page("single_agent_chat.py", title="Single Agent")
    multi_agent_page = st.Page("multi_agent_chat.py", title="Langgraph : Multi Agents")
    pages = {
        "CapitalHumain Agents": [
            single_agent_page,
            multi_agent_page,
        ],
    }
    pg = st.navigation(pages)
    is_single_agent = pg == single_agent_page

    # Process example questions if they exist
    process_example_question(is_single_agent)

    # Create sidebar
    with st.sidebar:
        if not DEBUGGING:
            enable_login("single_messages" if is_single_agent else "messages")

        # Get and display the appropriate sidebar info
        sidebar_info = get_sidebar_info(is_single_agent)
        st.markdown(
        "<div style='text-align: center; color: gray; font-size: 0.8em;'>"
        "© R. Ghali et S. A. Selouani 2025."
        "</div>",
        unsafe_allow_html=True
        )
        st.info(sidebar_info)
        # Reset chat button
        
        st.button(
            "Nouveau chat",
            on_click=reset_chat_history,
            icon=":material/edit_square:",
            width="stretch",
        )
        
        # Debug panel toggle
        if DEBUGGING:
            st.button(
                "Show Session State",
                on_click=toggle_debug_panel,
                key="debug_button",
                width="stretch",
            )

            # Show debug panel if enabled
            if st.session_state.get("show_debug_panel", False):
                st.write("### Session State Contents")
                for key in sorted(st.session_state.keys()):
                    with st.expander(f"Key: {key}"):
                        st.write(st.session_state[key])
            

        # Search questions
        st.header("Questions répondables")
        search_questions()
        search_documents()       


        # Show schema in sidebar
    if DEBUGGING:
        show_schema_in_sidebar()
    show_questions_in_sidebar()

    pg.run()


# Run the app
if __name__ == "__main__":
    main()
