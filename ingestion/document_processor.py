
from pathlib import Path

from docx import Document
from pypdf import PdfReader


def extract_pdf(file_path):
    """Extract text from a PDF while preserving page numbers."""

    reader = PdfReader(file_path)
    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""

        pages.append({
            "page_number": page_number,
            "text": text.strip()
        })

    return pages


def extract_docx(file_path):
    """Extract paragraphs from a DOCX document."""

    document = Document(file_path)

    text = "\n".join(
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    )

    return [{
        "page_number": None,
        "text": text.strip()
    }]


def extract_document(file_path, filename):
    """Choose the correct extractor based on file extension."""

    extension = Path(filename).suffix.lower()

    if extension == ".pdf":
        pages = extract_pdf(file_path)

    elif extension == ".docx":
        pages = extract_docx(file_path)

    else:
        raise ValueError(
            f"Unsupported file format: {extension}"
        )

    if not any(page["text"] for page in pages):
        raise ValueError(
            "No extractable text found. "
            "The document may be scanned or image-based."
        )

    return {
        "filename": filename,
        "file_type": extension,
        "pages": pages
    }
