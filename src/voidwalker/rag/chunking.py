CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


def chunk_text(text, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP):
    if not text or not text.strip():
        return []
    chunks = []
    start = 0
    text_len = len(text)
    while start < text_len:
        end = min(start + chunk_size, text_len)
        chunk = text[start:end]
        chunks.append(chunk)
        start += chunk_size - chunk_overlap
        if start <= 0:
            start = chunk_size
    return chunks


def chunk_by_tokens(text, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP):
    char_chunk_size = chunk_size * 4
    char_overlap = chunk_overlap * 4
    return chunk_text(text, char_chunk_size, char_overlap)


def combine_chunks(chunks):
    separator = chr(10) + chr(10)
    return separator.join(chunks)


def get_chunk_info(chunks):
    return [
        {
            "chunk_index": i,
            "chunk_length": len(chunk),
            "chunk_start_char": sum(len(c) for c in chunks[:i]) if i > 0 else 0,
        }
        for i, chunk in enumerate(chunks)
    ]
