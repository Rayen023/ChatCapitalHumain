import asyncio
from datetime import datetime

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from utils.chat_session import (
    REVIEW_CHAT,
    proposed_request,
    replace_chat,
    save_status,
    thread_key,
)
from utils.connection import _background_loop, collection
from utils.utils import logger


def dict_to_message(data):
    content = data.get("content", "")
    if data.get("role") == "assistant":
        return AIMessage(content=content)
    if data.get("role") == "human":
        return HumanMessage(content=content)
    return None


def history_filter(email, messages_key):
    return {
        "email": email,
        "$or": [{"mode": messages_key}, {"mode": {"$exists": False}}],
    }


async def load_user_conversations_async(email, messages_key):
    if collection is None:
        raise RuntimeError("History storage is unavailable")
    cursor = collection.find(
        history_filter(email, messages_key),
        {"timestamp": 1, "mode": 1, "messages": {"$slice": 2}},
    )
    return await cursor.sort("timestamp", -1).to_list(length=None)


async def load_conversation_async(email, messages_key, thread_id):
    if collection is None:
        raise RuntimeError("History storage is unavailable")
    return await collection.find_one({"_id": thread_id, **history_filter(email, messages_key)})


def load_history(lookup, *args):
    future = asyncio.run_coroutine_threadsafe(lookup(*args), _background_loop)
    try:
        return future.result(timeout=5)
    except Exception as error:
        future.cancel()
        logger.error("History lookup failed (%s)", type(error).__name__)
        raise


def enable_login(messages_key=REVIEW_CHAT):
    if not st.user.get("is_logged_in", False):
        st.html("<small>Compte facultatif. Connectez-vous pour retrouver vos conversations.</small>")
        if st.button("Se connecter avec Google", width="stretch"):
            st.login()
        return

    if st.button("Se déconnecter", width="stretch"):
        st.logout()
    email = st.user.get("email")
    if not email:
        return
    history = st.expander(
        "Conversations enregistrées", key=f"saved_{messages_key}", on_change="rerun"
    )
    if history.open:
        with history:
            show_saved_conversations(email, messages_key)


def history_label(conversation, occurrences):
    timestamp = conversation.get("timestamp")
    try:
        date = datetime.fromisoformat(timestamp).strftime("%d/%m/%Y à %H:%M:%S")
    except (TypeError, ValueError):
        date = "Date inconnue"
    if conversation.get("mode") is None:
        date += " · ancien historique"
    question = next(
        (msg.get("content") for msg in conversation.get("messages", []) if msg.get("role") == "human"), None
    )
    if isinstance(question, str) and question.strip():
        title = " ".join(question.split())
        date = f"{title[:74]}{'…' if len(title) > 74 else ''} · {date}"
    occurrences[date] = occurrences.get(date, 0) + 1
    return date if occurrences[date] == 1 else f"{date} · {occurrences[date]}"


def show_saved_conversations(email, messages_key):
    try:
        conversations = load_history(load_user_conversations_async, email, messages_key)
    except Exception:
        st.warning("Impossible d’accéder aux conversations enregistrées.")
        st.button("Réessayer le chargement", key=f"retry_history_{messages_key}")
        return
    if not conversations:
        st.info("Aucune conversation n’a encore été enregistrée dans ce mode.")
        return

    active_key = f"active_history_{messages_key}"
    active = st.session_state.get(active_key)
    current_thread_id = st.session_state[thread_key(messages_key)]
    if active and active[0] == current_thread_id:
        st.caption(f"Conversation ouverte · {active[1]}")

    occurrences = {}
    options = {
        conversation["_id"]: history_label(conversation, occurrences)
        for conversation in conversations
    }
    selected_id = st.selectbox(
        "Conversation à ouvrir",
        list(options),
        format_func=options.__getitem__,
        key=f"history_selection_{messages_key}",
    )
    if not st.button("Ouvrir cette conversation", key=f"load_history_{messages_key}", width="stretch"):
        return

    if save_status(messages_key) in {"pending", "failed"}:
        st.warning("Terminez l’enregistrement ou commencez un nouveau chat avant d’ouvrir cette conversation.")
        return

    try:
        conversation = load_history(load_conversation_async, email, messages_key, selected_id)
    except Exception:
        st.warning("La conversation n’a pas pu être chargée. Sélectionnez Ouvrir cette conversation pour réessayer.")
        return

    if not conversation or not conversation.get("messages"):
        st.info("Cette conversation n’est plus disponible. Choisissez-en une autre.")
        return

    messages = [
        message
        for data in conversation["messages"]
        if (message := dict_to_message(data)) is not None
    ]
    if not messages:
        st.info("Cette conversation ne contient aucun message affichable.")
        return
    # Legacy records were shared by both modes. Continue them as a copy in the chosen mode.
    replace_chat(messages_key, messages, selected_id if conversation.get("mode") else None)
    if messages_key == REVIEW_CHAT and isinstance(messages[-1], AIMessage):
        request = conversation.get("pending_review")
        if "pending_review" not in conversation:
            request = proposed_request(messages[-1].text)
        if request:
            st.session_state.historical_review = request
    st.session_state[active_key] = (st.session_state[thread_key(messages_key)], options[selected_id])
    st.rerun()
