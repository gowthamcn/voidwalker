"""VOIDWALKER KnowledgeService.

Centralized service for semantic retrieval across all agents.

Responsibilities:
- Query semantic memory via the vector store.
- Retrieve relevant documents.
- Retrieve previous task context.
- Retrieve previous agent execution knowledge.
- Apply metadata filters.
- Rank and limit results.
- Preserve document and source identifiers.
- Provide structured retrieval results.
- Handle unavailable embedding or vector-store services gracefully.

All retrieval uses real Ollama embeddings (nomic-embed-text).
Never substitutes SHA256 hashes or fabricated vectors.

The KnowledgeService is a singleton-like service shared by all agents,
ensuring consistent retrieval behavior and no duplicate initialization.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional, Tuple

from voidwalker.memory import MemoryDB
from voidwalker.rag import vector_store

logger = logging.getLogger(__name__)

# Module-level instances (singleton pattern)
_vs: vector_store.VectorStore | None = None  # VectorStore instance
_embedder: Any = None  # SimpleEmbedding instance
_memory_db: MemoryDB | None = None  # MemoryDB instance


def get_vector_store() -> vector_store.VectorStore:
    """Get the global VectorStore instance, initializing it if needed."""
    global _vs
    if _vs is None:
        _vs = vector_store.create_vector_store()
    return _vs


def get_embedding_model():
    """Get the global embedding model instance, initializing it if needed."""
    global _embedder
    if _embedder is None:
        from voidwalker.rag.embeddings import SimpleEmbedding

        _embedder = SimpleEmbedding(
            model_name="nomic-embed-text", base_url="http://localhost:11434"
        )
    return _embedder


def get_memory_db() -> MemoryDB:
    """Get the global MemoryDB instance, initializing it if needed."""
    global _memory_db
    if _memory_db is None:
        _memory_db = MemoryDB()
    return _memory_db


class RetrievalResult:
    """Structured result from a knowledge retrieval operation."""

    def __init__(
        self,
        document: str,
        metadata: dict[str, Any],
        distance: float,
        doc_id: str,
        score: float,
        source_attribution: str,
    ):
        self.document = document
        self.metadata = metadata
        self.distance = distance
        self.doc_id = doc_id
        self.score = score
        self.source_attribution = source_attribution

    def __repr__(self) -> str:
        return f"RetrievalResult(id={self.doc_id[:8]}..., score={self.score:.3f})"


class KnowledgeSearchFilter:
    """Filter criteria for knowledge retrieval."""

    def __init__(
        self,
        task_id: str | None = None,
        agent_name: str | None = None,
        document_type: str | None = None,
        min_score: float = 0.0,
    ):
        self.task_id = task_id
        self.agent_name = agent_name
        self.document_type = document_type
        self.min_score = min_score


class KnowledgeService:
    """Centralized service for semantic retrieval across all VOIDWALKER agents.

    Provides consistent retrieval behavior across all agents, using
    real Ollama embeddings and the vector store backend.

    The service manages:
    - VectorStore initialization and persistence
    - Ollama embedding generation
    - SQLite MemoryDB for operational history
    - Metadata filtering and result ranking
    - Result metadata preservation

    Example:
        >>> ks = KnowledgeService()
        >>> results = ks.search(
        ...     "agent planning", filter=KnowledgeSearchFilter(
        ...         task_id="task_001", agent_name="planner"))
        >>> for r in results:
        ...     print(f"{r.document[:60]}... (score: {r.score:.3f})")
    """

    def __init__(self):
        self._vs = get_vector_store()
        self._embedder = get_embedding_model()
        self._memory_db = get_memory_db()
        self._initialized = False
        self._initialize()

    def _initialize(self) -> None:
        """Initialize the KnowledgeService components."""
        try:
            # Vector store is already initialized by create_vector_store()
            # MemoryDB is already initialized
            # Test that embeddings work
            test_emb = self._embedder.embed("test")
            if len(test_emb) != 768:
                raise ValueError(
                    f"Expected 768-dim embedding, got {len(test_emb)}"
                )
            self._initialized = True
            logger.info("KnowledgeService initialized successfully")
        except Exception as e:
            logger.exception(f"KnowledgeService initialization failed: {e}")
            self._initialized = False

    def is_available(self) -> bool:
        """Return True if the KnowledgeService is available."""
        return self._initialized

    def search(
        self,
        query: str,
        filter: KnowledgeSearchFilter = KnowledgeSearchFilter(),
        k: int = 5,
    ) -> list[RetrievalResult]:
        """Search for knowledge relevant to the query.

        Performs semantic search using Ollama embeddings and the
        vector store, with optional metadata filtering.

        Args:
            query: The search query text.
            filter: Optional KnowledgeSearchFilter with criteria.
            k: Maximum number of results to return.

        Returns:
            List of RetrievalResult objects, sorted by relevance.
            Empty list if no results or service unavailable.
        """
        if not self._initialized:
            logger.warning("KnowledgeService not initialized, returning empty results")
            return []

        try:
            # Generate query embedding using Ollama
            query_embedding = self._embedder.embed(query)

            # Search the vector store
            vs = get_vector_store()
            # Build filter metadata, excluding None values
            filter_keys: dict[str, Any] = {}
            if filter.task_id is not None:
                filter_keys["task_id"] = filter.task_id
            if filter.agent_name is not None:
                filter_keys["agent_name"] = filter.agent_name
            if filter.document_type is not None:
                filter_keys["document_type"] = filter.document_type
            filter_meta = filter_keys if filter_keys else None
            vector_results = vs.similarity_search(
                query_embedding=query_embedding,
                k=k,
                filter_metadata=filter_meta,
            )

            # Convert to RetrievalResult objects
            results: list[RetrievalResult] = []
            for r in vector_results:
                # Compute relevance score from distance
                score = (
                    1.0 / (1.0 + r["distance"]) if r["distance"] is not None else 0.0
                )

                # Format source attribution
                source_attribution = self._format_source_attribution(
                    r["metadata"]
                )

                result = RetrievalResult(
                    document=r["document"],
                    metadata=r["metadata"],
                    distance=r["distance"],
                    doc_id=r["id"],
                    score=round(score, 4),
                    source_attribution=source_attribution,
                )
                # Only include results above minimum score threshold
                if result.score >= filter.min_score:
                    results.append(result)

            # Sort by score (descending = most relevant first)
            results.sort(key=lambda r: r.score, reverse=True)

            return results

        except Exception as e:
            logger.exception(f"Knowledge search failed: {e}")
            return []

    def _format_source_attribution(self, metadata: dict[str, Any]) -> str:
        """Format metadata into a human-readable source attribution string."""
        parts: list[str] = []
        if "task_id" in metadata:
            parts.append(f"Task: {metadata['task_id']}")
        if "agent_name" in metadata:
            parts.append(f"Agent: {metadata['agent_name']}")
        if "document_type" in metadata:
            parts.append(f"Type: {metadata['document_type']}")
        if "source" in metadata:
            parts.append(f"Source: {metadata['source']}")

        if not parts:
            return "Unknown source"

        return " | ".join(parts)

    def get_task_context(self, task_id: str) -> dict[str, Any] | None:
        """Retrieve previous task context from SQLite MemoryDB.

        Args:
            task_id: The task ID to look up.

        Returns:
            Dict with task context (status, result, output, error, etc.),
            or None if no task found.
        """
        try:
            db = get_memory_db()
            task = db.get_task(task_id)
            if task is not None:
                return {
                    "task_id": task.get("task_id"),
                    "status": task.get("status"),
                    "result": task.get("result"),
                    "error": task.get("error"),
                    "output": task.get("output"),
                    "created_at": task.get("created_at"),
                    "updated_at": task.get("updated_at"),
                }
            return None
        except Exception as e:
            logger.exception(f"Failed to retrieve task context for {task_id}: {e}")
            return None

    def get_recent_tasks(self, limit: int = 10) -> list[dict[str, Any]]:
        """Retrieve recent tasks from MemoryDB.

        Args:
            limit: Maximum number of tasks to return.

        Returns:
            List of task dicts, most recent first.
        """
        try:
            db = get_memory_db()
            tasks = db.get_recent_tasks(limit=limit)
            return [
                {
                    "task_id": t.get("task_id"),
                    "status": t.get("status"),
                    "result": t.get("result"),
                    "created_at": t.get("created_at"),
                }
                for t in tasks
            ]
        except Exception as e:
            logger.exception(f"Failed to retrieve recent tasks: {e}")
            return []

    def index_knowledge(
        self,
        documents: list[str],
        metadatas: dict[str, any] | None = None,
    ) -> list[str]:
        """Index documents into the vector store for future retrieval.

        Args:
            documents: List of document text chunks or full texts.
            metadatas: Optional list of metadata dicts (one per document).
                Supported keys: task_id, agent_name, document_type.

        Returns:
            List of document IDs used for the indexed documents.
        """
        vs = get_vector_store()
        embedder = get_embedding_model()

        # Generate embeddings for all documents
        [embedder.embed(doc) for doc in documents]

        # Add to vector store - VectorStore.add_documents handles metadatas
        ids = vs.add_documents(documents, metadatas=metadatas)

        logger.info(
            f"Indexed {len(documents)} documents into vector store "
            f"({len(ids)} IDs generated)"
        )

        return ids