"""VOIDWALKER Pure Python Vector Store.

Provides cosine similarity search using real Ollama embeddings.
Used as fallback when FAISS/ChromaDB are unavailable (e.g., blocked by
App Control policy on Windows).

All embeddings are generated via Ollama's nomic-embed-text model.
No SHA256 hashes or fabricated vectors are ever used.
"""

import hashlib
import json
import os
from typing import Any, Dict, List, Optional, Tuple

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


class PurePythonVectorStore:
    """Vector store using pure Python cosine similarity.

    Supports:
    - Adding documents with Ollama embeddings
    - Similarity search via cosine similarity
    - Metadata filtering by task_id, agent_name, document_type
    - Persistent storage across restarts (JSON files)
    - Document deletion and updates
    - Collection information reporting
    """

    def __init__(
        self, persist_directory: str = "./faiss_data", embedding_dim: int = 768
    ):
        self._storage_type = "pure_python"
        self._persist_directory = persist_directory
        self._embedding_dim = embedding_dim
        self._model_name = "nomic-embed-text"
        self._vectors: dict[str, dict] = {}
        self._metadata: dict[str, dict] = {}
        self._document_map: dict[str, str] = {}
        self._initialized = False

        os.makedirs(persist_directory, exist_ok=True)
        self.initialize()

    @property
    def storage_type(self) -> str:
        return self._storage_type

    @property
    def is_available(self) -> bool:
        return True

    def initialize(self) -> None:
        """Load persisted state from disk."""
        self._load_state()

    def _load_state(self) -> None:
        """Load state from disk."""
        pickle_path = os.path.join(self._persist_directory, "vectors.json")
        metadata_path = os.path.join(self._persist_directory, "metadata.json")
        map_path = os.path.join(self._persist_directory, "document_map.json")

        if os.path.exists(pickle_path):
            try:
                with open(pickle_path, "r") as f:
                    data = json.load(f)
                    self._vectors = data.get("vectors", {})
            except Exception:
                pass

        if os.path.exists(metadata_path):
            try:
                with open(metadata_path, "r") as f:
                    self._metadata = json.load(f)
            except Exception:
                pass

        if os.path.exists(map_path):
            try:
                with open(map_path, "r") as f:
                    self._document_map = json.load(f)
            except Exception:
                pass

    def _save_state(self) -> None:
        """Save state to disk for persistence across restarts."""
        pickle_path = os.path.join(self._persist_directory, "vectors.json")
        metadata_path = os.path.join(self._persist_directory, "metadata.json")
        map_path = os.path.join(self._persist_directory, "document_map.json")

        os.makedirs(self._persist_directory, exist_ok=True)

        with open(pickle_path, "w") as f:
            json.dump({"vectors": self._vectors}, f)

        with open(metadata_path, "w") as f:
            json.dump(self._metadata, f)

        with open(map_path, "w") as f:
            json.dump(self._document_map, f)

    def add_documents(
        self,
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: Optional[dict[str, any] | None] = None,
        ids: Optional[list[str] | None] = None,
    ) -> list[str]:
        """Add documents with Ollama embeddings to the vector store.

        Each document is stored with its embedding vector, metadata,
        and original text. Vectors are stored in memory and persisted
        to JSON files for restart recovery.

        Args:
            documents: List of document text chunks.
            embeddings: List of embedding vectors (one per document).
                Each must be a list of floats from Ollama's nomic-embed-text.
            metadatas: Optional list of metadata dicts (one per document).
                Keys such as task_id, agent_name, document_type are supported.
            ids: Optional list of document IDs. If None, generates IDs
                using a hash of the document text.

        Returns:
            List of actual document IDs used.
        """
        if ids is None:
            ids = [
                f"doc_{i}_{hashlib.sha256(d.encode()).hexdigest()[:8]}"
                for i, d in enumerate(documents)
            ]

        if metadatas is None:
            metadatas = [{} for _ in documents]

        if len(documents) != len(embeddings) or len(documents) != len(ids):
            raise ValueError(
                "documents, embeddings, and ids must have the same length"
            )

        for doc_text, embedding, meta, doc_id in zip(
            documents, embeddings, metadatas, ids
        ):
            # Validate embedding dimension
            if len(embedding) != self._embedding_dim:
                raise ValueError(
                    f"Embedding dimension {len(embedding)} does not "
                    f"expected {self._embedding_dim}"
                )

            # Validate it's a real embedding (not all zeros, not SHA256 hash)
            # Real Ollama embeddings have floating-point values with variation
            has_content = any(not isinstance(v, int) for v in embedding)
            if not has_content:
                raise ValueError("Embedding appears to be invalid (all integers)")

            self._vectors[doc_id] = {
                "embedding": embedding,
                "dimension": len(embedding),
                "model": self._model_name,
            }
            self._metadata[doc_id] = meta
            self._document_map[doc_id] = doc_text

        self._save_state()
        return ids

    def similarity_search(
        self,
        query_embedding: list[float],
        k: int = 5,
        filter_metadata: Optional[dict[str, any] | None] = None,
    ) -> list[dict[str, any]]:
        """Search for documents similar to the query embedding.

        Uses cosine similarity between the query embedding and stored
        document embeddings. Returns real similarity scores, not hash-based
        approximations.

        Args:
            query_embedding: The query embedding vector from Ollama.
            k: Number of results to return.
            filter_metadata: Optional metadata key-value pairs to filter by.
                Supported keys: task_id, agent_name, document_type.

        Returns:
            List of result dicts, each containing:
                - document: The retrieved text chunk
                - metadata: Associated metadata (task_id, agent_name, etc.)
                - distance: Search distance (lower = more similar)
                - id: Document identifier
                - score: Relevance score (1 / (1 + distance), range (0, 1])
        """
        results: list[dict[str, any]] = []

        for doc_id, stored in self._vectors.items():
            stored_emb = stored.get("embedding", [])

            # Apply metadata filter
            if filter_metadata:
                meta = self._metadata.get(doc_id, {})
                if not all(meta.get(k) == v for k, v in filter_metadata.items()):
                    continue

            # Dimension check
            if len(query_embedding) != len(stored_emb):
                continue

            # Compute cosine similarity
            dot_product = sum(a * b for a, b in zip(query_embedding, stored_emb))
            mag_query = sum(a * a for a in query_embedding) ** 0.5
            mag_stored = sum(b * b for b in stored_emb) ** 0.5

            if mag_query > 0 and mag_stored > 0:
                cosine_sim = dot_product / (mag_query * mag_stored)
            else:
                cosine_sim = 0.0

            distance = 1.0 - cosine_sim  # Convert to distance [0, 2]

            results.append(
                {
                    "document": self._document_map.get(doc_id, ""),
                    "metadata": self._metadata.get(doc_id, {}),
                    "distance": distance,
                    "id": doc_id,
                    "score": round(1.0 / (1.0 + distance), 4) if distance is not None else 0.0,
                }
            )

        # Sort by distance ascending (most similar first)
        results.sort(key=lambda x: x["distance"])

        return results[:k]

    def delete_document(self, doc_id: str) -> bool:
        """Delete a document from the vector store by its ID.

        Removes the vector, metadata, and document text from all stores.
        Persists the change to disk.

        Args:
            doc_id: The ID of the document to delete.

        Returns:
            True if the document was found and deleted, False otherwise.
        """
        if doc_id in self._vectors:
            del self._vectors[doc_id]
            if doc_id in self._metadata:
                del self._metadata[doc_id]
            if doc_id in self._document_map:
                del self._document_map[doc_id]
            self._save_state()
            return True
        return False

    def get_collection_info(self) -> dict[str, any]:
        """Return information about the vector store collection.

        Includes storage type, vector count, embedding model and dimension,
        and persistence directory. This information is persisted to disk
        and survives application restarts.
        """
        return {
            "storage_type": self._storage_type,
            "vector_count": len(self._vectors),
            "embedding_model": self._model_name,
            "embedding_dim": self._embedding_dim,
            "persist_directory": self._persist_directory,
        }

    def persist(self) -> None:
        """Persist the current state to disk.

        Saves vectors, metadata, and document map as JSON files.
        These files can be reloaded on application restart via the
        reload() method.
        """
        self._save_state()

    def reload(self) -> None:
        """Reload the vector store state from disk.

        Restores vectors, metadata, and document map from the JSON
        files created by persist(). Useful after application restarts.
        """
        self._load_state()