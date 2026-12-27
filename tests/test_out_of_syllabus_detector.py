
from ingestion.out_of_syllabus_detector import (
    classify_mapping,
    detect_out_of_syllabus_questions
)


def test_within_syllabus():

    mapping = {
        "status": "Mapped"
    }

    result = classify_mapping(mapping)

    assert result == "Within Syllabus"


def test_needs_review():

    mapping = {
        "status": "Needs Review"
    }

    result = classify_mapping(mapping)

    assert result == "Needs Review"


def test_potentially_out_of_syllabus():

    mapping = {
        "status": "Unmapped"
    }

    result = classify_mapping(mapping)

    assert result == "Potentially Out of Syllabus"


def test_question_with_subquestions():

    questions = [
        {
            "question_number": 1,
            "question_text": "Explain virtualization and security.",
            "subquestions": [
                {
                    "part": "a",
                    "question_text": "Explain virtualization.",
                    "syllabus_mapping": {
                        "status": "Mapped"
                    }
                },
                {
                    "part": "b",
                    "question_text": "Explain cloud security.",
                    "syllabus_mapping": {
                        "status": "Needs Review"
                    }
                }
            ]
        }
    ]

    results = detect_out_of_syllabus_questions(questions)

    assert results[0]["scope_status"] == "Needs Review"

    assert (
        results[0]["subquestions"][0]["scope_status"]
        == "Within Syllabus"
    )

    assert (
        results[0]["subquestions"][1]["scope_status"]
        == "Needs Review"
    )


def test_all_subquestions_out_of_syllabus():

    questions = [
        {
            "question_number": 2,
            "question_text": "Explain unrelated topics.",
            "subquestions": [
                {
                    "part": "a",
                    "question_text": "Explain graphics.",
                    "syllabus_mapping": {
                        "status": "Unmapped"
                    }
                },
                {
                    "part": "b",
                    "question_text": "Explain animation.",
                    "syllabus_mapping": {
                        "status": "Unmapped"
                    }
                }
            ]
        }
    ]

    results = detect_out_of_syllabus_questions(questions)

    assert (
        results[0]["scope_status"]
        == "Potentially Out of Syllabus"
    )
