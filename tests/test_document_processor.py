
from docx import Document

from ingestion.document_processor import extract_document


def test_extract_docx(tmp_path):
    docx_path = tmp_path / "sample.docx"

    document = Document()
    document.add_paragraph("Cloud computing provides resources.")
    document.save(docx_path)

    result = extract_document(
        str(docx_path),
        "sample.docx"
    )

    assert result["file_type"] == ".docx"
    assert "Cloud computing" in result["pages"][0]["text"]
    assert result["pages"][0]["page_number"] is None
