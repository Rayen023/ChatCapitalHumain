import streamlit as st
from langchain_community.vectorstores import FAISS
from pydantic import SecretStr

from config import Config
from local_search import LocalFirstVectorStore
from utils.chat_session import stage_question
from utils.schema import QUESTION_TOPICS
from utils.utils import logger
from voyage_search import SearchEmbeddings, SearchReranker


def _voyage_key():
    key = Config.get_voyage_api_key()
    if key is None:
        raise ValueError("VOYAGE_API_KEY is required")
    return SecretStr(key)


@st.cache_resource
def _get_voyage_embeddings():
    return SearchEmbeddings(
        model="voyage-3-large",
        api_key=_voyage_key(),
    )


@st.cache_resource
def _get_voyage_reranker(top_k: int):
    return SearchReranker(
        top_k=top_k,
        api_key=_voyage_key(),
    )


@st.cache_resource
def _load_question_store(index_path: str):
    return LocalFirstVectorStore(
        index_path,
        lambda: FAISS.load_local(
            index_path,
            _get_voyage_embeddings(),
            allow_dangerous_deserialization=True,
        ),
        voyage_api_key=Config.get_voyage_api_key(),
    )


def query_vector_store(text_input):
    """Retrieve and rerank answerable questions for the given query."""
    vector_store = _load_question_store("answerable-questions-index-cohere")
    docs = vector_store.similarity_search(text_input, k=20)
    if not docs:
        return []
    reranker = _get_voyage_reranker(top_k=10)
    return list(reranker.compress_documents(docs, text_input))


@st.cache_data(ttl=300, max_entries=32, show_spinner=False)
def query_subject(subject):
    return query_vector_store(subject)


def query_documents(query, filters):
    vector_store = _load_question_store("faiss_index_db_questions")
    docs = vector_store.similarity_search(query, k=8, filter=filters or None)
    if not docs:
        return []
    reranker = _get_voyage_reranker(top_k=6)
    return list(reranker.compress_documents(docs, query))


def search_questions(messages_key: str):
    finder = st.expander("Trouver une question", key="question_finder", on_change="rerun")
    if not finder.open:
        return

    with finder, st.form("question_search"):
        query = st.text_input("Mots-clés ou question")
        topic = st.selectbox(
            "Thème de recherche",
            options=list(QUESTION_TOPICS.values()),
            index=None,
            placeholder="Tous les thèmes",
        )
        with st.expander("Références avancées"):
            type_id = st.selectbox(
                "Numéro du thème dans le questionnaire",
                options=list(QUESTION_TOPICS),
                format_func=lambda value: f"{value} · {QUESTION_TOPICS[value]}",
                index=None,
                placeholder="Tous les numéros de thème",
            )
            question_id = st.number_input(
                "Numéro de la question",
                min_value=1,
                max_value=52,
                value=None,
                step=1,
                placeholder="Toutes les questions",
                help="Choisissez un numéro de 1 à 52.",
            )
        submitted = st.form_submit_button("Rechercher", width="stretch")

    if submitted:
        st.session_state.pop("question_finder_results", None)
        query = query.strip()
        filters = {
            name: value
            for name, value in {"type_id": type_id, "question_id": question_id}.items()
            if value is not None
        }
        if not (query or topic or filters):
            finder.info("Entrez une question, choisissez un thème ou précisez une référence.")
            return

        terms = " ".join(filter(None, (query, topic)))
        try:
            with finder, st.spinner("Recherche de questions…"):
                results = query_documents(terms or " ", filters) if filters else query_subject(terms)
                st.session_state["question_finder_results"] = [
                    document.page_content.strip().splitlines()[0]
                    for document in results
                    if document.page_content.strip()
                ]
        except Exception as error:
            logger.error("Sidebar search failed (%s)", type(error).__name__)
            st.session_state["question_finder_results"] = None

    if "question_finder_results" not in st.session_state:
        return
    results = st.session_state["question_finder_results"]
    if results is None:
        finder.warning("La recherche est momentanément indisponible. Relancez-la avec Rechercher.")
    elif not results:
        finder.info("Aucune question trouvée. Essayez une formulation plus générale.")
    else:
        with finder:
            question = st.selectbox("Questions trouvées", results)
            if question:
                st.button(
                    "Préparer cette question",
                    on_click=stage_question,
                    args=(messages_key, question),
                    width="stretch",
                )
