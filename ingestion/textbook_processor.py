
# --------------------------------------------------
# TEXTBOOK PROCESSING AND CHUNKING
# --------------------------------------------------


def chunk_document(
    document_result,
    chunk_size=250,
    overlap=40
):
    """
    Divide an extracted document into smaller chunks.

    Each chunk retains:
    - Unique chunk ID
    - Source filename
    - Page number
    - Extracted text
    - Word count
    """

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be non-negative and smaller than chunk size."
        )

    chunks = []

    filename = document_result.get(
        "filename",
        "Unknown document"
    )

    pages = document_result.get("pages", [])

    chunk_number = 1

    step = chunk_size - overlap

    for page in pages:

        page_number = page.get("page_number")

        page_text = page.get("text", "").strip()

        if not page_text:
            continue

        words = page_text.split()

        start = 0

        while start < len(words):

            end = min(
                start + chunk_size,
                len(words)
            )

            chunk_words = words[start:end]

            chunk_text = " ".join(chunk_words)

            chunks.append({

                "chunk_id": chunk_number,

                "source": filename,

                "page_number": page_number,

                "text": chunk_text,

                "word_count": len(chunk_words)

            })

            chunk_number += 1

            if end == len(words):
                break

            start += step

    return chunks
