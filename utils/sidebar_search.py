import streamlit as st
from config import Config
from langchain_community.vectorstores import FAISS
from langchain_voyageai import VoyageAIEmbeddings, VoyageAIRerank


@st.cache_resource
def _get_voyage_embeddings():
    return VoyageAIEmbeddings(
        model="voyage-3-large",
        voyage_api_key=Config.get_voyage_api_key(),
    )


@st.cache_resource
def _get_voyage_reranker(top_k: int):
    return VoyageAIRerank(
        model="rerank-2",
        top_k=top_k,
        voyage_api_key=Config.get_voyage_api_key(),
    )


@st.cache_resource
def _load_faiss_store(index_path: str):
    return FAISS.load_local(
        index_path,
        _get_voyage_embeddings(),
        allow_dangerous_deserialization=True,
    )


def _clamp_score(score) -> float:
    try:
        return max(0.0, min(1.0, float(score)))
    except (TypeError, ValueError):
        return 0.0


def query_vector_store(text_input):
    """Retrieve and rerank answerable questions for the given query."""
    vector_store = _load_faiss_store("answerable-questions-index-cohere")
    docs = vector_store.similarity_search(text_input, k=20)
    if not docs:
        return []
    reranker = _get_voyage_reranker(top_k=10)
    return list(reranker.compress_documents(docs, text_input))


def search_questions_callback():
    """Callback function for search questions text input."""
    text_input = st.session_state.search_questions
    if text_input:
        st.session_state.search_questions_results = query_vector_store(text_input)


def select_subject_callback():
    """Callback function for subject dropdown selection."""
    selected_subject = st.session_state.question_selector
    if selected_subject:
        st.session_state.subject_selection_results = query_vector_store(
            selected_subject
        )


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
            if not results:
                st.info("Aucun résultat trouvé pour ce sujet.")
            else:
                for i, doc in enumerate(results):
                    st.progress(_clamp_score(doc.metadata.get("relevance_score", 0)))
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
            if not results:
                st.info("Aucun résultat trouvé.")
            else:
                for i, doc in enumerate(results):
                    st.progress(_clamp_score(doc.metadata.get("relevance_score", 0)))
                    st.button(
                        doc.page_content,
                        on_click=ask_example_question,
                        args=(doc.page_content,),
                        width="stretch",
                        key=f"search_result_{i}",
                    )


def search_documents_callback():
    """Callback function for document search text inputs."""
    text_input = st.session_state.search_query
    type_id = st.session_state.type_id
    question_id = st.session_state.question_id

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

        query = text_input if text_input else " "
        vector_store = _load_faiss_store("faiss_index_db_questions")
        if filter_dict:
            docs = vector_store.similarity_search(query, k=8, filter=filter_dict)
        else:
            docs = vector_store.similarity_search(query, k=8)

        if docs:
            reranker = _get_voyage_reranker(top_k=6)
            results = list(reranker.compress_documents(docs, query))
        else:
            results = []

        st.session_state.search_documents_results = results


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

            if not results:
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

                        st.progress(_clamp_score(doc.metadata.get("relevance_score", 0)))
