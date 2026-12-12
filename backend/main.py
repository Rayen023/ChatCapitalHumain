"""FastAPI application composition root for ChatCapitalHumain."""

import logging

from dotenv import load_dotenv

from backend.core.app_factory import create_chat_app
from backend.domain.config import CLIENT_BUILD_DIR
from backend.domain.routes import router as capital_router

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

app = create_chat_app(
    title="Capital Humain",
    version="0.2.0",
    client_build_dir=CLIENT_BUILD_DIR,
    api_routers=(capital_router,),
)
