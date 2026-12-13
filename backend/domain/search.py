"""Vector search for answerable survey questions in ChatCapitalHumain."""

import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

import faiss
import numpy as np
from langchain_core.documents import Document
from pydantic import SecretStr

from backend.core.config import get_env_str
from backend.domain.config import REPO_ROOT

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from local_search import LocalFirstVectorStore  # noqa: E402
from voyage_search import SearchEmbeddings, SearchReranker  # noqa: E402


class LocalFaissStore:
    """In-process FAISS + JSON docstore replacing langchain_community.vectorstores.FAISS."""

    def __init__(self, index_dir: Path, embeddings: Any) -> None:
        self._index = faiss.read_index(str(index_dir / "index.faiss"))
        raw_docs = json.loads((index_dir / "docs.json").read_text(encoding="utf-8"))
        self._documents = [
            Document(page_content=item["page_content"], metadata=item.get("metadata", {}))
            for item in raw_docs
        ]
        self._embeddings = embeddings

    def _search_vector(
        self,
        query_vector: list[float],
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[Document, float]]:
        if k < 1 or self._index.ntotal == 0:
            return []
        vector = np.asarray([query_vector], dtype=np.float32)
        fetch_k = self._index.ntotal if filters else min(k, self._index.ntotal)
        distances, indices = self._index.search(vector, fetch_k)
        results: list[tuple[Document, float]] = []
        for idx, score in zip(indices[0], distances[0]):
            if idx < 0 or idx >= len(self._documents):
                continue
            doc = self._documents[idx]
            if filters and any(doc.metadata.get(key) != val for key, val in filters.items()):
                continue
            results.append((doc.model_copy(deep=True), float(score)))
            if len(results) == k:
                break
        return results

    def similarity_search_with_score(
        self, query: str, k: int = 4, **kwargs: Any
    ) -> list[tuple[Document, float]]:
        query_vector = self._embeddings.embed_query(query)
        return self._search_vector(query_vector, k, kwargs.get("filter"))

    async def asimilarity_search_with_score(
        self, query: str, k: int = 4, **kwargs: Any
    ) -> list[tuple[Document, float]]:
        query_vector = await self._embeddings.aembed_query(query)
        return self._search_vector(query_vector, k, kwargs.get("filter"))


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
    index_dir = REPO_ROOT / index_name
    return LocalFirstVectorStore(
        index_name,
        lambda: LocalFaissStore(index_dir, _get_voyage_embeddings()),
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
        docs = store.similarity_search(terms or " ", k=1000, filter=filters)
        if not docs:
            return []
        reranked = list(
            _get_voyage_reranker(len(docs)).compress_documents(docs, terms or " ")
        )
    else:
        store = _load_question_store("answerable-questions-index-cohere")
        docs = store.similarity_search(terms, k=1000)
        if not docs:
            return []
        reranked = list(
            _get_voyage_reranker(len(docs)).compress_documents(docs, terms)
        )

    return [
        {
            "content": doc.page_content,
            "metadata": doc.metadata,
        }
        for doc in reranked
    ]
