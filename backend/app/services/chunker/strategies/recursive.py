"""Recursive chunking strategy - Hierarchical separators splitting."""

from typing import Any, Dict, List

from app.core.logging import get_logger
from app.services.chunker.strategies.base import ChunkData, ChunkingStrategy

logger = get_logger(__name__)


class RecursiveChunkingStrategy(ChunkingStrategy):
    """
    Recursive chunking using hierarchical separators.

    Splits text using a hierarchy of separators:
    1. Double newlines (paragraphs)
    2. Single newlines
    3. Sentences (periods)
    4. Spaces (words)
    """

    def __init__(
        self,
        chunk_size: int = 800,
        overlap: int = 100,
        separators: List[str] = None,
    ):
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.separators = separators or ["\n\n", "\n", ". ", " "]

    @property
    def name(self) -> str:
        return "recursive"

    def get_config(self) -> Dict[str, Any]:
        return {
            "chunk_size": self.chunk_size,
            "overlap": self.overlap,
            "separators": self.separators,
        }

    def chunk(self, text: str, metadata: Dict[str, Any]) -> List[ChunkData]:
        """Split text recursively using hierarchical separators."""
        if not text.strip():
            return []

        chunks = self._split_recursive(text, self.separators)

        # Convert to ChunkData with metadata
        result = []
        position = 0

        for content in chunks:
            if not content.strip():
                continue

            token_count = self._count_tokens(content)

            result.append(
                ChunkData(
                    content=content.strip(),
                    token_count=token_count,
                    metadata={
                        **metadata,
                        "position_start": position,
                        "position_end": position + len(content),
                    },
                )
            )

            position += len(content)

        logger.debug(f"Recursive chunking created {len(result)} chunks")
        return result

    def _split_recursive(
        self,
        text: str,
        separators: List[str],
    ) -> List[str]:
        """Recursively split text."""
        if not text:
            return []

        # If text is small enough, return as-is
        if self._count_tokens(text) <= self.chunk_size:
            return [text]

        # If no more separators, split by character count
        if not separators:
            return self._split_by_size(text)

        separator = separators[0]
        remaining_separators = separators[1:]

        # Split by current separator
        parts = text.split(separator)

        # If split didn't work (only one part), try next separator
        if len(parts) == 1:
            return self._split_recursive(text, remaining_separators)

        # Merge parts into chunks respecting size limit
        chunks = []
        current_chunk = ""

        for part in parts:
            # Check if adding this part would exceed limit
            test_chunk = current_chunk + separator + part if current_chunk else part
            test_tokens = self._count_tokens(test_chunk)

            if test_tokens <= self.chunk_size:
                current_chunk = test_chunk
            else:
                # Save current chunk if it exists
                if current_chunk:
                    chunks.append(current_chunk)

                # Check if part itself is too large
                part_tokens = self._count_tokens(part)
                if part_tokens > self.chunk_size:
                    # Recursively split the part
                    sub_chunks = self._split_recursive(part, remaining_separators)
                    chunks.extend(sub_chunks)
                    current_chunk = ""
                else:
                    current_chunk = part

        # Don't forget the last chunk
        if current_chunk:
            chunks.append(current_chunk)

        # Add overlap between chunks
        if self.overlap > 0:
            chunks = self._add_chunk_overlap(chunks)

        return chunks

    def _split_by_size(self, text: str) -> List[str]:
        """Split by approximate character count when no separators work."""
        # Estimate characters per chunk based on tokens
        chars_per_token = len(text) / max(self._count_tokens(text), 1)
        chars_per_chunk = int(self.chunk_size * chars_per_token)

        chunks = []
        for i in range(0, len(text), chars_per_chunk - self.overlap):
            chunk = text[i : i + chars_per_chunk]
            if chunk.strip():
                chunks.append(chunk.strip())

        return chunks

    def _add_chunk_overlap(self, chunks: List[str]) -> List[str]:
        """Add overlap between chunks."""
        if len(chunks) <= 1:
            return chunks

        result = [chunks[0]]

        for i in range(1, len(chunks)):
            prev = chunks[i - 1]
            current = chunks[i]

            # Get last N words from previous chunk for overlap
            prev_words = prev.split()
            overlap_words = prev_words[-self.overlap :] if len(prev_words) > self.overlap else prev_words

            overlapped = " ".join(overlap_words) + " " + current
            result.append(overlapped.strip())

        return result
