import re
import math
from collections import Counter


# Common words that do not contribute much to retrieval.
STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were",
    "in", "on", "at", "to", "of", "for", "and",
    "or", "with", "by", "from", "as", "it", "this",
    "that", "these", "those", "be", "been", "being",
    "what", "which", "who", "whom", "how", "why",
    "explain", "describe", "discuss", "define",
    "write", "list", "give"
}


def tokenize(text):
    """Convert text into lowercase tokens and remove common words."""
    if not text:
        return []

    words = re.findall(r"[a-zA-Z0-9]+", text.lower())
    return [word for word in words if word not in STOP_WORDS]


def calculate_idf(documents):
    """Calculate inverse document frequency for tokenized documents."""
    total_documents = len(documents)
    if total_documents == 0:
        return {}

    document_frequency = Counter()
    for document in documents:
        document_frequency.update(set(document))

    return {
        word: math.log((total_documents + 1) / (frequency + 1)) + 1
        for word, frequency in document_frequency.items()
    }


def calculate_tfidf(tokens, idf):
    """Convert tokens into a normalized-term-frequency TF-IDF vector."""
    word_counts = Counter(tokens)
    total_words = len(tokens)

    if total_words == 0:
        return {}

    return {
        word: (count / total_words) * idf.get(word, 0)
        for word, count in word_counts.items()
        if idf.get(word, 0) != 0
    }


def cosine_similarity(vector1, vector2):
    """Calculate cosine similarity between two sparse TF-IDF vectors."""
    if not vector1 or not vector2:
        return 0.0

    # Iterate over the smaller vector for a faster sparse dot product.
    if len(vector1) > len(vector2):
        vector1, vector2 = vector2, vector1

    dot_product = sum(
        value * vector2.get(word, 0.0)
        for word, value in vector1.items()
    )

    magnitude1 = math.sqrt(sum(value * value for value in vector1.values()))
    magnitude2 = math.sqrt(sum(value * value for value in vector2.values()))

    if magnitude1 == 0 or magnitude2 == 0:
        return 0.0

    return dot_product / (magnitude1 * magnitude2)


def build_retrieval_index(chunks):
    """
    Build a reusable TF-IDF index for a collection of chunks.

    Tokenization, IDF calculation, chunk vectors and vector magnitudes are
    calculated once. Reuse this index to retrieve passages for many questions.
    """
    valid_chunks = []
    document_tokens = []

    for chunk in chunks or []:
        tokens = tokenize(chunk.get("text", ""))
        if tokens:
            valid_chunks.append(chunk)
            document_tokens.append(tokens)

    idf = calculate_idf(document_tokens)
    indexed_documents = []

    for chunk, tokens in zip(valid_chunks, document_tokens):
        vector = calculate_tfidf(tokens, idf)
        magnitude = math.sqrt(sum(value * value for value in vector.values()))
        indexed_documents.append({
            "chunk": chunk,
            "vector": vector,
            "magnitude": magnitude,
        })

    return {
        "idf": idf,
        "documents": indexed_documents,
        "chunk_count": len(valid_chunks),
    }


def retrieve_from_index(query, index, top_k=5, syllabus_topic=None):
    """Retrieve the top matching chunks from a previously built index."""
    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    if not query or not query.strip() or not index:
        return []

    search_query = query
    if syllabus_topic:
        search_query += " " + syllabus_topic

    query_tokens = tokenize(search_query)
    if not query_tokens:
        return []

    query_vector = calculate_tfidf(query_tokens, index.get("idf", {}))
    if not query_vector:
        return []

    query_magnitude = math.sqrt(
        sum(value * value for value in query_vector.values())
    )
    if query_magnitude == 0:
        return []

    results = []

    for document in index.get("documents", []):
        chunk_vector = document["vector"]
        chunk_magnitude = document["magnitude"]

        if chunk_magnitude == 0:
            continue

        # Sparse dot product; no need to rebuild the chunk vector.
        if len(query_vector) <= len(chunk_vector):
            dot_product = sum(
                value * chunk_vector.get(word, 0.0)
                for word, value in query_vector.items()
            )
        else:
            dot_product = sum(
                value * query_vector.get(word, 0.0)
                for word, value in chunk_vector.items()
            )

        if dot_product <= 0:
            continue

        score = dot_product / (query_magnitude * chunk_magnitude)
        result = document["chunk"].copy()
        result["relevance_score"] = round(score, 4)
        results.append(result)

    results.sort(key=lambda item: item["relevance_score"], reverse=True)
    return results[:top_k]


def retrieve_relevant_chunks(query, chunks, top_k=5, syllabus_topic=None):
    """Backward-compatible one-off retrieval API."""
    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    if not query or not query.strip() or not chunks:
        return []

    index = build_retrieval_index(chunks)
    return retrieve_from_index(
        query=query,
        index=index,
        top_k=top_k,
        syllabus_topic=syllabus_topic,
    )
