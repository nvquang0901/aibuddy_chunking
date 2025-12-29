"""Base class for chunking strategies."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class ChunkData:
    """Data for a single chunk."""

    content: str
    token_count: int
    metadata: Dict[str, Any] = field(default_factory=dict)


class ChunkingStrategy(ABC):
    """Abstract base class for all chunking strategies."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Strategy identifier."""
        pass

    @abstractmethod
    def chunk(self, text: str, metadata: Dict[str, Any]) -> List[ChunkData]:
        """
        Split text into chunks with metadata.

        Args:
            text: Text content to chunk
            metadata: Metadata to include with each chunk

        Returns:
            List of ChunkData objects
        """
        pass

    @abstractmethod
    def get_config(self) -> Dict[str, Any]:
        """
        Return strategy configuration.

        Returns:
            Configuration dictionary
        """
        pass

    def _count_tokens(self, text: str) -> int:
        """Count tokens in text using tiktoken."""
        try:
            import tiktoken

            enc = tiktoken.get_encoding("cl100k_base")
            return len(enc.encode(text))
        except ImportError:
            # Fallback: estimate 4 chars per token
            return len(text) // 4

    def _merge_small_chunks(
        self,
        chunks: List[ChunkData],
        min_tokens: int,
    ) -> List[ChunkData]:
        """Merge chunks that are too small."""
        if not chunks:
            return chunks

        merged = []
        current = chunks[0]

        for next_chunk in chunks[1:]:
            if current.token_count < min_tokens:
                # Merge with next chunk
                current = ChunkData(
                    content=current.content + "\n\n" + next_chunk.content,
                    token_count=current.token_count + next_chunk.token_count,
                    metadata={**current.metadata, **next_chunk.metadata},
                )
            else:
                merged.append(current)
                current = next_chunk

        merged.append(current)
        return merged

    def _add_overlap(
        self,
        chunks: List[ChunkData],
        overlap_tokens: int,
    ) -> List[ChunkData]:
        """Add overlap between chunks."""
        if not chunks or overlap_tokens <= 0:
            return chunks

        result = [chunks[0]]

        for i in range(1, len(chunks)):
            prev_content = chunks[i - 1].content
            prev_words = prev_content.split()

            # Get last N words for overlap (estimate)
            overlap_words = overlap_tokens * 2  # Rough estimate
            overlap_text = " ".join(prev_words[-overlap_words:])

            new_content = overlap_text + " " + chunks[i].content
            new_tokens = self._count_tokens(new_content)

            result.append(
                ChunkData(
                    content=new_content,
                    token_count=new_tokens,
                    metadata=chunks[i].metadata,
                )
            )

        return result
