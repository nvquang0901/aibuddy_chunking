"""Chat/RAG endpoints."""

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.chat import ChatRequest, ChatResponse, LLMProvider
from app.services.rag_service import get_rag_service

router = APIRouter()


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    """
    RAG-based Q&A with the book collection.

    - **question**: Question in Vietnamese
    - **series_id/grade_id/book_id**: Scope for search
    - **provider**: LLM provider (openai, gemini, claude, ollama)
    - **model**: Specific model to use
    """
    rag_service = await get_rag_service(db)
    return await rag_service.chat(request)


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """
    RAG-based Q&A with streaming response (SSE).

    Returns Server-Sent Events with tokens as they are generated.
    """
    rag_service = await get_rag_service(db)

    return StreamingResponse(
        rag_service.stream_chat(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/providers")
async def list_providers() -> dict:
    """List available LLM providers and their models."""
    return {
        "providers": [
            {
                "id": "openai",
                "name": "OpenAI",
                "models": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo"],
                "default": "gpt-4o-mini",
            },
            {
                "id": "gemini",
                "name": "Google Gemini",
                "models": ["gemini-pro", "gemini-1.5-pro", "gemini-1.5-flash"],
                "default": "gemini-1.5-flash",
            },
            {
                "id": "claude",
                "name": "Anthropic Claude",
                "models": ["claude-3-opus-20240229", "claude-3-sonnet-20240229", "claude-3-haiku-20240307"],
                "default": "claude-3-haiku-20240307",
            },
            {
                "id": "ollama",
                "name": "Ollama (Local)",
                "models": ["llama3", "llama3.2", "mistral", "qwen2", "phi3"],
                "default": "llama3",
            },
        ]
    }


@router.get("/settings")
async def get_chat_settings() -> dict:
    """Get current chat/RAG settings."""
    return {
        "default_provider": LLMProvider.OPENAI.value,
        "default_model": "gpt-4o-mini",
        "default_temperature": 0.7,
        "default_max_tokens": 1024,
        "default_top_k": 5,
        "expand_context": True,
    }
