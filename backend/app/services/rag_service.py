"""RAG (Retrieval Augmented Generation) service."""

import asyncio
import json
import time
from typing import Any, AsyncGenerator, Dict, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.models.chat import ChatRequest, ChatResponse, Citation, LLMProvider
from app.services.search_service import SearchService

logger = get_logger(__name__)


# Default models for each provider
DEFAULT_MODELS = {
    LLMProvider.OPENAI: "gpt-4o-mini",
    LLMProvider.GEMINI: "gemini-1.5-flash",
    LLMProvider.CLAUDE: "claude-3-haiku-20240307",
    LLMProvider.OLLAMA: "llama3",
}


# System prompt for RAG
SYSTEM_PROMPT = """Bạn là trợ lý giáo dục thông minh, chuyên hỗ trợ học sinh và giáo viên Việt Nam.

Nhiệm vụ của bạn:
1. Trả lời câu hỏi dựa trên nội dung sách giáo khoa được cung cấp
2. Luôn trích dẫn nguồn từ nội dung đã cho
3. Trả lời bằng tiếng Việt, rõ ràng và dễ hiểu
4. Nếu không tìm thấy thông tin trong nội dung, hãy nói rõ điều đó

Quy tắc:
- Chỉ sử dụng thông tin từ ngữ cảnh được cung cấp
- Không bịa đặt hoặc thêm thông tin không có trong nguồn
- Trích dẫn số thứ tự nguồn [1], [2], v.v. khi sử dụng thông tin
"""


class RAGService:
    """Service for RAG-based question answering."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.search_service = SearchService(session)
        self._llm_clients = {}

    def _get_llm_client(self, provider: LLMProvider):
        """Get or create LLM client for provider."""
        if provider in self._llm_clients:
            return self._llm_clients[provider]

        if provider == LLMProvider.OPENAI:
            try:
                from openai import AsyncOpenAI
                client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
                self._llm_clients[provider] = client
                return client
            except ImportError:
                raise ImportError("openai package not installed")

        elif provider == LLMProvider.GEMINI:
            try:
                import google.generativeai as genai
                genai.configure(api_key=settings.GEMINI_API_KEY)
                self._llm_clients[provider] = genai
                return genai
            except ImportError:
                raise ImportError("google-generativeai package not installed")

        elif provider == LLMProvider.CLAUDE:
            try:
                from anthropic import AsyncAnthropic
                client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
                self._llm_clients[provider] = client
                return client
            except ImportError:
                raise ImportError("anthropic package not installed")

        elif provider == LLMProvider.OLLAMA:
            try:
                from ollama import AsyncClient
                client = AsyncClient(host=settings.OLLAMA_HOST)
                self._llm_clients[provider] = client
                return client
            except ImportError:
                raise ImportError("ollama package not installed")

        raise ValueError(f"Unknown provider: {provider}")

    def _build_context(self, chunks: List[Dict[str, Any]]) -> str:
        """Build context string from retrieved chunks."""
        context_parts = []

        for i, chunk in enumerate(chunks, 1):
            payload = chunk.get("payload", {})
            content = payload.get("content", "")

            # Build source info
            source_parts = []
            if payload.get("series_code"):
                source_parts.append(payload["series_code"])
            if payload.get("grade_number"):
                source_parts.append(f"Lớp {payload['grade_number']}")
            if payload.get("chapter_title"):
                source_parts.append(payload["chapter_title"])
            if payload.get("section_title"):
                source_parts.append(payload["section_title"])

            source = " > ".join(source_parts) if source_parts else "Unknown"

            context_parts.append(f"[{i}] Nguồn: {source}\n{content}")

        return "\n\n---\n\n".join(context_parts)

    def _build_citations(self, chunks: List[Dict[str, Any]]) -> List[Citation]:
        """Build citation list from chunks."""
        citations = []

        for chunk in chunks:
            payload = chunk.get("payload", {})

            citation = Citation(
                chunk_id=UUID(chunk["id"]),
                content=payload.get("content", "")[:200] + "...",
                score=chunk.get("score", 0.0),
                series_code=payload.get("series_code", ""),
                grade_number=payload.get("grade_number", 0),
                book_title=payload.get("book_title"),
                chapter_title=payload.get("chapter_title"),
                section_title=payload.get("section_title"),
                page_number=payload.get("page_number"),
            )
            citations.append(citation)

        return citations

    async def chat(self, request: ChatRequest) -> ChatResponse:
        """
        Process a chat request with RAG.

        Args:
            request: Chat request with question and settings

        Returns:
            Chat response with answer and citations
        """
        start_time = time.time()

        # Build filter conditions
        filter_conditions = {}
        if request.series_id:
            filter_conditions["series_id"] = str(request.series_id)
        if request.grade_id:
            filter_conditions["grade_id"] = str(request.grade_id)
        if request.book_id:
            filter_conditions["book_id"] = str(request.book_id)

        # Retrieve relevant chunks
        retrieval_start = time.time()

        if request.expand_context:
            chunks = await self.search_service.search_with_context_expansion(
                query=request.question,
                top_k=request.top_k,
                expand_to_section=True,
                filter_conditions=filter_conditions if filter_conditions else None,
            )
        else:
            chunks = await self.search_service.search_chunks(
                query=request.question,
                top_k=request.top_k,
                filter_conditions=filter_conditions if filter_conditions else None,
            )

        retrieval_time = (time.time() - retrieval_start) * 1000

        # Build context and citations
        context = self._build_context(chunks)
        citations = self._build_citations(chunks)

        # Build prompt
        user_prompt = f"""Ngữ cảnh từ sách giáo khoa:

