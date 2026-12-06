"""VOIDWALKER RAG Vector Store Module.

Provides vector storage and retrieval using ChromaDB for semantic search.
Falls back to simple cosine similarity over hash-based embeddings if ChromaDB
is unavailable.
"""

import os
import hashlib
from typing import Any, Dict, List, Optional, Tuple

# Try to import chromaDB at module level
_HAS_CHROMADB = False
try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    _HAS_CHROMADB = True
except ImportError:
    pass


class VectorStore:
    """Vector store for semantic search and retrieval.

    Supports ChromaDB as the primary store, with a fallback to simple
    cosine similarity over hash-based embeddings.

    The vector store persists to disk via ChromaDB's PersistentClient,
    or an in-memory dictionary fallback. Metadata filtering is supported
    through ChromaDB's `where` parameter or manual filtering in the
    fallback path.
    """

    def __init__(
        self,
        collection_name: str = "voidwalker_knowledge",
        persist_directory: str = "./chroma",
        embedding_function: Optional[Any] = None,
        model_name: str = "nomic-embed-text",
        base_url: str = "http://localhost:11434",
    ):
        self.collection_name = collection_name
        self.persist_directory = persist_directory
        self.embedding_function = embedding_function
        self.model_name = model_name
        self.base_url = base_url
        self.dimension = 768

        os.makedirs(persist_directory, exist_ok=True)

        # Use the module-level _HAS_CHROMADB flag
        if _HAS_CHROMADB:
            try:
                self._client = chromadb.PersistentClient(path=persist_directory)
                self._collection = self._client.get_or_create_collection(
                    name=collection_name,
                    embedding_function=embedding_function,
                )
                self._use_chroma = True
            except Exception:
                self._use_chroma = False
        else:
            self._use_chroma = False

        if not self._use_chroma:
            self._collection = self._init_fallback_store()

    def _init_fallback_store(self):
        self._fallback_vectors: Dict[str, Dict[str, Any]] = {}
        return self._fallback_vectors

    def add_documents(
        self,
        documents: List[str],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        if ids is None:
            ids = [
                f"doc_{i}_{hashlib.sha256(d.encode()).hexdigest()[:8]}"
                for i, d in enumerate(documents)
            ]

        if metadatas is None:
            metadatas = [{} for _ in documents]

        if getattr(self, "_use_chroma", False):
            try:
                clean_metadatas = []
                for m in metadatas:
                    clean_m = {}
                    for k, v in m.items():
                        if v is not None and not isinstance(v, (dict, list)):
                            clean_m[k] = v
                        else:
                            clean_m[k] = str(v) if v is not None else None
                    clean_metadatas.append(clean_m)

                self._collection.add(
                    documents=documents,
                    metadatas=clean_metadatas,
                    ids=ids,
                )
                return ids
            except Exception:
                self._use_chroma = False

        for i, (doc, meta, doc_id) in enumerate(zip(documents, metadatas, ids)):
            self._fallback_vectors[doc_id] = {
                "document": doc,
                "metadata": meta,
                "embedding": self._get_hash_based_embedding(doc),
            }

        return ids

    def similarity_search(
        self,
        query: str,
        k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        if getattr(self, "_use_chroma", False):
            try:
                results = self._collection.query(
                    query_texts=[query],
                    n_results=k,
                    where=filter_metadata,
                )

                results_list = []
                ids = results.get("ids", [[]])[0] if results.get("ids") else []
                distances = results.get("distances", [[]])[0] if results.get("distances") else []
                documents = results.get("documents", [[]])[0] if results.get("documents") else []

                for i in range(len(ids)):
                    if ids[i] and documents[i]:
                        results_list.append(
                            {
                                "document": documents[i],
                                "metadata": {},
                                "distance": distances[i] if i < len(distances) else 1.0,
                                "id": ids[i],
                            }
                        )

                return results_list
            except Exception:
                self._use_chroma = False

        return self._fallback_search(query, k, filter_metadata)

    def _fallback_search(self, query, k, filter_metadata):
        query_embedding = self._get_hash_based_embedding(query)

        results = []
        for doc_id, stored in self._fallback_vectors.items():
            stored_emb = stored["embedding"]

            dot_product = sum(a * b for a, b in zip(query_embedding, stored_emb))
            magnitude_query = sum(a * a for a in query_embedding) ** 0.5
            magnitude_stored = sum(b * b for b in stored_emb) ** 0.5

            if magnitude_query > 0 and magnitude_stored > 0:
                cosine_sim = dot_product / (magnitude_query * magnitude_stored)
            else:
                cosine_sim = 0.0

            distance = 1.0 - cosine_sim

            if filter_metadata:
                meta = stored.get("metadata", {})
                match = all(meta.get(k) == v for k, v in filter_metadata.items())
                if not match:
                    continue

            results.append(
                {
                    "document": stored["document"],
                    "metadata": stored.get("metadata", {}),
                    "distance": distance,
                    "id": doc_id,
                }
            )

        results.sort(key=lambda x: x["distance"])
        return results[:k]

    def _get_hash_based_embedding(self, text):
        hash_obj = hashlib.sha256(text.encode("utf-8")).hexdigest()
        hash_bytes = bytes.fromhex(hash_obj)

        vector = []
        for i in range(self.dimension):
            byte_idx = i % len(hash_bytes)
            value = (hash_bytes[byte_idx] / 255.0) * 2.0 - 1.0
            vector.append(value)

        magnitude = sum(v * v for v in vector) ** 0.5
        if magnitude > 0:
            vector = [v / magnitude for v in vector]

        return vector

    def delete_document(self, doc_id):
        if getattr(self, "_use_chroma", False):
            try:
                self._collection.delete(ids=[doc_id])
                return True
            except Exception:
                self._use_chroma = False

        if doc_id in self._fallback_vectors:
            del self._fallback_vectors[doc_id]
            return True

        return False

    def get_collection_info(self):
        if getattr(self, "_use_chroma", False):
            try:
                count = self._collection.count()
                return {
                    "collection_name": self.collection_name,
                    "persist_directory": self.persist_directory,
                    "vector_count": count,
                    "embedding_function": self.model_name,
                    "storage": "chromadb",
                }
            except Exception:
                pass

        return {
            "collection_name": self.collection_name,
            "persist_directory": self.persist_directory,
            "vector_count": len(self._fallback_vectors),
            "embedding_function": self.model_name,
            "storage": "hash_based_fallback",
        }


def create_vector_store(
    collection_name: str = "voidwalker_knowledge",
    persist_directory: str = "./chroma",
    embedding_function: Optional[Any] = None,
    model_name: str = "nomic-embed-text",
    base_url: str = "http://localhost:11434",
) -> VectorStore:
    return VectorStore(
        collection_name=collection_name,
        persist_directory=persist_directory,
        embedding_function=embedding_function,
        model_name=model_name,
        base_url=base_url,
    )