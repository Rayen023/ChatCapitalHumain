"""
Centralized configuration management for ChatCapitalHumain application.
Handles environment variables and secrets loading.
"""
import os
from typing import Optional
import streamlit as st
from dotenv import load_dotenv

# Load environment variables once at module level
load_dotenv()


class Config:
    """Centralized configuration class for managing environment variables and secrets."""
    
    # Core API Configuration
    OPENROUTER_API_KEY = "OPENROUTER_API_KEY"
    OPENROUTER_BASE_URL = "OPENROUTER_BASE_URL"

    # Model Configuration
    DEFAULT_MODEL = "DEFAULT_MODEL"
    FALLBACK_MODEL = "FALLBACK_MODEL"
    FLASH_MODEL = "FLASH_MODEL"
    AVAILABLE_MODELS = "AVAILABLE_MODELS"
    FALLBACK_DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1017"
    
    # Database Configuration
    DB_URL = "db_url"
    
    # Monitoring and Tracing
    LANGSMITH_API_KEY = "LANGSMITH_API_KEY"
    LANGSMITH_ENDPOINT = "LANGSMITH_ENDPOINT"
    LANGSMITH_PROJECT = "CapitalHumain"
    LANGSMITH_TRACING = True
    
    # Search and Embeddings (actively used)
    VOYAGE_API_KEY = "VOYAGE_API_KEY"
    
    # Authentication Configuration
    AUTH_CLIENT_ID = "AUTH_CLIENT_ID"
    AUTH_CLIENT_SECRET = "AUTH_CLIENT_SECRET"
    AUTH_REDIRECT_URI = "AUTH_REDIRECT_URI"
    AUTH_COOKIE_SECRET = "AUTH_COOKIE_SECRET"
    AUTH_SERVER_METADATA_URL = "AUTH_SERVER_METADATA_URL"
    
    # Debug Settings
    DEBUGGING = False
    
    @staticmethod
    def get_env_variable(var_name: str) -> Optional[str]:
        """
        Get environment variable with fallback to Streamlit secrets.
        
        Args:
            var_name: Name of the environment variable
            
        Returns:
            Value of the environment variable or None if not found
        """
        value = os.environ.get(var_name)
        if value is not None and value.strip() != "":
            return value.strip()
        
        # Fallback to Streamlit secrets (if secrets.toml exists)
        # Note: Accessing st.secrets triggers file lookup, which raises an error if secrets.toml doesn't exist
        try:
            if var_name in st.secrets:
                secret_value = st.secrets[var_name]
                if isinstance(secret_value, str):
                    if secret_value.strip() != "":
                        return secret_value.strip()
                elif secret_value is not None:
                    return secret_value
        except (FileNotFoundError, KeyError, AttributeError):
            pass
        
        return None
    
    @staticmethod
    def ensure_secrets_file():
        """
        Create Streamlit secrets file from environment variables if it doesn't exist.
        This is used for deployment scenarios.
        """
        if not Config.get_env_variable(Config.AUTH_CLIENT_ID):
            return
            
        secrets_path = '.streamlit/secrets.toml'
        if os.path.exists(secrets_path):
            return
            
        os.makedirs('.streamlit', exist_ok=True)
        
        # Required environment variables for secrets file
        required_vars = [
            Config.OPENROUTER_API_KEY,
            Config.OPENROUTER_BASE_URL,
            Config.LANGSMITH_API_KEY,
            Config.LANGSMITH_ENDPOINT,
            Config.VOYAGE_API_KEY,
            Config.DB_URL,
            Config.AUTH_REDIRECT_URI,
            Config.AUTH_COOKIE_SECRET,
            Config.AUTH_CLIENT_ID,
            Config.AUTH_CLIENT_SECRET,
            Config.AUTH_SERVER_METADATA_URL,
        ]
        
        secrets_content = "# API Keys and URLs\n"
        for var in required_vars[:5]:  # API keys section
            value = Config.get_env_variable(var)
            if value:
                secrets_content += f'{var} = "{value}"\n'
        
        secrets_content += f'\nLANGSMITH_TRACING = {str(Config.LANGSMITH_TRACING).lower()}\n'
        secrets_content += f'LANGSMITH_PROJECT = "{Config.LANGSMITH_PROJECT}"\n'
        
        secrets_content += "\n# Models\n"
        for var in (
            Config.DEFAULT_MODEL,
            Config.FALLBACK_MODEL,
            Config.FLASH_MODEL,
            Config.AVAILABLE_MODELS,
        ):
            value = Config.get_env_variable(var)
            if value:
                secrets_content += f'{var} = "{value}"\n'

        secrets_content += "\n# Database\n"
        db_url = Config.get_env_variable(Config.DB_URL)
        if db_url:
            secrets_content += f'{Config.DB_URL} = "{db_url}"\n'
        
        secrets_content += f"\n# Debug settings\nDEBUGGING = {str(Config.DEBUGGING).lower()}\n"
        
        secrets_content += "\n[auth]\n"
        auth_vars = required_vars[6:]  # Auth variables
        for var in auth_vars:
            value = Config.get_env_variable(var)
            if value:
                # Remove AUTH_ prefix for secrets file
                key = var.lower().replace('auth_', '')
                secrets_content += f'{key} = "{value}"\n'
        
        try:
            with open(secrets_path, 'w') as f:
                f.write(secrets_content)
        except Exception as e:
            st.error(f"Failed to create secrets file: {str(e)}")
    
    @staticmethod
    def get_openrouter_config() -> dict:
        """Get OpenRouter API configuration."""
        return {
            "openai_api_key": Config.get_env_variable(Config.OPENROUTER_API_KEY),
            "openai_api_base": Config.get_env_variable(Config.OPENROUTER_BASE_URL),
        }

    @staticmethod
    def get_default_model() -> str:
        """Get default LLM model name."""
        return Config.get_env_variable(Config.DEFAULT_MODEL) or Config.FALLBACK_DEFAULT_MODEL

    @staticmethod
    def get_fallback_model() -> Optional[str]:
        return Config.get_env_variable(Config.FALLBACK_MODEL)

    @staticmethod
    def get_chat_model_config(
        model_name: Optional[str] = None, *, route_fallback: bool = True
    ) -> dict:
        main_model = model_name or Config.get_default_model()
        fallback_model = Config.get_fallback_model() if route_fallback else None
        return {
            **Config.get_openrouter_config(),
            "model_name": main_model,
            "extra_body": (
                {"models": [main_model, fallback_model]}
                if fallback_model and fallback_model != main_model
                else None
            ),
            "max_tokens": Config.get_chat_max_output_tokens(),
            "timeout": float(os.environ.get("OPENROUTER_TIMEOUT_SECONDS", "45")),
            "max_retries": int(os.environ.get("OPENROUTER_MAX_RETRIES", "1")),
        }

    @staticmethod
    def get_flash_model() -> str:
        """Get flash LLM model name."""
        return Config.get_env_variable(Config.FLASH_MODEL) or Config.get_default_model()

    @staticmethod
    def get_chat_max_output_tokens() -> int:
        limit = int(os.environ.get("CHAT_MAX_OUTPUT_TOKENS", "").strip() or "32768")
        if limit < 1:
            raise ValueError("CHAT_MAX_OUTPUT_TOKENS must be a positive integer.")
        return limit

    @staticmethod
    def get_available_models() -> list[str]:
        """Get available model options for the single-agent selector."""
        default_model = Config.get_default_model()
        raw = Config.get_env_variable(Config.AVAILABLE_MODELS)
        if raw:
            if isinstance(raw, (list, tuple)):
                models = [str(m).strip() for m in raw if str(m).strip()]
            else:
                models = [m.strip() for m in str(raw).split(",") if m.strip()]
            if models:
                return list(dict.fromkeys([default_model, *models]))
        return [default_model]
    
    @staticmethod
    def get_database_url() -> Optional[str]:
        """Get database URL."""
        # return Config.get_env_variable(Config.DB_URL)
        return "sqlite:///local_database.db"
    
    @staticmethod
    def get_voyage_api_key() -> Optional[str]:
        """Get Voyage AI API key."""
        return Config.get_env_variable(Config.VOYAGE_API_KEY)
    
    @staticmethod
    def is_debugging() -> bool:
        """Check if debugging mode is enabled."""
        debug_value = Config.get_env_variable("DEBUGGING")
        if isinstance(debug_value, bool):
            return debug_value
        if isinstance(debug_value, str):
            return debug_value.strip().lower() in {"1", "true", "yes", "on"}
        return Config.DEBUGGING


# Initialize configuration on import
Config.ensure_secrets_file()
