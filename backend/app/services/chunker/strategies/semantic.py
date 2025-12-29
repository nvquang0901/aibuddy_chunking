"""Semantic chunking strategy - Embedding-based topic boundary detection."""

import re
from typing import Any, Dict, List, Optional

import numpy as np

from app.core.logging import get_logger
from app.services.chunker.strategies.base import ChunkData, ChunkingStrategy

logger = get_logger(__name__)


class SemanticChunkingStrategy(ChunkingStrategy):
    """
    Semantic chunking using embedding similarity to detect topic boundaries.

    Embeds each sentence and splits at points where similarity drops significantly.
    """

    def __init__(
        self,
        min_tokens: int = 400,
        max_tokens: int = 600,
        overlap_tokens: int = 50,
        similarity_threshold: float = 0.7,
        embedding_model: Optional[str] = None,
    ):
        self.min_tokens = min_tokens
        self.max_tokens = max_tokens
        self.overlap_tokens = overlap_tokens
        self.similarity_threshold = similarity_threshold
        self.embedding_model = embedding_model
        self._embedder = None

    def _init_embedder(self):
        """Initialize embedding model lazily."""
        if self._embedder is None:
            try:
                from sentence_transformers import SentenceTransformer

                model_name = self.embedding_model or "BAAI/bge-m3"
                self._embedder = SentenceTransformer(model_name)
                logger.info(f"Initialized embedding model: {model_name}")
            except Exception as e:
                logger.warning(f"Failed to initialize embedder: {e}")

    @property
    def name(self) -> str:
        return "semantic"

    def get_config(self) -> Dict[str, Any]:
        return {
            "min_tokens": self.min_tokens,
            "max_tokens": self.max_tokens,
            "overlap_tokens": self.overlap_tokens,
            "similarity_threshold": self.similarity_threshold,
            "embedding_model": self.embedding_model,
        }

    def chunk(self, text: str, metadata: Dict[str, Any]) -> List[ChunkData]:
        """Split text based on semantic similarity."""
        if not text.strip():
            return []

        sentences = self._split_into_sentences(text)
        if len(sentences) <= 1:
            return [
                ChunkData(
                    content=text,
                    token_count=self._count_tokens(text),
                    metadata=metadata,
                )
            ]

        # Get embeddings for sentences
        embeddings = self._get_embeddings(sentences)

        if embeddings is None:
            # Fallback to simple splitting
            return self._simple_split(text, metadata)

        # Find split points based on similarity drops
        split_indices = self._find_split_points(embeddings)

        # Create chunks from split points
        chunks = self._create_chunks_from_splits(
            sentences, split_indices, metadata
        )

        # Merge small chunks and add overlap
        chunks = self._merge_small_chunks(chunks, self.min_tokens)
        chunks = self._add_overlap(chunks, self.overlap_tokens)

        logger.debug(f"Semantic chunking created {len(chunks)} chunks")
        return chunks

    def _split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences."""
        pattern = r"(?<=[.!?。])\s+"
        sentences = re.split(pattern, text)
        return [s.strip() for s in sentences if s.strip()]

    def _get_embeddings(self, sentences: List[str]) -> Optional[np.ndarray]:
        """Get embeddings for sentences."""
        self._init_embedder()

        if self._embedder is None:
            return None

        try:
            embeddings = self._embedder.encode(
                sentences,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            return embeddings
        except Exception as e:
            logger.error(f"Embedding failed: {e}")
            return None

    def _find_split_points(self, embeddings: np.ndarray) -> List[int]:
        """Find indices where topic changes occur."""
        if len(embeddings) < 2:
            return []

        # Calculate cosine similarities between consecutive sentences
        similarities = []
        for i in range(len(embeddings) - 1):
            sim = np.dot(embeddings[i], embeddings[i + 1])
            similarities.append(sim)

        # Find points where similarity drops below threshold
        split_points = []
        current_tokens = 0

        for i, sim in enumerate(similarities):
            # Estimate tokens in sentences so far
            # (simplified - in practice would track actual tokens)
            if sim < self.similarity_threshold and current_tokens >= self.min_tokens:
                split_points.append(i + 1)
                current_tokens = 0
            else:
                current_tokens += 50  # Rough estimate per sentence

        return split_points

    def _create_chunks_from_splits(
        self,
        sentences: List[str],
        split_indices: List[int],
        metadata: Dict[str, Any],
    ) -> List[ChunkData]:
        """Create chunks based on split indices."""
        chunks = []
        start_idx = 0
        position = 0

        split_indices = split_indices + [len(sentences)]  # Add end

        for end_idx in split_indices:
            chunk_sentences = sentences[start_idx:end_idx]
            if not chunk_sentences:
                continue

            content = " ".join(chunk_sentences)
            token_count = self._count_tokens(content)

            # Split if still too large
            if token_count > self.max_tokens:
                sub_chunks = self._split_large_chunk(
                    content, metadata, position
                )
                chunks.extend(sub_chunks)
            else:
                chunks.append(
                    ChunkData(
                        content=content,
                        token_count=token_count,
                        metadata={
                            **metadata,
                            "position_start": position,
                            "position_end": position + len(content),
                        },
                    )
                )

            position += len(content) + 1
            start_idx = end_idx

        return chunks

    def _split_large_chunk(
        self,
        text: str,
        metadata: Dict[str, Any],
        base_position: int,
    ) -> List[ChunkData]:
        """Split a chunk that's too large."""
        sentences = self._split_into_sentences(text)
        chunks = []
        current_sentences = []
        current_tokens = 0
        position = base_position

        for sentence in sentences:
            sentence_tokens = self._count_tokens(sentence)

            if current_tokens + sentence_tokens > self.max_tokens and current_sentences:
                content = " ".join(current_sentences)
                chunks.append(
                    ChunkData(
                        content=content,
                        token_count=current_tokens,
                        metadata={
                            **metadata,
                            "position_start": position,
                            "position_end": position + len(content),
                        },
                    )
                )
                position += len(content) + 1
                current_sentences = [sentence]
                current_tokens = sentence_tokens
            else:
                current_sentences.append(sentence)
                current_tokens += sentence_tokens

        if current_sentences:
            content = " ".join(current_sentences)
            chunks.append(
                ChunkData(
                    content=content,
                    token_count=current_tokens,
                    metadata={
                        **metadata,
                        "position_start": position,
                        "position_end": position + len(content),
                    },
                )
            )

        return chunks

    def _simple_split(self, text: str, metadata: Dict[str, Any]) -> List[ChunkData]:
        """Fallback simple splitting when embeddings unavailable."""
        from app.services.chunker.strategies.recursive import RecursiveChunkingStrategy

        fallback = RecursiveChunkingStrategy(
            chunk_size=self.max_tokens,
            overlap=self.overlap_tokens,
        )
        return fallback.chunk(text, metadata)
