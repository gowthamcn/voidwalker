"""VOIDWALKER RAG Document Ingestion Module.

Provides PDF and text file parsing, extraction, and preprocessing
for the RAG pipeline.

Supports:
- PDF text extraction (via pymupdf/fitz or pypdf)
- Plain text file reading
- Encoding detection and normalization
- Pre-filtering for valid content
"""

import os
import logging
from typing import Any, Dict, List, Optional, Tuple

from voidwalker.rag import chunking
from voidwalker.rag.chunking import get_chunk_info

logger = logging.getLogger(__name__)

# Try to import PDF extraction libraries
try:
    import fitz  # pymupdf
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

try:
    from pypdf import PdfReader
    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False

TEXT_ENCODINGS = ["utf-8", "latin-1", "cp1252", "iso-8859-1"]


def detect_encoding(file_path: str) -> str:
    """Detect the text encoding of a file.

    Tries common encodings and returns the first one that decodes
    the file without errors.

    Args:
        file_path: Path to the file to test.

    Returns:
        The detected encoding name (str).
    """
    for encoding in TEXT_ENCODINGS:
        try:
            with open(file_path, "r", encoding=encoding) as f:
                f.read()
            return encoding
        except (UnicodeDecodeError, LookupError):
            continue
    # Fall back to utf-8 with errors replaced
    return "utf-8"


def read_text_file(file_path: str) -> Optional[str]:
    """Read a text file with encoding detection.

    Args:
        file_path: Path to the text file.

    Returns:
        The file content as a string, or None if the file cannot be read.
    """
    if not os.path.exists(file_path):
        logger.error(f"File not found: {file_path}")
        return None

    encoding = detect_encoding(file_path)
    try:
        with open(file_path, "r", encoding=encoding) as f:
            content = f.read()
        return content
    except Exception as e:
        logger.error(f"Error reading {file_path}: {e}")
        return None


def extract_pdf_text(file_path: str) -> Optional[str]:
    """Extract text from a PDF file.

    Tries pymupdf (fitz) first, then pypdf as fallback.

    Args:
        file_path: Path to the PDF file.

    Returns:
        Extracted text as a string, or None if extraction fails.
    """
    if not os.path.exists(file_path):
        logger.error(f"PDF file not found: {file_path}")
        return None

    text = None

    # Try pymupdf first
    if PDF_AVAILABLE:
        try:
            import fitz as fitz_import
            doc = fitz_import.open(file_path)
            pages_text = []
            for page_num in range(len(doc)):
                page = doc[page_num]
                pages_text.append(page.get_text())
            doc.close()
            text = "\n".join(pages_text)
        except Exception as e:
            logger.warning(f"pymupdf failed for {file_path}: {e}")
            text = None

    # Fall back to pypdf
    if text is None and PYPDF_AVAILABLE:
        try:
            from pypdf import PdfReader
            reader = PdfReader(file_path)
            pages_text = []
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    pages_text.append(page_text)
            text = "\n".join(pages_text)
        except Exception as e:
            logger.warning(f"pypdf failed for {file_path}: {e}")
            text = None

    if text:
        # Normalize whitespace
        text = "\n".join(line.strip() for line in text.split("\n") if line.strip())

    return text


def ingest_document(
    file_path: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    embed: bool = True,
) -> Dict[str, Any]:
    """Ingest a single document (PDF or text) into the RAG pipeline.

    This is the main entry point for document processing:
    1. Read the file
    2. Extract text (PDF parsing or direct text)
    3. Chunk the text into overlapping segments
    4. (Optional) Return chunked output ready for embedding

    Args:
        file_path: Path to the document file (PDF or .txt).
        chunk_size: Maximum characters per chunk (default 1000).
        chunk_overlap: Characters of overlap between consecutive chunks (default 200).
        embed: Whether to include embedding-related info (default True).

    Returns:
        Dict with the following keys:
        - "file_path": The original file path
        - "content": The full extracted text
        - "chunks": List of text chunks
        - "n_chunks": Number of chunks
        - "chunk_info": Metadata about each chunk (index, length, start position)
        - "error": Error message if ingestion failed, else None
    """
    # Step 1: Extract text
    content = None

    if file_path.lower().endswith(".pdf"):
        content = extract_pdf_text(file_path)
    else:
        content = read_text_file(file_path)

    if content is None or not content.strip():
        return {
            "file_path": file_path,
            "content": "",
            "chunks": [],
            "n_chunks": 0,
            "chunk_info": [],
            "error": "No content extracted from document",
        }

    # Step 2: Chunk the text
    chunks = chunking.chunk_text(content, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    chunk_info = get_chunk_info(chunks)

    result: Dict[str, Any] = {
        "file_path": file_path,
        "content": content,
        "chunks": chunks,
        "n_chunks": len(chunks),
        "chunk_info": chunk_info,
        "error": None,
    }

    return result


def ingest_documents(
    file_paths: List[str],
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    embed: bool = True,
) -> List[Dict[str, Any]]:
    """Ingest multiple documents into the RAG pipeline.

    Args:
        file_paths: List of file paths to process.
        chunk_size: Maximum characters per chunk.
        chunk_overlap: Characters of overlap between chunks.
        embed: Whether to include embedding info.

    Returns:
        List of ingestion result dicts, one per input file.
    """
    results = []
    for fp in file_paths:
        result = ingest_document(
            file_path=fp,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            embed=embed,
        )
        results.append(result)
        logger.info(
            f"Ingested {fp}: {result['n_chunks']} chunks "
            f"(error: {result['error']})"
        )
    return results


def get_document_stats(
    ingestion_results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute statistics from ingestion results.

    Args:
        ingestion_results: List of result dicts from ingest_documents.

    Returns:
        Dict with statistics including total chunks, total characters,
        error count, etc.
    """
    total_chunks = sum(r.get("n_chunks", 0) for r in ingestion_results)
    total_chars = sum(len(r.get("content", "")) for r in ingestion_results)
    error_count = sum(1 for r in ingestion_results if r.get("error") is not None)
    successful = sum(
        1 for r in ingestion_results if r.get("error") is None
    )

    return {
        "total_files": len(ingestion_results),
        "total_chunks": total_chunks,
        "total_characters": total_chars,
        "successful_ingests": successful,
        "failed_ingests": error_count,
        "average_chunks_per_file": total_chunks / max(successful, 1),
    }