"""Agentic chunking strategy - LLM-powered intelligent chunking."""

import json
import re
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.core.logging import get_logger
from app.services.chunker.strategies.base import ChunkData, ChunkingStrategy

logger = get_logger(__name__)


class AgenticChunkingStrategy(ChunkingStrategy):
    """
    Agentic chunking using LLM to intelligently split text.

    The LLM analyzes content and determines optimal split points
    based on topic coherence and semantic boundaries.
    """

    def __init__(
        self,
        min_tokens: int = 500,
        max_tokens: int = 1000,
        overlap_tokens: int = 100,
        llm_provider: str = "openai",
        llm_model: Optional[str] = None,
    ):
        self.min_tokens = min_tokens
        self.max_tokens = max_tokens
        self.overlap_tokens = overlap_tokens
        self.llm_provider = llm_provider
        self.llm_model = llm_model
        self._llm = None

    def _init_llm(self):
        """Initialize LLM client lazily."""
        if self._llm is not None:
            return

        try:
            if self.llm_provider == "openai" and settings.OPENAI_API_KEY:
                from openai import OpenAI

                self._llm = OpenAI(api_key=settings.OPENAI_API_KEY)
                self._llm_type = "openai"
                logger.info("Initialized OpenAI for agentic chunking")

            elif self.llm_provider == "gemini" and settings.GOOGLE_API_KEY:
                import google.generativeai as genai

                genai.configure(api_key=settings.GOOGLE_API_KEY)
                self._llm = genai.GenerativeModel(self.llm_model or "gemini-1.5-flash")
                self._llm_type = "gemini"
                logger.info("Initialized Gemini for agentic chunking")

            elif self.llm_provider == "claude" and settings.ANTHROPIC_API_KEY:
                from anthropic import Anthropic

                self._llm = Anthropic(api_key=settings.ANTHROPIC_API_KEY)
                self._llm_type = "claude"
                logger.info("Initialized Claude for agentic chunking")

        except Exception as e:
            logger.warning(f"Failed to initialize LLM: {e}")

    @property
    def name(self) -> str:
        return "agentic"

    def get_config(self) -> Dict[str, Any]:
        return {
            "min_tokens": self.min_tokens,
            "max_tokens": self.max_tokens,
            "overlap_tokens": self.overlap_tokens,
            "llm_provider": self.llm_provider,
            "llm_model": self.llm_model,
        }

    def chunk(self, text: str, metadata: Dict[str, Any]) -> List[ChunkData]:
        """Split text using LLM intelligence."""
        if not text.strip():
            return []

        self._init_llm()

        if self._llm is None:
            # Fallback to hybrid
            logger.warning("LLM not available, falling back to hybrid chunking")
            from app.services.chunker.strategies.hybrid import HybridChunkingStrategy

            fallback = HybridChunkingStrategy(
                min_tokens=self.min_tokens,
                max_tokens=self.max_tokens,
                overlap_tokens=self.overlap_tokens,
            )
            return fallback.chunk(text, metadata)

        # For very long texts, process in segments
        if len(text) > 15000:
            return self._chunk_long_text(text, metadata)

        # Get LLM to identify chunks
        chunk_boundaries = self._get_chunk_boundaries(text)

        if not chunk_boundaries:
            # Fallback if LLM fails
            from app.services.chunker.strategies.hybrid import HybridChunkingStrategy

            fallback = HybridChunkingStrategy()
            return fallback.chunk(text, metadata)

        # Create chunks from boundaries
        chunks = self._create_chunks(text, chunk_boundaries, metadata)

        # Add overlap
        chunks = self._add_overlap(chunks, self.overlap_tokens)

        logger.debug(f"Agentic chunking created {len(chunks)} chunks")
        return chunks

    def _get_chunk_boundaries(self, text: str) -> List[Dict[str, Any]]:
        """Use LLM to identify optimal chunk boundaries."""
        prompt = f"""Analyze the following text and identify natural topic boundaries for chunking.
Return a JSON array of chunks with these fields:
- start: starting character index
- end: ending character index
- topic: brief description of the chunk's topic (in Vietnamese)

Requirements:
- Each chunk should be 500-1000 tokens (roughly 2000-4000 characters)
- Split at natural topic boundaries
- Ensure chunks are semantically coherent
- Return valid JSON only

Text:
{text[:12000]}

JSON response:"""

        try:
            if self._llm_type == "openai":
                response = self._llm.chat.completions.create(
                    model=self.llm_model or "gpt-4o-mini",
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=2000,
                )
                result = response.choices[0].message.content

            elif self._llm_type == "gemini":
                response = self._llm.generate_content(prompt)
                result = response.text

            elif self._llm_type == "claude":
                response = self._llm.messages.create(
                    model=self.llm_model or "claude-3-haiku-20240307",
                    max_tokens=2000,
                    messages=[{"role": "user", "content": prompt}],
                )
                result = response.content[0].text

            else:
                return []

            # Parse JSON from response
            json_match = re.search(r"\[.*\]", result, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())

        except Exception as e:
            logger.error(f"LLM chunking failed: {e}")

        return []

    def _create_chunks(
        self,
        text: str,
        boundaries: List[Dict[str, Any]],
        metadata: Dict[str, Any],
    ) -> List[ChunkData]:
        """Create chunks from LLM-identified boundaries."""
        chunks = []

        for boundary in boundaries:
            try:
                start = int(boundary.get("start", 0))
                end = int(boundary.get("end", len(text)))
                topic = boundary.get("topic", "")

                content = text[start:end].strip()
                if not content:
                    continue

                token_count = self._count_tokens(content)

                chunks.append(
                    ChunkData(
                        content=content,
                        token_count=token_count,
                        metadata={
                            **metadata,
                            "position_start": start,
                            "position_end": end,
                            "semantic_topic": topic,
                        },
                    )
                )

            except (ValueError, KeyError) as e:
                logger.warning(f"Invalid boundary: {boundary}, error: {e}")
                continue

        return chunks

    def _chunk_long_text(
        self,
        text: str,
        metadata: Dict[str, Any],
    ) -> List[ChunkData]:
        """Process very long text in segments."""
        segment_size = 10000
        segments = []

        for i in range(0, len(text), segment_size):
            segment = text[i : i + segment_size + 500]  # Small overlap
            segments.append((i, segment))

        all_chunks = []
        for base_pos, segment in segments:
            boundaries = self._get_chunk_boundaries(segment)

            for boundary in boundaries:
                boundary["start"] = boundary.get("start", 0) + base_pos
                boundary["end"] = boundary.get("end", 0) + base_pos

            chunks = self._create_chunks(text, boundaries, metadata)
            all_chunks.extend(chunks)

        # Deduplicate and sort
        seen_starts = set()
        unique_chunks = []
        for chunk in sorted(all_chunks, key=lambda c: c.metadata.get("position_start", 0)):
            start = chunk.metadata.get("position_start", 0)
            if start not in seen_starts:
                seen_starts.add(start)
                unique_chunks.append(chunk)

        return unique_chunks
