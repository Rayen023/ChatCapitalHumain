import asyncio
from datetime import datetime

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from utils.chat_session import REVIEW_CHAT, save_status, thread_key
from utils.connection import _background_loop, collection
from utils.utils import logger

# Accessed only by the background loop.
_pending_saves = {}


def message_to_dict(msg):
    """Convert a message object into a dict with role and content."""
    if isinstance(msg, AIMessage):
        return {"role": "assistant", "content": msg.content}
    elif isinstance(msg, HumanMessage):
        return {"role": "human", "content": msg.content}
    return {}


async def save_in_order(thread_id, payload):
    task = asyncio.current_task()
    previous = _pending_saves.get(thread_id)
    _pending_saves[thread_id] = task
    try:
        if previous is not None:
            await previous
        if collection is None:
            return False
        await collection.update_one({"_id": thread_id}, {"$set": payload}, upsert=True)
        return True
    except Exception as error:
        logger.error("MongoDB chat save failed (%s)", type(error).__name__)
        return False
    finally:
        if _pending_saves.get(thread_id) is task:
            _pending_saves.pop(thread_id)


def queue_save(messages_key, thread_id, payload):
    future = asyncio.run_coroutine_threadsafe(save_in_order(thread_id, payload), _background_loop)
    st.session_state[f"save_{messages_key}"] = (thread_id, payload, future)


def save_chat_logs(messages_key=REVIEW_CHAT):
    email = st.user.get("email")
    thread_id = st.session_state.get(thread_key(messages_key))
    if not email or not thread_id:
        return
    pending = messages_key == REVIEW_CHAT and st.session_state.get("in_human_feedback_state")
    payload = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "messages": [message_to_dict(msg) for msg in st.session_state[messages_key]],
        "email": email,
        "mode": messages_key,
        "pending_review": st.session_state.get("multi_review_request") if pending else None,
    }
    queue_save(messages_key, thread_id, payload)


@st.fragment(run_every=1)
def wait_for_save(messages_key):
    save = st.session_state.get(f"save_{messages_key}")
    if not save or save[2].done():
        st.rerun()
    st.html("<small>Enregistrement en cours…</small>")


def show_save_status(messages_key):
    status = save_status(messages_key)
    if status == "pending":
        wait_for_save(messages_key)
    elif status == "saved" and not isinstance(st.session_state[messages_key][-1], HumanMessage):
        st.html("<small>Conversation enregistrée.</small>")
    elif status == "failed":
        thread_id, payload, _ = st.session_state[f"save_{messages_key}"]
        st.warning("Échec de l’enregistrement. Réessayez avant de quitter cette conversation.")
        st.button("Réessayer l’enregistrement", on_click=queue_save, args=(messages_key, thread_id, payload))
