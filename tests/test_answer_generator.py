import streamlit as st
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
from generation.answer_generator import generate_answer


def main():
    api_key = st.secrets["GROQ_API_KEY"]

    # Small smoke-test context to verify that the Groq API connection works.
    # This is test text only; it is not intended as EduGenAI textbook content.
    test_chunks = [
        {
            "chunk_id": "smoke_test_1",
            "source_filename": "smoke_test_material.txt",
            "page_number": 1,
            "text": (
                "Cloud computing is a model for enabling convenient, "
                "on-demand network access to a shared pool of configurable "
                "computing resources that can be rapidly provisioned and "
                "released with minimal management effort."
            ),
        }
    ]

    result = generate_answer(
        question="Define cloud computing.",
        retrieved_chunks=test_chunks,
        marks=2,
        syllabus_topic="Introduction to Cloud Computing",
        api_key=api_key,
    )

    print("\nSTATUS:", result["status"])
    print("\nGENERATED ANSWER:\n")
    print(result["answer"])
    print("\nSOURCES:", result["sources"])
    print("\nTOKEN USAGE:", result["usage"])


if __name__ == "__main__":
    main()
