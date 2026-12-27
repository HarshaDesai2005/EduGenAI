
from ingestion.textbook_processor import chunk_document


def test_empty_document():

    document = {
        "filename": "book.pdf",
        "pages": []
    }

    chunks = chunk_document(document)

    assert chunks == []


def test_single_page_chunking():

    document = {
        "filename": "book.pdf",
        "pages": [
            {
                "page_number": 1,
                "text": "Cloud computing provides computing services over the internet."
            }
        ]
    }

    chunks = chunk_document(
        document,
        chunk_size=5,
        overlap=1
    )

    assert len(chunks) == 2

    assert chunks[0]["page_number"] == 1

    assert chunks[0]["word_count"] == 5

    assert chunks[1]["word_count"] == 4


def test_chunk_metadata():

    document = {
        "filename": "cloud_book.pdf",
        "pages": [
            {
                "page_number": 3,
                "text": "Cloud computing virtualization storage networking"
            }
        ]
    }

    chunks = chunk_document(document)

    assert chunks[0]["source"] == "cloud_book.pdf"

    assert chunks[0]["page_number"] == 3

    assert chunks[0]["chunk_id"] == 1


def test_overlap():

    document = {
        "filename": "book.pdf",
        "pages": [
            {
                "page_number": 1,
                "text": "one two three four five six seven eight nine ten"
            }
        ]
    }

    chunks = chunk_document(
        document,
        chunk_size=5,
        overlap=2
    )

    assert chunks[0]["text"] == "one two three four five"

    assert chunks[1]["text"] == "four five six seven eight"

    assert chunks[2]["text"] == "seven eight nine ten"


def test_multiple_pages():

    document = {
        "filename": "book.pdf",
        "pages": [
            {
                "page_number": 1,
                "text": "First page content"
            },
            {
                "page_number": 2,
                "text": "Second page content"
            }
        ]
    }

    chunks = chunk_document(document)

    assert len(chunks) == 2

    assert chunks[0]["page_number"] == 1

    assert chunks[1]["page_number"] == 2
