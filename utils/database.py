import asyncio
from datetime import datetime

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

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


def queue_chat_save(thread_id, payload):
    previous_save = _pending_saves.get(thread_id)

    async def save_in_order():
        try:
            if previous_save is not None:
                await previous_save
            if collection is None:
                return
            await collection.update_one(
                {"_id": thread_id},
                {"$set": payload},
                upsert=True,
            )
        except Exception as error:
            logger.error("MongoDB chat save failed (%s)", type(error).__name__)
        finally:
            if _pending_saves.get(thread_id) is asyncio.current_task():
                _pending_saves.pop(thread_id)

    _pending_saves[thread_id] = asyncio.create_task(save_in_order())


def save_chat_logs(messages_key="messages"):
    email = st.user.get("email")
    thread_id = st.session_state.get("thread_id")
    if collection is None or not email or not thread_id:
        return

    messages = st.session_state.get(messages_key, [])
    _background_loop.call_soon_threadsafe(
        queue_chat_save,
        thread_id,
        {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "messages": [message_to_dict(msg) for msg in messages],
            "email": email,
        },
    )
