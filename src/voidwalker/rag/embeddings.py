"""VOIDWALKER RAG Embedding Module.

Provides text embedding generation using Ollama local models.
Falls back to a simple hash-based embedding if Ollama is unavailable.
"""

import json
import hashlib
from typing import Any, Dict, List, Optional

import numpy as np

# Try to import ollama embeddings, fall back to local implementation
try:
    from chromadb import EmbeddingFunction
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False


class SimpleEmbedding:
    """Simple embedding class that generates embeddings using Ollama or falls back to hashing."""
    
    def __init__(self, model_name: str = "nomic-embed-text", base_url: str = "http://localhost:11434"):
        self.model_name = model_name
        self.base_url = base_url
        self.dimension = 768  # nomic-embed-text dimension
        self._client = None
    
    def _get_client(self):
        """Lazy initialization of Ollama client."""
        if self._client is None:
            try:
                import ollama
                self._client = ollama
            except ImportError:
                self._client = None
        return self._client
    
    def embed(self, text: str) -> List[float]:
        """Generate an embedding vector for the given text.
        
        Args:
            text: The text to embed.
        
        Returns:
            List of floats representing the embedding vector.
        """
        client = self._get_client()
        
        if client and hasattr(client, 'embeddings'):
            try:
                response = client.embeddings(model=self.model_name, prompt=text)
                if response and response.get('embedding'):
                    return response['embedding']
            except Exception:
                pass
        
        # Fall back to hash-based embedding
        return _hash_based_embedding(text)
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for a batch of texts."""
        return [self.embed(text) for text in texts]


def _hash_based_embedding(text: str, dimension: int = 768) -> List[float]:
    """Generate a deterministic embedding vector from text using SHA256 hashing.
    
    This provides consistent embeddings without requiring an external model.
    The vector is normalized to unit length.
    """
    # Create hash from text
    hash_obj = hashlib.sha256(text.encode('utf-8')).hexdigest()
    hash_bytes = bytes.fromhex(hash_obj)
    
    # Convert to float vector in range [-1, 1]
    vector = []
    for i in range(dimension):
        # Use different bytes from the hash for each dimension
        byte_idx = i % len(hash_bytes)
        # Map byte (0-255) to range approximately [-1, 1]
        value = (hash_bytes[byte_idx] / 255.0) * 2.0 - 1.0
        vector.append(value)
    
    # Normalize to unit length
    magnitude = sum(v * v for v in vector) ** 0.5
    if magnitude > 0:
        vector = [v / magnitude for v in vector]
    
    return vector


def create_embedding_function(model_name: str = "nomic-embed-text", 
                               base_url: str = "http://localhost:11434") -> Any:
    """Create an embedding function compatible with ChromaDB.
    
    Args:
        model_name: Name of the Ollama embedding model.
        base_url: Ollama base URL.
    
    Returns:
        A ChromaDB-compatible embedding function, or a SimpleEmbedding instance.
    """
    if CHROMADB_AVAILABLE:
        try:
            return EmbeddingFunction(
                name="voidwalker-rag",
                return_dimension=768,
            )
        except Exception:
            pass
    
    return SimpleEmbedding(model_name=model_name, base_url=base_url)


# Compatibility alias
EmbeddingFunction = SimpleEmbedding
