"""FastAPI routes for ChatCapitalHumain."""

import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel, Field

from backend.core.config import get_env_bool
from backend.core.limits import enforce_chat_rate_limit, enforce_transcribe_rate_limit
from backend.core.sse import TurnRegistry, stream_sse_response
from backend.core.transcription import (
    TranscribeRequest,
    TranscribeResponse,
    transcribe_audio_base64,
)
from backend.domain.agents import (
    stream_direct_events,
    stream_mock_events,
    stream_review_events,
)
from backend.domain.catalog import get_catalog_payload
from backend.domain.search import search_survey_questions

router = APIRouter(prefix="/api")
turn_registry = TurnRegistry()


class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=50000)


class ChatRequest(BaseModel):
    turn_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=10000)
    conversation_id: str | None = Field(default=None, max_length=128)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=200)
    mode: Literal["direct", "review"] = "direct"
    action: Literal["approve", "cancel"] | None = None


class QuestionSearchRequest(BaseModel):
    query: str = Field(default="", max_length=500)
    topic: str | None = Field(default=None, max_length=200)
    type_id: int | None = Field(default=None, ge=1, le=5)
    question_id: int | None = Field(default=None, ge=1, le=52)


@router.get("/catalog")
async def catalog_endpoint(lang: Literal["fr", "en"] = "fr") -> dict[str, Any]:
    return get_catalog_payload(lang)


@router.post("/questions/search")
async def search_questions_endpoint(payload: QuestionSearchRequest) -> dict[str, Any]:
    results = search_survey_questions(
        query=payload.query,
        topic=payload.topic,
        type_id=payload.type_id,
        question_id=payload.question_id,
    )
    return {"results": results}


@router.post("/chat", dependencies=[Depends(enforce_chat_rate_limit)])
async def chat_endpoint(payload: ChatRequest, request: Request) -> StreamingResponse:
    conversation_id = (payload.conversation_id or "").strip() or str(uuid.uuid4())

    lc_history: list[HumanMessage | AIMessage] = [
        HumanMessage(content=m.content)
        if m.role == "user"
        else AIMessage(content=m.content)
        for m in payload.history
    ]

    def _producer():
        if get_env_bool("CHAT_MOCK_AGENT"):
            return stream_mock_events(
                message=payload.message,
                turn_id=payload.turn_id,
                conversation_id=conversation_id,
                is_disconnected=request.is_disconnected,
            )
        if payload.mode == "review":
            return stream_review_events(
                message=payload.message,
                history=lc_history,
                action=payload.action,
                turn_id=payload.turn_id,
                conversation_id=conversation_id,
                is_disconnected=request.is_disconnected,
            )
        return stream_direct_events(
            lc_messages=[*lc_history, HumanMessage(content=payload.message)],
            turn_id=payload.turn_id,
            conversation_id=conversation_id,
            is_disconnected=request.is_disconnected,
        )

    return stream_sse_response(payload.turn_id, turn_registry, _producer)


@router.post(
    "/transcribe",
    response_model=TranscribeResponse,
    dependencies=[Depends(enforce_transcribe_rate_limit)],
)
async def transcribe_endpoint(payload: TranscribeRequest) -> TranscribeResponse:
    text = await transcribe_audio_base64(payload.audio_base64, payload.format)
    return TranscribeResponse(text=text)
