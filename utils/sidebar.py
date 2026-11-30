import asyncio
import uuid

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from utils.connection import (  # Ensure _background_loop is exported
    _background_loop,
    collection,
)
from utils.utils import logger

WELCOME_MESSAGE = "Comment puis-je vous aider ? | How can I help you ?"


def reset_chat_history():
    """Reset chat history to initial state and create a new thread_id."""
    st.session_state["messages"] = [AIMessage(content=WELCOME_MESSAGE)]
    st.session_state["thread_id"] = str(uuid.uuid4())


def dict_to_message(d):
    """Convert a dict (with role and content) back into a message object."""
    if d.get("role") == "assistant":
        return AIMessage(content=d.get("content", ""))
    elif d.get("role") == "human":
        return HumanMessage(content=d.get("content", ""))
    return None


# --- Asynchronous Loading Functions ---


async def load_user_conversations_async(email):
    """
    Retrieve all conversation logs for the given user asynchronously.
    Returns a list of conversation documents sorted by timestamp descending.
    """
    if collection is None:
        return []
    try:
        cursor = collection.find({"email": email}, {"timestamp": 1})
        return await cursor.sort("timestamp", -1).to_list(length=None)
    except Exception as e:
        logger.error("History lookup failed (%s)", type(e).__name__)
        return []


def load_user_conversations(email):
    """
    Synchronous wrapper for load_user_conversations_async using the background loop.
    """
    try:
        future = asyncio.run_coroutine_threadsafe(
            load_user_conversations_async(email), _background_loop
        )
        return future.result(timeout=5)
    except Exception as e:
        logger.error("History lookup failed (%s)", type(e).__name__)
        return []


async def load_conversation_async(thread_id):
    """
    Load a specific conversation by thread_id asynchronously.
    """
    if collection is None:
        return None
    try:
        conv = await collection.find_one({"_id": thread_id})
        return conv
    except Exception as e:
        logger.error("Conversation lookup failed (%s)", type(e).__name__)
        return None


def load_conversation(thread_id):
    """
    Synchronous wrapper for load_conversation_async using the background loop.
    """
    try:
        future = asyncio.run_coroutine_threadsafe(
            load_conversation_async(thread_id), _background_loop
        )
        return future.result(timeout=5)
    except Exception as e:
        logger.error("Conversation lookup failed (%s)", type(e).__name__)
        return None


def enable_login(messages_key="messages"):
    """Configure sidebar elements including new chat and conversation loading."""
    with st.sidebar:
        if st.user.get("is_logged_in", False):
            if st.button("Log out", width="stretch"):
                st.logout()
            user_email = st.user.get("email")
        else:
            if st.button("Log in with Google", width="stretch"):
                st.login()
            user_email = None

        # If user is logged in, load saved conversations
        if user_email:
            st.write(f"Bonjour, {user_email}")
            history = st.expander(
                "Conversations enregistrées", key="saved_conversations", on_change="rerun"
            )
            if history.open:
                with history:
                    show_saved_conversations(user_email, messages_key)


def show_saved_conversations(user_email, messages_key):
    convs = load_user_conversations(user_email)
    if convs:
        conv_options = {
            f"{conv.get('timestamp', 'Unknown')}": conv.get("_id")
            for conv in convs
        }
        selected_conv_display = st.selectbox(
            "Load Conversation", list(conv_options.keys())
        )
        if st.button("Load Selected Conversation", width="stretch"):
            selected_thread_id = conv_options[selected_conv_display]
            conv_data = load_conversation(selected_thread_id)
            if conv_data and "messages" in conv_data:
                st.session_state[messages_key] = [
                    m
                    for m in (dict_to_message(x) for x in conv_data["messages"])
                    if m is not None
                ]
                st.session_state["thread_id"] = selected_thread_id
                for key in (
                    "single_agent_context",
                    "single_response_failed",
                    "multi_response_failure",
                    "in_human_feedback_state",
                ):
                    st.session_state.pop(key, None)
                st.rerun()
