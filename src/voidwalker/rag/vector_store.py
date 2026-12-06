"""VOIDWALKER Vector Store Module.

Provides vector storage and retrieval using multiple backends:
- Faiss (when available)
- ChromaDB (when available)
- Pure Python cosine similarity (always available fallback)

The module uses real Ollama embeddings (nomic-embed-text, 768-dim)
and never substitutes SHA256 hashes or fabricated vectors.

The VectorStore class is a factory/wrapper that selects the best
available backend. The interface is consistent across all backends,
so the agent and retrieval layer don't need to change when the
backend changes.

All embeddings use Ollama's nomic-embed-text model. No SHA256
hashes or fabricated vectors are ever used.
"""

import os
from typing import Any, Dict, List, Optional, Tuple

# Try to import faiss
_HAS_FAISS = False
try:
    import faiss
    _HAS_FAISS = True
except Exception:
    pass

# Try to import chromaDB
_HAS_CHROMADB = False
try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    _HAS_CHROMADB = True
except Exception:
    pass

from voidwalker.rag.embeddings import SimpleEmbedding
from voidwalker.rag.pure_python_store import PurePythonVectorStore


class VectorStore:
    """Vector store for semantic search and retrieval.

    Supports multiple backends:
    - Faiss: Fast similarity search via FAISS library
    - ChromaDB: Persistent vector database
    - PurePython: Cosine similarity fallback (always available)

    The VectorStore class is a factory/wrapper that selects the best
    available backend. The interface is consistent across all backends,
    so the agent and retrieval layer don't need to change when the
    backend changes.

    All embeddings use Ollama's nomic-embed-text model. No SHA256
    hashes or fabricated vectors are ever used.
    """

    def __init__(
        self,
        backend: str = "auto",
        persist_directory: str = "./chroma",
        embedding_model: str = "nomic-embed-text",
        embedding_dim: int = 768,
        base_url: str = "http://localhost:11434",
    ):
        self._persist_directory = persist_directory
        self._embedding_model = embedding_model
        self._embedding_dim = embedding_dim
        self._base_url = base_url
        self._backend = None
        self._implementation = None

        # Determine the best available backend
        if backend == "auto":
            if _HAS_FAISS:
                from voidwalker.rag.faiss_store import FaissVectorStore
                self._implementation = FaissVectorStore(
                    persist_directory, embedding_model, embedding_dim, base_url
                )
                self._backend = "faiss"
            elif _HAS_CHROMADB:
                from voidwalker.rag.chroma_store import ChromaVectorStore
                self._implementation = ChromaVectorStore(
                    persist_directory, embedding_model, embedding_dim, base_url
                )
                self._backend = "chroma"
            else:
                from voidwalker.rag.pure_python_store import PurePythonVectorStore
                self._implementation = PurePythonVectorStore(
                    persist_directory, embedding_dim
                )
                self._backend = "pure_python"
        elif backend == "faiss":
            if _HAS_FAISS:
                from voidwalker.rag.faiss_store import FaissVectorStore
                self._implementation = FaissVectorStore(
                    persist_directory, embedding_model, embedding_dim, base_url
                )
                self._backend = "faiss"
            else:
                from voidwalker.rag.pure_python_store import PurePythonVectorStore
                self._implementation = PurePythonVectorStore(
                    persist_directory, embedding_dim
                )
                self._backend = "pure_python_fallback"
        elif backend == "chroma":
            if _HAS_CHROMADB:
                from voidwalker.rag.chroma_store import ChromaVectorStore
                self._implementation = ChromaVectorStore(
                    persist_directory, embedding_model, embedding_dim, base_url
                )
                self._backend = "chroma"
            else:
                from voidwalker.rag.pure_python_store import PurePythonVectorStore
                self._implementation = PurePythonVectorStore(
                    persist_directory, embedding_dim
                )
                self._backend = "chroma_fallback"
        elif backend == "pure_python":
            from voidwalker.rag.pure_python_store import PurePythonVectorStore
            self._implementation = PurePythonVectorStore(
                persist_directory, embedding_dim
            )
            self._backend = "pure_python"

        if self._implementation:
            self._implementation.initialize()

    @property
    def backend(self) -> str:
        """Return the name of the active backend."""
        return self._backend

    @property
    def is_available(self) -> bool:
        """Return True if the vector store is available and initialized."""
        return self._implementation is not None and self._implementation.is_available

    def add_documents(
        self,
        documents: List[str],
        embeddings: Optional[List[List[float]]] = None,
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        """Add documents with embeddings to the vector store.

        Note: Embeddings are required for PurePython backend.
        If not provided and the backend is PurePython, they will be
        generated using the nomic-embed-text model.

        Args:
            documents: List of document text chunks.
            embeddings: Optional list of embedding vectors (one per document).
                Required for PurePython backend, optional for others.
            metadatas: Optional list of metadata dicts (one per document).
            ids: Optional list of document IDs. If None, generates IDs.

        Returns:
            List of actual document IDs used.
        """
        # Generate embeddings if not provided and needed
        if embeddings is None:
            # Check if the implementation is PurePython and generate embeddings
            if self._implementation is not None and hasattr(
                self._implementation, "_storage_type"
            ) and self._implementation._storage_type == "pure_python":
                # Generate embeddings using nomic-embed-text
                from voidwalker.rag.embeddings import SimpleEmbedding
                embedder = SimpleEmbedding(
                    model_name="nomic-embed-text", base_url="http://localhost:11434"
                )
                embeddings = [embedder.embed(doc) for doc in documents]

        if self._implementation:
            return self._implementation.add_documents(
                documents, embeddings, metadatas, ids
            )
        return ids or []

    def similarity_search(
        self,
        query_embedding: List[float],
        k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Search for similar documents to the query embedding.

        Args:
            query_embedding: The query embedding vector from Ollama.
            k: Number of results to return.
            filter_metadata: Optional metadata key-value pairs to filter by.

        Returns:
            List of result dicts with 'document', 'metadata', 'distance',
            'id', and 'score' keys.
        """
        if self._implementation:
            return self._implementation.similarity_search(
                query_embedding, k, filter_metadata
            )
        return []

    def delete_document(self, doc_id: str) -> bool:
        """Delete a document from the vector store.

        Args:
            doc_id: The ID of the document to delete.

        Returns:
            True if the document was successfully deleted.
        """
        if self._implementation:
            return self._implementation.delete_document(doc_id)
        return False

    def get_collection_info(self) -> Dict[str, Any]:
        """Get information about the vector store collection.

        Returns:
            Dict with collection metadata including vector count, storage
            type, embedding model, and persistence directory.
        """
        if self._implementation:
            return self._implementation.get_collection_info()
        return {
            "storage_type": self._backend,
            "vector_count": 0,
            "embedding_model": self._embedding_model,
            "embedding_dim": self._embedding_dim,
        }

    def persist(self) -> None:
        """Persist the index and metadata to disk."""
        if self._implementation:
            self._implementation.persist()

    def reload(self) -> None:
        """Reload the index from disk after restart."""
        if self._implementation:
            self._implementation.reload()


def create_vector_store(
    collection_name: str = "voidwalker_knowledge",
    persist_directory: str = "./chroma",
    embedding_function: Optional[Any] = None,
    model_name: str = "nomic-embed-text",
    base_url: str = "http://localhost:11434",
) -> VectorStore:
    """Factory function to create a VectorStore instance.

    Args:
        collection_name: Name of the collection.
        persist_directory: Directory for persistence (default: ./chroma).
        embedding_function: Optional ChromaDB embedding function.
        model_name: Name of the Ollama embedding model (default: nomic-embed-text).
        base_url: Ollama base URL (default: http://localhost:11434).

    Returns:
        A VectorStore instance configured for the given parameters.
    """
    backend = "auto"
    # Check for FAISS first, then ChromaDB, then fall back to pure Python
    return VectorStore(
        backend=backend,
        persist_directory=persist_directory,
        embedding_model=model_name,
        embedding_dim=768,
        base_url=base_url,
    )