{context}

---

Câu hỏi: {request.question}

Hãy trả lời câu hỏi dựa trên ngữ cảnh trên. Nhớ trích dẫn nguồn [1], [2], v.v."""

        # Get model
        model = request.model or DEFAULT_MODELS.get(request.provider)

        # Generate answer
        generation_start = time.time()
        answer = await self._generate(
            provider=request.provider,
            model=model,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )
        generation_time = (time.time() - generation_start) * 1000

        total_time = (time.time() - start_time) * 1000

        return ChatResponse(
            question=request.question,
            answer=answer,
            citations=citations,
            provider=request.provider,
            model=model,
            retrieval_time_ms=round(retrieval_time, 2),
            generation_time_ms=round(generation_time, 2),
            total_time_ms=round(total_time, 2),
        )

    async def _generate(
        self,
        provider: LLMProvider,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Generate response using specified LLM."""
        try:
            if provider == LLMProvider.OPENAI:
                return await self._generate_openai(
                    model, system_prompt, user_prompt, temperature, max_tokens
                )
            elif provider == LLMProvider.GEMINI:
                return await self._generate_gemini(
                    model, system_prompt, user_prompt, temperature, max_tokens
                )
            elif provider == LLMProvider.CLAUDE:
                return await self._generate_claude(
                    model, system_prompt, user_prompt, temperature, max_tokens
                )
            elif provider == LLMProvider.OLLAMA:
                return await self._generate_ollama(
                    model, system_prompt, user_prompt, temperature, max_tokens
                )
            else:
                raise ValueError(f"Unknown provider: {provider}")

        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
            return f"Xin lỗi, đã xảy ra lỗi khi xử lý câu hỏi của bạn: {str(e)}"

    async def _generate_openai(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Generate using OpenAI."""
        client = self._get_llm_client(LLMProvider.OPENAI)

        response = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )

        return response.choices[0].message.content

    async def _generate_gemini(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Generate using Google Gemini."""
        genai = self._get_llm_client(LLMProvider.GEMINI)

        gemini_model = genai.GenerativeModel(
            model_name=model,
            system_instruction=system_prompt,
        )

        response = await asyncio.to_thread(
            gemini_model.generate_content,
            user_prompt,
            generation_config=genai.GenerationConfig(
                temperature=temperature,
                max_output_tokens=max_tokens,
            ),
        )

        return response.text

    async def _generate_claude(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Generate using Anthropic Claude."""
        client = self._get_llm_client(LLMProvider.CLAUDE)

        response = await client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )

        return response.content[0].text

    async def _generate_ollama(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Generate using Ollama (local)."""
        client = self._get_llm_client(LLMProvider.OLLAMA)

        response = await client.chat(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            options={
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        )

        return response["message"]["content"]

    async def stream_chat(
        self,
        request: ChatRequest,
    ) -> AsyncGenerator[str, None]:
        """
        Stream chat response as Server-Sent Events.

        Args:
            request: Chat request

        Yields:
            SSE formatted tokens
        """
        # Retrieve context
        filter_conditions = {}
        if request.series_id:
            filter_conditions["series_id"] = str(request.series_id)
        if request.grade_id:
            filter_conditions["grade_id"] = str(request.grade_id)
        if request.book_id:
            filter_conditions["book_id"] = str(request.book_id)

        chunks = await self.search_service.search_chunks(
            query=request.question,
            top_k=request.top_k,
            filter_conditions=filter_conditions if filter_conditions else None,
        )

        context = self._build_context(chunks)
        citations = self._build_citations(chunks)

        user_prompt = f"""Ngữ cảnh từ sách giáo khoa:

{context}

---

Câu hỏi: {request.question}

Hãy trả lời câu hỏi dựa trên ngữ cảnh trên."""

        model = request.model or DEFAULT_MODELS.get(request.provider)

        # Stream tokens
        try:
            async for token in self._stream_generate(
                provider=request.provider,
                model=model,
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            ):
                yield f"data: {json.dumps({'token': token})}\n\n"

            # Send citations at the end
            citations_data = [c.model_dump() for c in citations]
            yield f"data: {json.dumps({'citations': citations_data, 'done': True})}\n\n"

        except Exception as e:
            logger.error(f"Streaming error: {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

        yield "data: [DONE]\n\n"

    async def _stream_generate(
        self,
        provider: LLMProvider,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> AsyncGenerator[str, None]:
        """Stream tokens from LLM."""
        if provider == LLMProvider.OPENAI:
            client = self._get_llm_client(LLMProvider.OPENAI)

            stream = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )

            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        elif provider == LLMProvider.CLAUDE:
            client = self._get_llm_client(LLMProvider.CLAUDE)

            async with client.messages.stream(
                model=model,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            ) as stream:
                async for text in stream.text_stream:
                    yield text

        else:
            # Fallback to non-streaming
            response = await self._generate(
                provider, model, system_prompt, user_prompt, temperature, max_tokens
            )
            yield response


async def get_rag_service(session: AsyncSession) -> RAGService:
    """Factory function for RAG service."""
    return RAGService(session)
