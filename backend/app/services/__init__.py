"""Business logic services."""

from app.services.book_service import BookService, get_book_service
from app.services.cleanup import CleanupService, get_cleanup_service
from app.services.embedder import EmbeddingService, embedding_service
from app.services.embedding_pipeline import EmbeddingPipeline, get_embedding_pipeline
from app.services.entity_service import EntityService
from app.services.extractor import StructureExtractor
from app.services.hierarchy_service import HierarchyService, get_hierarchy_service
from app.services.pdf_processor import PDFProcessor
from app.services.rag_service import RAGService, get_rag_service
from app.services.rechunk_service import RechunkService, get_rechunk_service
from app.services.search_service import SearchService, get_search_service
from app.services.summary_service import SummaryService, get_summary_service
from app.services.vector_store import VectorStoreService, vector_store

__all__ = [
    # Book & Hierarchy
    "BookService",
    "get_book_service",
    "HierarchyService",
    "get_hierarchy_service",
    # Embedding
    "EmbeddingService",
    "embedding_service",
    "EmbeddingPipeline",
    "get_embedding_pipeline",
    # Vector Store
    "VectorStoreService",
    "vector_store",
    # PDF Processing
    "PDFProcessor",
    "StructureExtractor",
    "EntityService",
    # Search & RAG
    "SearchService",
    "get_search_service",
    "RAGService",
    "get_rag_service",
    "SummaryService",
    "get_summary_service",
    # Re-chunking
    "RechunkService",
    "get_rechunk_service",
    # Cleanup
    "CleanupService",
    "get_cleanup_service",
]
