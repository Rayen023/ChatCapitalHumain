import uuid

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

LEGACY_WELCOME = "Comment puis-je vous aider ? | How can I help you ?"
DIRECT_CHAT = "single_messages"
REVIEW_CHAT = "messages"
INITIAL_QUESTIONS = (
    (
        "Projets d’études par école",
        "Quels domaines d’études postsecondaires les élèves prévoyaient-ils de choisir, par école ?",
    ),
    (
        "Orientation au fil des ans",
        "Comment la satisfaction à l’égard des services d’orientation a-t-elle évolué selon l’année ?",
    ),
)
_MODE_STATE = {
    DIRECT_CHAT: ("single_agent_context", "single_response_failed"),
    REVIEW_CHAT: (
        "in_human_feedback_state",
        "multi_review_request",
        "multi_editing_review",
        "multi_response_failure",
        "multi_graph_thread_id",
        "historical_review",
    ),
}


def thread_key(messages_key: str) -> str:
    return "single_thread_id" if messages_key == DIRECT_CHAT else "thread_id"


def composer_key(messages_key: str) -> str:
    # Keep the general draft across pages, separate from feedback on a pending proposal.
    if messages_key == REVIEW_CHAT and st.session_state.get("in_human_feedback_state"):
        return "review_feedback"
    return "survey_question"


def save_status(messages_key):
    save = st.session_state.get(f"save_{messages_key}")
    if not save:
        return None
    thread_id, payload, future = save
    if payload["email"] != st.user.get("email") or thread_id != st.session_state[thread_key(messages_key)]:
        return None
    if not future.done():
        return "pending"
    if future.cancelled() or future.exception() or not future.result():
        return "failed"
    return "saved"


def proposed_request(text):
    """Read review proposals from either transcript format."""
    for start, end in (
        ("**Interprétation proposée**", "**Questions du sondage**"),
        ("User_request :", "Questions :"),
    ):
        _, marker, rest = text.partition(start)
        if marker and end in rest:
            return rest.partition(end)[0].strip()
    return ""


def is_approval(text):
    normalized = text.strip().casefold().rstrip(".!").replace("’", "'")
    return normalized in {"oui", "correct", "oui, c'est correct", "approuvé", "j'approuve"}


def reviewed_question(history, index):
    for i in range(index - 1, -1, -1):
        message = history[i]
        if isinstance(message, HumanMessage) and not is_approval(message.text):
            return message.text
        if isinstance(message, AIMessage) and (request := proposed_request(message.text)):
            return request
    return ""


def replace_chat(messages_key: str, messages=None, thread_id=None):
    st.session_state.pop(f"save_{messages_key}", None)
    st.session_state[messages_key] = messages or [AIMessage(content=LEGACY_WELCOME)]
    st.session_state[thread_key(messages_key)] = thread_id or str(uuid.uuid4())
    for key in _MODE_STATE[messages_key]:
        st.session_state.pop(key, None)
    st.session_state[composer_key(messages_key)] = ""


def initialize_chats():
    for messages_key in (DIRECT_CHAT, REVIEW_CHAT):
        if messages_key not in st.session_state:
            st.session_state[messages_key] = [AIMessage(content=LEGACY_WELCOME)]
        if thread_key(messages_key) not in st.session_state:
            st.session_state[thread_key(messages_key)] = str(uuid.uuid4())


def confirm_new_chat(messages_key: str):
    history = st.session_state[messages_key]
    if not any(isinstance(message, HumanMessage) for message in history):
        replace_chat(messages_key)
        return

    @st.dialog("Commencer une nouvelle conversation ?")
    def confirm():
        if save_status(messages_key) in {"pending", "failed"}:
            st.warning("L’enregistrement n’est pas confirmé. Un nouveau chat effacera les échanges non enregistrés.")
        else:
            st.write("La conversation ouverte dans ce mode sera remplacée.")
        cancel, start = st.columns(2)
        if cancel.button("Continuer le chat", width="stretch"):
            st.rerun()
        if start.button(
            "Nouveau chat",
            key="confirm_new_chat",
            type="primary",
            width="stretch",
            on_click=replace_chat,
            args=(messages_key,),
        ):
            st.rerun()

    confirm()


def stage_question(messages_key: str, question: str):
    st.session_state[composer_key(messages_key)] = question


def show_chat_composer(messages_key: str):
    direct = messages_key == DIRECT_CHAT
    with st.bottom:
        starters = st.empty()
        other_page = "multi_agent_chat.py" if direct else "single_agent_chat.py"
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.markdown("**Réponse directe**" if direct else "**Valider avant l’analyse**")
            st.page_link(
                other_page,
                label="Valider avant l’analyse" if direct else "Réponse directe",
                icon=":material/swap_horiz:",
            )
        prompt = st.chat_input(
            "Envoyez pour lancer l’analyse" if direct else "Envoyez pour vérifier l’interprétation",
            key=composer_key(messages_key),
        )
    if not prompt and not any(
        isinstance(message, HumanMessage) for message in st.session_state[messages_key]
    ):
        st.title("Enquête Capital Humain")
        st.markdown(
            "Explorez les réponses des élèves de **sept écoles acadiennes** de "
            "**2004 à 2019**. Comparez les résultats par école, année, questionnaire ou genre."
        )
        with starters.container():
            st.html("<small>Choisissez un exemple à modifier avant l’envoi.</small>")
            with st.container(horizontal=True, gap="small"):
                for label, question in INITIAL_QUESTIONS:
                    st.button(label, on_click=stage_question, args=(messages_key, question))
    return prompt
