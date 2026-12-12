"""Vector search for answerable survey questions in ChatCapitalHumain."""

import sys
from functools import lru_cache
from typing import Any

from langchain_community.vectorstores import FAISS
from pydantic import SecretStr

from backend.core.config import get_env_str
from backend.domain.config import REPO_ROOT

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from local_search import LocalFirstVectorStore  # noqa: E402
from voyage_search import SearchEmbeddings, SearchReranker  # noqa: E402


def _voyage_key() -> SecretStr:
    key = get_env_str("VOYAGE_API_KEY")
    if not key:
        raise ValueError("VOYAGE_API_KEY is required")
    return SecretStr(key)


@lru_cache(maxsize=1)
def _get_voyage_embeddings() -> SearchEmbeddings:
    return SearchEmbeddings(
        model="voyage-3-large",
        api_key=_voyage_key(),
    )


@lru_cache(maxsize=4)
def _get_voyage_reranker(top_k: int) -> SearchReranker:
    return SearchReranker(
        top_k=top_k,
        api_key=_voyage_key(),
    )


@lru_cache(maxsize=4)
def _load_question_store(index_name: str) -> LocalFirstVectorStore:
    index_path = str(REPO_ROOT / index_name)
    return LocalFirstVectorStore(
        index_name,
        lambda: FAISS.load_local(
            index_path,
            _get_voyage_embeddings(),
            allow_dangerous_deserialization=True,
        ),
        voyage_api_key=get_env_str("VOYAGE_API_KEY"),
    )


def search_survey_questions(
    *,
    query: str = "",
    topic: str | None = None,
    type_id: int | None = None,
    question_id: int | None = None,
) -> list[dict[str, Any]]:
    """Search answerable survey questions by keyword, topic, or reference ID."""
    filters: dict[str, Any] = {}
    if type_id is not None:
        filters["type_id"] = type_id
    if question_id is not None:
        filters["question_id"] = question_id

    terms = " ".join(part.strip() for part in (query, topic or "") if part.strip())
    if not (terms or filters):
        return []

    if filters:
        store = _load_question_store("faiss_index_db_questions")
        docs = store.similarity_search(terms or " ", k=8, filter=filters)
        if not docs:
            return []
        reranked = list(_get_voyage_reranker(6).compress_documents(docs, terms or " "))
    else:
        store = _load_question_store("answerable-questions-index-cohere")
        docs = store.similarity_search(terms, k=20)
        if not docs:
            return []
        reranked = list(_get_voyage_reranker(10).compress_documents(docs, terms))

    return [
        {
            "content": doc.page_content,
            "metadata": doc.metadata,
        }
        for doc in reranked
    ]
