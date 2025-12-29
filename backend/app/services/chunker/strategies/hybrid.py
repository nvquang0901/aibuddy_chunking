"""Hybrid chunking strategy - Structure-based + Semantic."""

import re
from typing import Any, Dict, List

from app.core.logging import get_logger
from app.services.chunker.strategies.base import ChunkData, ChunkingStrategy

logger = get_logger(__name__)


class HybridChunkingStrategy(ChunkingStrategy):
    """
    Hybrid chunking combining structure-based and semantic splitting.

    Step 1: Split by structure (headings, paragraphs)
    Step 2: For blocks > max_tokens, apply semantic splitting
    """

    def __init__(
        self,
        min_tokens: int = 300,
        max_tokens: int = 800,
        overlap_tokens: int = 100,
        similarity_threshold: float = 0.7,
    ):
        self.min_tokens = min_tokens
        self.max_tokens = max_tokens
        self.overlap_tokens = overlap_tokens
        self.similarity_threshold = similarity_threshold

    @property
    def name(self) -> str:
        return "hybrid"

    def get_config(self) -> Dict[str, Any]:
        return {
            "min_tokens": self.min_tokens,
            "max_tokens": self.max_tokens,
            "overlap_tokens": self.overlap_tokens,
            "similarity_threshold": self.similarity_threshold,
        }

    def chunk(self, text: str, metadata: Dict[str, Any]) -> List[ChunkData]:
        """Split text using hybrid approach."""
        if not text.strip():
            return []

        # Step 1: Structure-based splitting
        blocks = self._split_by_structure(text)

        # Step 2: Process each block
        chunks = []
        position = 0

        for block in blocks:
            block_tokens = self._count_tokens(block)

            if block_tokens < self.min_tokens:
                # Too small, will be merged later
                chunks.append(
                    ChunkData(
                        content=block,
                        token_count=block_tokens,
                        metadata={
                            **metadata,
                            "position_start": position,
                            "position_end": position + len(block),
                        },
                    )
                )
            elif block_tokens > self.max_tokens:
                # Too large, apply semantic splitting
                sub_chunks = self._split_semantically(block, metadata, position)
                chunks.extend(sub_chunks)
            else:
                # Just right
                chunks.append(
                    ChunkData(
                        content=block,
                        token_count=block_tokens,
                        metadata={
                            **metadata,
                            "position_start": position,
                            "position_end": position + len(block),
                        },
                    )
                )

            position += len(block)

        # Merge small chunks
        chunks = self._merge_small_chunks(chunks, self.min_tokens)

        # Add overlap
        chunks = self._add_overlap(chunks, self.overlap_tokens)

        logger.debug(f"Hybrid chunking created {len(chunks)} chunks")
        return chunks

    def _split_by_structure(self, text: str) -> List[str]:
        """Split text by structural elements."""
        blocks = []

        # Split by headings
        heading_pattern = r"(?:^|\n)(#{1,6}\s+.+?|(?:CHƯƠNG|Chương|BÀI|Bài|PHẦN|Phần|MỤC|Mục)\s+\d+[^\n]*)"

        # Split by double newlines (paragraphs)
        parts = re.split(r"\n\n+", text)

        for part in parts:
            part = part.strip()
            if not part:
                continue

            # Check if this is a heading
            if re.match(heading_pattern, part):
                blocks.append(part)
            else:
                # Split long paragraphs by sentences if needed
                if len(part) > 2000:
                    sentences = self._split_into_sentences(part)
                    current_block = []
                    current_len = 0

                    for sentence in sentences:
                        if current_len + len(sentence) > 1500:
                            if current_block:
                                blocks.append(" ".join(current_block))
                            current_block = [sentence]
                            current_len = len(sentence)
                        else:
                            current_block.append(sentence)
                            current_len += len(sentence)

                    if current_block:
                        blocks.append(" ".join(current_block))
                else:
                    blocks.append(part)

        return blocks

    def _split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences."""
        # Vietnamese sentence endings
        pattern = r"(?<=[.!?。])\s+"
        sentences = re.split(pattern, text)
        return [s.strip() for s in sentences if s.strip()]

    def _split_semantically(
        self,
        text: str,
        metadata: Dict[str, Any],
        base_position: int,
    ) -> List[ChunkData]:
        """Split large block semantically based on sentence similarity."""
        sentences = self._split_into_sentences(text)

        if len(sentences) <= 1:
            return [
                ChunkData(
                    content=text,
                    token_count=self._count_tokens(text),
                    metadata={
                        **metadata,
                        "position_start": base_position,
                        "position_end": base_position + len(text),
                    },
                )
            ]

        # Simple heuristic: split at sentence boundaries aiming for target size
        target_tokens = (self.min_tokens + self.max_tokens) // 2
        chunks = []
        current_sentences = []
        current_tokens = 0
        position = base_position

        for sentence in sentences:
            sentence_tokens = self._count_tokens(sentence)

            if current_tokens + sentence_tokens > self.max_tokens and current_sentences:
                # Save current chunk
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

        # Add remaining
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
