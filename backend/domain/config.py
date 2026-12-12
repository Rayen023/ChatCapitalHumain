"""Configuration and constants for ChatCapitalHumain."""

from pathlib import Path

from backend.core.config import get_env_float, get_env_int, get_env_str

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CLIENT_BUILD_DIR = REPO_ROOT / "frontend" / "build" / "client"
SCHEMA_TEMPLATE_PATH = REPO_ROOT / "utils" / "schema_template.txt"

DEFAULT_MODEL_FALLBACK = "deepseek/deepseek-v4.1-flash-1017"


def get_database_url() -> str:
    return get_env_str("db_url") or f"sqlite:///{REPO_ROOT / 'local_database.db'}"


def get_default_model() -> str:
    return get_env_str("DEFAULT_MODEL") or DEFAULT_MODEL_FALLBACK


def get_fallback_model() -> str | None:
    return get_env_str("FALLBACK_MODEL")


def get_chat_max_output_tokens() -> int:
    return get_env_int("CHAT_MAX_OUTPUT_TOKENS", 32768, minimum=1)


def get_openrouter_timeout() -> float:
    return get_env_float("OPENROUTER_TIMEOUT_SECONDS", 45.0, minimum=1.0)


def get_openrouter_max_retries() -> int:
    return get_env_int("OPENROUTER_MAX_RETRIES", 1, minimum=0)


def get_schema_template() -> str:
    return SCHEMA_TEMPLATE_PATH.read_text(encoding="utf-8")
