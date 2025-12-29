"""Embedding service using BAAI/bge-m3 model."""

from typing import List, Optional, Union

import numpy as np

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    """Service for generating embeddings using sentence-transformers."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        batch_size: int = 32,
    ):
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self.batch_size = batch_size or settings.EMBEDDING_BATCH_SIZE
        self.dimension = settings.EMBEDDING_DIMENSION
        self._model = None

    def _init_model(self):
        """Initialize embedding model lazily."""
        if self._model is not None:
            return

        try:
            from sentence_transformers import SentenceTransformer

            logger.info(f"Loading embedding model: {self.model_name}")
            self._model = SentenceTransformer(self.model_name)
            logger.info(f"Embedding model loaded, dimension: {self._model.get_sentence_embedding_dimension()}")
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise

    def embed(
        self,
        texts: Union[str, List[str]],
        normalize: bool = True,
    ) -> np.ndarray:
        """
        Generate embeddings for text(s).

        Args:
            texts: Single text or list of texts
            normalize: Whether to normalize embeddings

        Returns:
            Numpy array of embeddings
        """
        self._init_model()

        if isinstance(texts, str):
            texts = [texts]

        embeddings = self._model.encode(
            texts,
            batch_size=self.batch_size,
            convert_to_numpy=True,
            normalize_embeddings=normalize,
            show_progress_bar=len(texts) > 100,
        )

        return embeddings

    def embed_batch(
        self,
        texts: List[str],
        normalize: bool = True,
    ) -> List[np.ndarray]:
        """
        Generate embeddings in batches.

        Args:
            texts: List of texts
            normalize: Whether to normalize embeddings

        Returns:
            List of embedding arrays
        """
        self._init_model()

        all_embeddings = []

        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            embeddings = self.embed(batch, normalize=normalize)
            all_embeddings.extend(embeddings)

            if (i + self.batch_size) % (self.batch_size * 10) == 0:
                logger.debug(f"Embedded {i + len(batch)}/{len(texts)} texts")

        return all_embeddings

    def get_dimension(self) -> int:
        """Get embedding dimension."""
        self._init_model()
        return self._model.get_sentence_embedding_dimension()


# Singleton instance
embedding_service = EmbeddingService()
