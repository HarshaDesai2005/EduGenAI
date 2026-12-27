
from pathlib import Path

from pypdf import PdfReader

from ingestion.syllabus_parser import (
    extract_syllabus_details,
    extract_syllabus_structure,
    calculate_total_units,
    calculate_total_topics,
    calculate_total_lab_experiments,
    calculate_total_mini_projects
)


PDF_PATH = Path(__file__).parent / "fixtures" / "CC Syllabus.pdf"


def get_actual_pdf_text():
    reader = PdfReader(str(PDF_PATH))

    return "\n".join(
        page.extract_text() or ""
        for page in reader.pages
    )


def test_extract_five_theory_modules():
    text = get_actual_pdf_text()
    details = extract_syllabus_details(text)

    assert len(details["modules"]) == 5


def test_module_titles():
    text = get_actual_pdf_text()
    details = extract_syllabus_details(text)

    titles = [
        module["module_title"]
        for module in details["modules"]
    ]

    assert titles == [
        "Introduction",
        "Virtualization",
        "Cloud Computing Architecture",
        "Cloud Security",
        "Cloud Applications"
    ]


def test_module_hours():
    text = get_actual_pdf_text()
    modules = extract_syllabus_structure(text)

    assert all(module["hours"] == 8 for module in modules)


def test_topics_are_extracted():
    text = get_actual_pdf_text()
    modules = extract_syllabus_structure(text)

    assert calculate_total_topics(modules) > 0

    all_topics = [
        topic.lower()
        for module in modules
        for topic in module["topics"]
    ]

    assert any("aws" in topic for topic in all_topics)
    assert any("virtualization" in topic for topic in all_topics)


def test_five_lab_experiments():
    text = get_actual_pdf_text()
    details = extract_syllabus_details(text)

    assert calculate_total_lab_experiments(
        details["lab_experiments"]
    ) == 5


def test_five_mini_projects():
    text = get_actual_pdf_text()
    details = extract_syllabus_details(text)

    assert calculate_total_mini_projects(
        details["mini_projects"]
    ) == 5


def test_empty_syllabus():
    details = extract_syllabus_details("")

    assert details["modules"] == []
    assert details["lab_experiments"] == []
    assert details["mini_projects"] == []


def test_total_units():
    text = get_actual_pdf_text()
    modules = extract_syllabus_structure(text)

    assert calculate_total_units(modules) == 5
