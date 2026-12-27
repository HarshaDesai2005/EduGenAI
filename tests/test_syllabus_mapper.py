
from ingestion.syllabus_mapper import (
    tokenize,
    calculate_similarity,
    map_question_to_syllabus,
    map_questions_to_syllabus
)


# Sample syllabus structure based on your actual parser output

SAMPLE_MODULES = [
    {
        "module_number": 1,
        "module_title": "Introduction",
        "topics": [
            "Cloud Computing at a Glance",
            "Historical Developments",
            "AWS"
        ]
    },
    {
        "module_number": 2,
        "module_title": "Virtualization",
        "topics": [
            "Introduction",
            "Characteristics of Virtualized Environments",
            "Taxonomy of Virtualization Techniques",
            "Execution Virtualization"
        ]
    },
    {
        "module_number": 4,
        "module_title": "Cloud Security",
        "topics": [
            "Cloud Security Risks",
            "Privacy Impact Assessment",
            "VM Security"
        ]
    }
]


def test_tokenize():

    result = tokenize("Explain Cloud Computing")

    assert "cloud" in result
    assert "computing" in result
    assert "explain" not in result


def test_calculate_similarity():

    score = calculate_similarity(
        "Explain virtualization features",
        "Virtualization"
    )

    assert score == 1.0


def test_map_virtualization_question():

    result = map_question_to_syllabus(
        "Explain virtualization features and their benefits",
        SAMPLE_MODULES
    )

    assert result["module_number"] == 2
    assert result["topic"] == "Characteristics of Virtualized Environments" or result["topic"] == "Taxonomy of Virtualization Techniques" or result["topic"] == "Execution Virtualization" or result["topic"] == "Introduction"


def test_map_cloud_security_question():

    result = map_question_to_syllabus(
        "Discuss cloud security risks",
        SAMPLE_MODULES
    )

    assert result["module_number"] == 4
    assert result["status"] == "Mapped"


def test_unmapped_question():

    result = map_question_to_syllabus(
        "Explain computer graphics rendering",
        SAMPLE_MODULES
    )

    assert result["status"] == "Unmapped"


def test_map_subquestions():

    questions = [
        {
            "question_number": 1,
            "question_text": "Explain virtualization and cloud security.",
            "marks": 10,
            "subquestions": [
                {
                    "part": "a",
                    "question_text": "Explain virtualization features.",
                    "marks": 5
                },
                {
                    "part": "b",
                    "question_text": "Discuss cloud security risks.",
                    "marks": 5
                }
            ]
        }
    ]

    results = map_questions_to_syllabus(
        questions,
        SAMPLE_MODULES
    )

    mapped = results[0]["subquestions"]

    assert mapped[0]["syllabus_mapping"]["module_number"] == 2
    assert mapped[1]["syllabus_mapping"]["module_number"] == 4

