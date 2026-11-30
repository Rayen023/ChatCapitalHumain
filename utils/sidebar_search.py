import streamlit as st
from langchain_community.vectorstores import FAISS
from pydantic import SecretStr

from config import Config
from local_search import LocalFirstVectorStore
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


def show_relevance_score(document):
    score = document.metadata.get("relevance_score")
    if score is None:
        return
    try:
        bounded_score = max(0.0, min(1.0, float(score)))
    except (TypeError, ValueError):
        return
    st.progress(bounded_score)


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


def run_sidebar_search(results_key, search, *args):
    try:
        st.session_state[results_key] = search(*args)
    except Exception as error:
        logger.error("Sidebar search failed (%s)", type(error).__name__)
        st.session_state[results_key] = None


def search_questions_callback():
    """Callback function for search questions text input."""
    text_input = st.session_state.search_questions.strip()
    if text_input:
        run_sidebar_search("search_questions_results", query_vector_store, text_input)
    else:
        st.session_state.pop("search_questions_results", None)


def select_subject_callback():
    """Callback function for subject dropdown selection."""
    selected_subject = st.session_state.question_selector
    if selected_subject:
        run_sidebar_search("subject_selection_results", query_subject, selected_subject)
    else:
        st.session_state.pop("subject_selection_results", None)


def ask_example_question(question: str):
    """Set an example question to be processed."""
    st.session_state["_example_question"] = question


def search_questions():
    with st.sidebar:
        example_questions = [
            "",
            "Relations sociales à l'école",
            "Projets post-secondaires",
            "Choix études postsecondaires",
            "Financement études",
            "Services orientation scolaire",
            "Importance cours secondaires",
            "Rendement académique",
            "Emploi pendant études",
            "Profil post-secondaire",
            "Parcours après secondaire",
            "Situation professionnelle",
            "Raisons changements d'emploi",
            "Mobilité géographique",
            "Retour aux études",
            "Emploi Péninsule acadienne",
        ]

        st.subheader("Recherche par sujet")
        selected_question = st.selectbox(
            "Choisir sujet:",
            example_questions,
            key="question_selector",
            on_change=select_subject_callback,
        )

        if "subject_selection_results" in st.session_state and selected_question:
            results = st.session_state.subject_selection_results
            if results is None:
                st.warning("La recherche est momentanément indisponible.")
            elif not results:
                st.info("Aucun résultat trouvé pour ce sujet.")
            else:
                for i, doc in enumerate(results):
                    show_relevance_score(doc)
                    st.button(
                        doc.page_content,
                        on_click=ask_example_question,
                        args=(doc.page_content,),
                        width="stretch",
                        key=f"subject_result_{i}",
                    )

        st.text_input(
            "Rechercher des questions répondables",
            key="search_questions",
            on_change=search_questions_callback,
        )

        if "search_questions_results" in st.session_state:
            st.subheader("Résultats de recherche")
            results = st.session_state.search_questions_results
            if results is None:
                st.warning("La recherche est momentanément indisponible.")
            elif not results:
                st.info("Aucun résultat trouvé.")
            else:
                for i, doc in enumerate(results):
                    show_relevance_score(doc)
                    st.button(
                        doc.page_content,
                        on_click=ask_example_question,
                        args=(doc.page_content,),
                        width="stretch",
                        key=f"search_result_{i}",
                    )


def search_documents_callback():
    """Callback function for document search text inputs."""
    text_input = st.session_state.search_query.strip()
    type_id = st.session_state.type_id
    question_id = st.session_state.question_id

    st.session_state.pop("search_documents_results", None)
    if text_input or type_id or question_id:
        filter_dict = {}
        if type_id:
            try:
                filter_dict["type_id"] = int(type_id)
            except ValueError:
                st.warning("Type ID must be a number")
                return

        if question_id:
            try:
                filter_dict["question_id"] = int(question_id)
            except ValueError:
                st.warning("Question ID must be a number")
                return

        run_sidebar_search("search_documents_results", query_documents, text_input or " ", filter_dict)


def query_documents(query, filters):
    vector_store = _load_question_store("faiss_index_db_questions")
    docs = vector_store.similarity_search(query, k=8, filter=filters or None)
    if not docs:
        return []
    reranker = _get_voyage_reranker(top_k=6)
    return list(reranker.compress_documents(docs, query))


def search_documents():
    with st.sidebar:
        st.header("Search DB Questions")

        st.text_input(
            "Search Query (optional)",
            key="search_query",
            on_change=search_documents_callback,
        )

        st.text_input(
            "Type ID (optional)", key="type_id", on_change=search_documents_callback
        )

        st.text_input(
            "Question ID (optional)",
            key="question_id",
            on_change=search_documents_callback,
        )

        if "search_documents_results" in st.session_state:
            results = st.session_state.search_documents_results

            if results is None:
                st.warning("La recherche est momentanément indisponible.")
            elif not results:
                st.info("No results found.")
            else:
                for doc in results:
                    question_text = (
                        doc.page_content.split("\n")[0]
                        if "\n" in doc.page_content
                        else doc.page_content[:50]
                    )

                    with st.expander(f"{question_text}"):
                        st.markdown("### Content")
                        st.write(doc.page_content)

                        st.markdown("### Metadata")
                        for key, value in doc.metadata.items():
                            st.write(f"**{key}**: {value}")

                        show_relevance_score(doc)
