"""Unit tests for direct SQLAlchemy tools and in-process FAISS store."""

from backend.domain.config import REPO_ROOT
from backend.domain.search import LocalFaissStore
from backend.domain.sql_tools import build_sql_tools, get_sql_engine


class _FakeEmbeddings:
    def __init__(self, dim: int) -> None:
        self._dim = dim

    def embed_query(self, _text: str) -> list[float]:
        return [0.0] * self._dim

    async def aembed_query(self, text: str) -> list[float]:
        return self.embed_query(text)


def test_local_faiss_store_reads_and_filters() -> None:
    db_store = LocalFaissStore(
        REPO_ROOT / "faiss_index_db_questions",
        _FakeEmbeddings(1024),
    )
    filtered = db_store.similarity_search_with_score("cours", k=5, filter={"question_id": 16})
    assert len(filtered) >= 1
    assert all(doc.metadata.get("question_id") == 16 for doc, _score in filtered)

    cohere_store = LocalFaissStore(
        REPO_ROOT / "answerable-questions-index-cohere",
        _FakeEmbeddings(1024),
    )
    unfiltered = cohere_store.similarity_search_with_score("pourcentage", k=3)
    assert len(unfiltered) == 3


def test_sql_tools_inspect_and_query_local_db() -> None:
    tools = {tool.name: tool for tool in build_sql_tools(get_sql_engine())}
    assert set(tools) == {
        "sql_db_query",
        "sql_db_list_tables",
        "sql_db_schema",
        "sql_db_query_checker",
    }

    tables_raw = tools["sql_db_list_tables"].invoke("")
    tables = [name.strip() for name in tables_raw.split(",") if name.strip()]
    assert len(tables) >= 1

    schema_out = tools["sql_db_schema"].invoke(tables[0])
    assert "CREATE TABLE" in schema_out

    count_out = tools["sql_db_query"].invoke(f'SELECT COUNT(*) FROM "{tables[0]}"')
    assert count_out.startswith("[(")
