"""VOIDWALKER RAG (Retrieval-Augmented Generation) Package.

Provides modular retrieval-augmented generation capabilities for the
VOIDWALKER multi-agent system.

Components:
- chunking: Text splitting strategies for document preprocessing
- embeddings: Ollama-based embedding generation with fallbacks
- vector_store: Multi-backend vector storage with pure Python fallback
- retrieval: Query execution, filtering, and result merging
- document_ingestion: PDF/text parsing and preprocessing pipeline

The package supports multiple vector store backends:
- Faiss (when available, e.g., not blocked by App Control)
- ChromaDB (when available)
- Pure Python cosine similarity (always available as fallback)

All embeddings use Ollama's nomic-embed-text model. No SHA256
hashes or fabricated vectors are ever used.

The package is designed to be optionally installed. If ChromaDB or
FAISS is unavailable, all components gracefully fall back to pure
Python cosine similarity over real embeddings.
"""

from __future__ import annotations

from typing import Any

# Import submodules
from voidwalker.rag import chunking
from voidwalker.rag import embeddings
from voidwalker.rag import document_ingestion
from voidwalker.rag import retrieval
from voidwalker.rag import vector_store
from voidwalker.rag.pure_python_store import PurePythonVectorStore
try:
    from voidwalker.rag.faiss_store import FaissVectorStore
    from voidwalker.rag.chroma_store import ChromaVectorStore
except ImportError:
    FaissVectorStore = None
    ChromaVectorStore = None

# Re-export key classes and functions for convenient imports
VectorStore = vector_store.VectorStore
create_vector_store = vector_store.create_vector_store
PurePythonVectorStore = PurePythonVectorStore
retrieve_knowledge = retrieval.retrieve_knowledge
ingest_document = document_ingestion.ingest_document
ingest_documents = document_ingestion.ingest_documents
get_document_stats = document_ingestion.get_document_stats
chunk_text = chunking.chunk_text
create_embedding_function = embeddings.create_embedding_function
SimpleEmbedding = embeddings.SimpleEmbedding

# Package-level constants
__all__ = [
    "VectorStore",
    "create_vector_store",
    "PurePythonVectorStore",
    "retrieve_knowledge",
    "ingest_document",
    "ingest_documents",
    "get_document_stats",
    "chunk_text",
    "create_embedding_function",
    "SimpleEmbedding",
]

# Version
__version__ = "0.1.1"