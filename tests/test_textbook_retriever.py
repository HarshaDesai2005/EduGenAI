
import pytest

from ingestion.textbook_retriever import (
    tokenize,
    calculate_idf,
    calculate_tfidf,
    cosine_similarity,
    retrieve_relevant_chunks
)


def sample_chunks():

    return [
        {
            "chunk_id": 1,
            "source": "cloud_book.pdf",
            "page_number": 10,
            "text": "Cloud computing provides internet based computing services."
        },
        {
            "chunk_id": 2,
            "source": "cloud_book.pdf",
            "page_number": 20,
            "text": "Virtualization creates virtual machines and manages hardware resources."
        },
        {
            "chunk_id": 3,
            "source": "cloud_book.pdf",
            "page_number": 30,
            "text": "Cloud security protects data using encryption and access control."
        }
    ]


def test_tokenize():

    tokens = tokenize("The Cloud Computing Architecture")

    assert "cloud" in tokens
    assert "computing" in tokens
    assert "the" not in tokens


def test_calculate_idf():

    documents = [
        ["cloud", "computing"],
        ["cloud", "security"]
    ]

    idf = calculate_idf(documents)

    assert "cloud" in idf
    assert "security" in idf

    assert idf["security"] > idf["cloud"]


def test_calculate_tfidf():

    idf = {
        "cloud": 2.0,
        "computing": 1.5
    }

    vector = calculate_tfidf(
        ["cloud", "computing"],
        idf
    )

    assert vector["cloud"] == 1.0
    assert vector["computing"] == 0.75


def test_cosine_similarity():

    vector1 = {
        "cloud": 1.0,
        "computing": 0.5
    }

    vector2 = {
        "cloud": 1.0,
        "computing": 0.5
    }

    score = cosine_similarity(
        vector1,
        vector2
    )

    assert score == pytest.approx(1.0)


def test_retrieve_relevant_chunks():

    chunks = sample_chunks()

    results = retrieve_relevant_chunks(
        "Explain cloud computing services",
        chunks
    )

    assert len(results) > 0

    assert results[0]["chunk_id"] == 1

    assert "relevance_score" in results[0]


def test_retrieval_ranking():

    chunks = sample_chunks()

    results = retrieve_relevant_chunks(
        "Explain virtualization and virtual machines",
        chunks
    )

    assert results[0]["chunk_id"] == 2


def test_syllabus_topic():

    chunks = sample_chunks()

    results = retrieve_relevant_chunks(
        "Explain data protection",
        chunks,
        syllabus_topic="Cloud security encryption"
    )

    assert results[0]["chunk_id"] == 3


def test_top_k():

    chunks = sample_chunks()

    results = retrieve_relevant_chunks(
        "Cloud computing security virtualization",
        chunks,
        top_k=2
    )

    assert len(results) <= 2


def test_empty_query():

    results = retrieve_relevant_chunks(
        "",
        sample_chunks()
    )

    assert results == []


def test_empty_chunks():

    results = retrieve_relevant_chunks(
        "Cloud computing",
        []
    )

    assert results == []


def test_invalid_top_k():

    with pytest.raises(ValueError):

        retrieve_relevant_chunks(
            "Cloud computing",
            sample_chunks(),
            top_k=0
        )
