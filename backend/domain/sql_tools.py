"""SQLAlchemy-backed SQL tools for ChatCapitalHumain agents."""

from functools import lru_cache

from langchain_core.tools import BaseTool, tool
from sqlalchemy import MetaData, Table, create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.schema import CreateTable

from backend.domain.config import get_database_url


@lru_cache(maxsize=1)
def get_sql_engine() -> Engine:
    """Return a cached SQLAlchemy engine for the configured survey database."""
    return create_engine(get_database_url())


def _format_table_schema(engine: Engine, table_name: str) -> str:
    metadata = MetaData()
    table = Table(table_name, metadata, autoload_with=engine)
    ddl = str(CreateTable(table).compile(engine)).strip()

    with engine.connect() as conn:
        result = conn.execute(text(f'SELECT * FROM "{table_name}" LIMIT 3'))
        columns = list(result.keys())
        rows = [tuple(row) for row in result.fetchall()]

    sample_lines = ["\t".join(columns)]
    sample_lines.extend("\t".join(str(cell) for cell in row) for row in rows)
    return f"{ddl}\n\n/*\n3 rows from {table_name} table:\n" + "\n".join(sample_lines) + "\n*/"


def build_sql_tools(engine: Engine) -> list[BaseTool]:
    """Build the four standard SQL agent tools without langchain-community."""

    @tool("sql_db_query")
    def sql_db_query(query: str) -> str:
        """Input to this tool is a detailed and correct SQL query, output is a result from the database. If the query is not correct, an error message will be returned. If an error is returned, rewrite the query, check the query, and try again."""
        try:
            with engine.connect() as conn:
                result = conn.execute(text(query))
                rows = [tuple(row) for row in result.fetchall()]
            return str(rows)
        except SQLAlchemyError as exc:
            return f"Error: {exc}"

    @tool("sql_db_list_tables")
    def sql_db_list_tables(tool_input: str = "") -> str:
        """Input is an empty string, output is a comma-separated list of tables in the database."""
        _ = tool_input
        return ", ".join(inspect(engine).get_table_names())

    @tool("sql_db_schema")
    def sql_db_schema(table_names: str) -> str:
        """Input to this tool is a comma-separated list of tables, output is the schema and sample rows for those tables."""
        names = [name.strip() for name in table_names.split(",") if name.strip()]
        available = set(inspect(engine).get_table_names())
        missing = [name for name in names if name not in available]
        if missing:
            return f"Error: table_names {missing} not found in database"
        sections: list[str] = []
        for name in names:
            try:
                sections.append(_format_table_schema(engine, name))
            except SQLAlchemyError as exc:
                sections.append(f"Error inspecting {name}: {exc}")
        return "\n\n".join(sections)

    @tool("sql_db_query_checker")
    def sql_db_query_checker(query: str) -> str:
        """Use this tool to validate a SQL query before executing it."""
        cleaned = query.strip()
        if not cleaned:
            return "Error: empty SQL query"
        try:
            with engine.connect() as conn:
                conn.execute(text(f"EXPLAIN {cleaned}"))
            return cleaned
        except SQLAlchemyError as exc:
            return f"Error: {exc}"

    return [sql_db_query, sql_db_list_tables, sql_db_schema, sql_db_query_checker]
