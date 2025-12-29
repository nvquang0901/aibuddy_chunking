"""Qdrant vector store service."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from qdrant_client import QdrantClient
from qdrant_client.http import models
from qdrant_client.http.models import Distance, VectorParams

from app.core.config import settings
from app.core.logging import get_logger
from app.services.embedder import embedding_service

logger = get_logger(__name__)


# Collection names for 6-level hierarchy
COLLECTION_NAMES = {
    "series": "series_embeddings",
    "grade": "grade_embeddings",
    "book": "book_embeddings",
    "chapter": "chapter_embeddings",
    "section": "section_embeddings",
    "chunk": "chunk_embeddings",
}


class VectorStoreService:
    """Service for managing Qdrant vector database."""

    def __init__(self):
        self._client: Optional[QdrantClient] = None

    def _get_client(self) -> QdrantClient:
        """Get or create Qdrant client."""
        if self._client is None:
            self._client = QdrantClient(
                host=settings.QDRANT_HOST,
                port=settings.QDRANT_PORT,
                api_key=settings.QDRANT_API_KEY if settings.QDRANT_API_KEY else None,
                timeout=30,
            )
            logger.info(f"Connected to Qdrant at {settings.QDRANT_HOST}:{settings.QDRANT_PORT}")
        return self._client

    def init_collections(self) -> None:
        """Initialize all collections if they don't exist."""
        client = self._get_client()

        for level, collection_name in COLLECTION_NAMES.items():
            try:
                # Check if collection exists
                collections = client.get_collections().collections
                exists = any(c.name == collection_name for c in collections)

                if not exists:
                    client.create_collection(
                        collection_name=collection_name,
                        vectors_config=VectorParams(
                            size=settings.EMBEDDING_DIMENSION,
                            distance=Distance.COSINE,
                        ),
                    )
                    logger.info(f"Created collection: {collection_name}")
                else:
                    logger.debug(f"Collection already exists: {collection_name}")

            except Exception as e:
                logger.error(f"Failed to create collection {collection_name}: {e}")
                raise

    def upsert(
        self,
        collection: str,
        id: str,
        vector: List[float],
        payload: Dict[str, Any],
    ) -> None:
        """
        Upsert a single vector.

        Args:
            collection: Collection name (series, grade, book, chapter, section, chunk)
            id: Point ID (UUID as string)
            vector: Embedding vector
            payload: Metadata payload
        """
        client = self._get_client()
        collection_name = COLLECTION_NAMES.get(collection, collection)

        client.upsert(
            collection_name=collection_name,
            points=[
                models.PointStruct(
                    id=id,
                    vector=vector,
                    payload=payload,
                )
            ],
        )

    def upsert_batch(
        self,
        collection: str,
        points: List[Dict[str, Any]],
    ) -> None:
        """
        Upsert multiple vectors.

        Args:
            collection: Collection name
            points: List of dicts with 'id', 'vector', 'payload'
        """
        client = self._get_client()
        collection_name = COLLECTION_NAMES.get(collection, collection)

        qdrant_points = [
            models.PointStruct(
                id=p["id"],
                vector=p["vector"],
                payload=p["payload"],
            )
            for p in points
        ]

        # Batch in chunks of 100
        batch_size = 100
        for i in range(0, len(qdrant_points), batch_size):
            batch = qdrant_points[i : i + batch_size]
            client.upsert(
                collection_name=collection_name,
                points=batch,
            )

        logger.debug(f"Upserted {len(points)} points to {collection_name}")

    def search(
        self,
        collection: str,
        query_vector: List[float],
        limit: int = 10,
        filter_conditions: Optional[Dict[str, Any]] = None,
        with_payload: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Search for similar vectors.

        Args:
            collection: Collection name
            query_vector: Query embedding
            limit: Maximum results
            filter_conditions: Optional filter conditions
            with_payload: Include payload in results

        Returns:
            List of search results
        """
        client = self._get_client()
        collection_name = COLLECTION_NAMES.get(collection, collection)

        # Build filter
        qdrant_filter = None
        if filter_conditions:
            must_conditions = []
            for key, value in filter_conditions.items():
                if isinstance(value, bool):
                    must_conditions.append(
                        models.FieldCondition(
                            key=key,
                            match=models.MatchValue(value=value),
                        )
                    )
                elif isinstance(value, (str, int, float)):
                    must_conditions.append(
                        models.FieldCondition(
                            key=key,
                            match=models.MatchValue(value=value),
                        )
                    )
                elif isinstance(value, list):
                    must_conditions.append(
                        models.FieldCondition(
                            key=key,
                            match=models.MatchAny(any=value),
                        )
                    )

            if must_conditions:
                qdrant_filter = models.Filter(must=must_conditions)

        results = client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=limit,
            query_filter=qdrant_filter,
            with_payload=with_payload,
        )

        return [
            {
                "id": str(r.id),
                "score": r.score,
                "payload": r.payload,
            }
            for r in results
        ]

    def search_text(
        self,
        collection: str,
        query: str,
        limit: int = 10,
        filter_conditions: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search using text query (generates embedding automatically).

        Args:
            collection: Collection name
            query: Text query
            limit: Maximum results
            filter_conditions: Optional filter conditions

        Returns:
            List of search results
        """
        query_vector = embedding_service.embed(query)[0].tolist()
        return self.search(
            collection=collection,
            query_vector=query_vector,
            limit=limit,
            filter_conditions=filter_conditions,
        )

    def delete(
        self,
        collection: str,
        ids: List[str],
    ) -> None:
        """
        Delete vectors by IDs.

        Args:
            collection: Collection name
            ids: List of point IDs to delete
        """
        client = self._get_client()
        collection_name = COLLECTION_NAMES.get(collection, collection)

        client.delete(
            collection_name=collection_name,
            points_selector=models.PointIdsList(points=ids),
        )

        logger.debug(f"Deleted {len(ids)} points from {collection_name}")

    def delete_by_filter(
        self,
        collection: str,
        filter_conditions: Dict[str, Any],
    ) -> None:
        """
        Delete vectors matching filter conditions.

        Args:
            collection: Collection name
            filter_conditions: Filter conditions
        """
        client = self._get_client()
        collection_name = COLLECTION_NAMES.get(collection, collection)

        must_conditions = []
        for key, value in filter_conditions.items():
            must_conditions.append(
                models.FieldCondition(
                    key=key,
                    match=models.MatchValue(value=value),
                )
            )

        client.delete(
            collection_name=collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(must=must_conditions)
            ),
        )

        logger.debug(f"Deleted points from {collection_name} with filter: {filter_conditions}")

    def get_collection_info(self, collection: str) -> Dict[str, Any]:
        """Get collection information."""
        client = self._get_client()
        collection_name = COLLECTION_NAMES.get(collection, collection)

        info = client.get_collection(collection_name)
        return {
            "name": collection_name,
            "vectors_count": info.vectors_count,
            "points_count": info.points_count,
            "status": info.status.value,
        }


# Singleton instance
vector_store = VectorStoreService()
