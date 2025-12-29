"""Factory for creating chunking strategies."""

from typing import Any, Dict, Type

from app.services.chunker.strategies.agentic import AgenticChunkingStrategy
from app.services.chunker.strategies.base import ChunkingStrategy
from app.services.chunker.strategies.hybrid import HybridChunkingStrategy
from app.services.chunker.strategies.recursive import RecursiveChunkingStrategy
from app.services.chunker.strategies.semantic import SemanticChunkingStrategy


class StrategyFactory:
    """Factory for creating chunking strategies."""

    _strategies: Dict[str, Type[ChunkingStrategy]] = {
        "hybrid": HybridChunkingStrategy,
        "semantic": SemanticChunkingStrategy,
        "agentic": AgenticChunkingStrategy,
        "recursive": RecursiveChunkingStrategy,
    }

    @classmethod
    def create(cls, strategy_name: str, **kwargs: Any) -> ChunkingStrategy:
        """
        Create a chunking strategy by name.

        Args:
            strategy_name: Name of the strategy (hybrid, semantic, agentic, recursive)
            **kwargs: Strategy-specific configuration

        Returns:
            Configured ChunkingStrategy instance

        Raises:
            ValueError: If strategy name is unknown
        """
        strategy_name = strategy_name.lower()

        if strategy_name not in cls._strategies:
            raise ValueError(
                f"Unknown strategy: {strategy_name}. "
                f"Available: {list(cls._strategies.keys())}"
            )

        strategy_class = cls._strategies[strategy_name]
        return strategy_class(**kwargs)

    @classmethod
    def get_available_strategies(cls) -> Dict[str, Dict[str, Any]]:
        """
        Get information about available strategies.

        Returns:
            Dictionary with strategy info
        """
        return {
            "hybrid": {
                "name": "Hybrid",
                "description": "Structure-based + Semantic (recommended for textbooks)",
                "default_config": {
                    "min_tokens": 300,
                    "max_tokens": 800,
                    "overlap_tokens": 100,
                },
                "requires_llm": False,
                "speed": "medium",
                "quality": "high",
            },
            "semantic": {
                "name": "Semantic",
                "description": "Embedding-based topic boundary detection",
                "default_config": {
                    "min_tokens": 400,
                    "max_tokens": 600,
                    "overlap_tokens": 50,
                    "similarity_threshold": 0.7,
                },
                "requires_llm": False,
                "speed": "slow",
                "quality": "high",
            },
            "agentic": {
                "name": "Agentic",
                "description": "LLM-powered intelligent chunking",
                "default_config": {
                    "min_tokens": 500,
                    "max_tokens": 1000,
                    "overlap_tokens": 100,
                    "llm_provider": "openai",
                },
                "requires_llm": True,
                "speed": "very_slow",
                "quality": "highest",
            },
            "recursive": {
                "name": "Recursive",
                "description": "Fast hierarchical text splitting",
                "default_config": {
                    "chunk_size": 800,
                    "overlap": 100,
                },
                "requires_llm": False,
                "speed": "fast",
                "quality": "medium",
            },
        }

    @classmethod
    def register_strategy(
        cls,
        name: str,
        strategy_class: Type[ChunkingStrategy],
    ) -> None:
        """
        Register a custom strategy.

        Args:
            name: Strategy name
            strategy_class: Strategy class
        """
        cls._strategies[name.lower()] = strategy_class
