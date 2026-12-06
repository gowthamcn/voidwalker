"""VOIDWALKER RAG Retrieval Module.

Provides semantic search and filtering over the vector store,
with integration points for agent knowledge retrieval.

Supports:
- Similarity search with configurable k-NN
- Metadata filtering (task_id, agent_name, document_type, etc.)
- Source attribution and relevance scoring
- Hybrid retrieval (vector + keyword) if needed
"""

from typing import Any, Dict, List, Optional, Tuple


def retrieve_knowledge(
    vector_store: Any,
    query: str,
    k: int = 5,
    filter_metadata: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Perform semantic retrieval from the vector store.

    Args:
        vector_store: An initialized VectorStore instance.
        query: The search query text.
        k: Number of results to return (default 5).
        filter_metadata: Optional dict of key-value metadata filters.

    Returns:
        List of result dicts, each containing:
            - document: The retrieved text chunk
            - metadata: Associated metadata (task_id, agent_name, etc.)
            - distance: Search distance (lower = more similar)
            - id: Document identifier
            - score: Relevance score (1 / (1 + distance), range (0, 1])
    """
    if vector_store is None:
        return []

    # Generate query embedding using Ollama
    from voidwalker.rag.embeddings import SimpleEmbedding
    embedder = SimpleEmbedding(model_name=vector_store._embedding_model, base_url=vector_store._base_url)
    query_embedding = embedder.embed(query)

    results = vector_store.similarity_search(
        query_embedding=query_embedding,
        k=k,
        filter_metadata=filter_metadata,
    )

    # Enrich results with computed scores
    enriched = []
    for result in results:
        distance = result.get("distance", 1.0)
        # Convert distance to relevance score: 1.0 = identical, 0.0 = unrelated
        score = 1.0 / (1.0 + distance) if distance is not None else 0.0

        enriched.append(
            {
                "document": result.get("document", ""),
                "metadata": result.get("metadata", {}),
                "distance": distance,
                "id": result.get("id", ""),
                "score": round(score, 4),
                "source_attribution": _format_source_attribution(result.get("metadata", {})),
            }
        )

    return enriched


def _format_source_attribution(metadata: Dict[str, Any]) -> str:
    """Format metadata into a human-readable source attribution string.

    Args:
        metadata: The metadata dict from a retrieval result.

    Returns:
        A string like "Task: research_001 | Agent: planner | Type: pdf_extract"
        or just the available fields if some are missing.
    """
    parts = []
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


def filter_by_task(
    results: List[Dict[str, Any]],
    task_id: str,
) -> List[Dict[str, Any]]:
    """Filter retrieval results by task_id metadata.

    Args:
        results: List of retrieval results (as returned by retrieve_knowledge).
        task_id: The task ID to filter by.

    Returns:
        Filtered list containing only results with matching task_id.
    """
    return [r for r in results if r.get("metadata", {}).get("task_id") == task_id]


def filter_by_agent(
    results: List[Dict[str, Any]],
    agent_name: str,
) -> List[Dict[str, Any]]:
    """Filter retrieval results by agent_name metadata.

    Args:
        results: List of retrieval results.
        agent_name: The agent name to filter by.

    Returns:
        Filtered list containing only results with matching agent_name.
    """
    return [r for r in results if r.get("metadata", {}).get("agent_name") == agent_name]


def merge_results(
    results_a: List[Dict[str, Any]],
    results_b: List[Dict[str, Any]],
    weights: Tuple[float, float] = (0.5, 0.5),
) -> List[Dict[str, Any]]:
    """Merge two result sets with weighted scoring.

    Useful for combining vector similarity results with keyword-based
    results, or combining results from different vector stores.

    Args:
        results_a: First result list (e.g., vector search).
        results_b: Second result list (e.g., keyword search or another vector store).
        weights: Tuple of (weight_a, weight_b) for scoring combination.
            Weights should sum to 1.0 or be normalized.

    Returns:
        Merged list of results sorted by combined relevance score.
    """
    wa, wb = weights
    if wa + wb == 0:
        weights = (0.5, 0.5)
    else:
        total = wa + wb
        wa /= total
        wb /= total

    # Score all results from both lists
    scored: Dict[str, Dict[str, Any]] = {}

    for result in results_a:
        doc_id = result.get("id", "")
        if doc_id not in scored:
            scored[doc_id] = {
                "document": result.get("document", ""),
                "metadata": result.get("metadata", {}),
                "combined_score": 0.0,
            }
        scored[doc_id]["combined_score"] += wa * result.get("score", 0.0)

    for result in results_b:
        doc_id = result.get("id", "")
        if doc_id not in scored:
            scored[doc_id] = {
                "document": result.get("document", ""),
                "metadata": result.get("metadata", {}),
                "combined_score": 0.0,
            }
        scored[doc_id]["combined_score"] += wb * result.get("score", 0.0)

    # Sort by combined score (descending)
    merged = sorted(
        scored.values(), key=lambda x: x["combined_score"], reverse=True
    )

    # Re-attach document and metadata
    final_results = []
    for item in merged:
        # Find the original result to get full metadata
        doc_id = list(scored.keys())[list(scored.values()).index(item)]
        orig_a = next((r for r in results_a if r.get("id") == doc_id), None)
        orig_b = next((r for r in results_b if r.get("id") == doc_id), None)

        source = orig_a if orig_a else orig_b
        final_results.append(
            {
                "document": source.get("document", "") if source else item["document"],
                "metadata": source.get("metadata", {}) if source else {},
                "distance": 1.0 - source.get("score", 1.0) if source else 1.0,
                "id": doc_id,
                "score": item["combined_score"],
                "source_attribution": _format_source_attribution(
                    source.get("metadata", {}) if source else {}
                ),
            }
        )

    return final_results