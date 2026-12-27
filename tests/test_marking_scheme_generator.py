
import sys
import tomllib
from pathlib import Path

# Add project root to Python path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from generation.marking_scheme_generator import (
    generate_marking_scheme,
    validate_marking_scheme
)


def main():

    # Load Groq API key
    secrets_path = PROJECT_ROOT / ".streamlit" / "secrets.toml"

    with secrets_path.open("rb") as file:
        secrets = tomllib.load(file)

    api_key = secrets["GROQ_API_KEY"]

    # Sample question
    question = "Explain the characteristics of cloud computing."

    marks = 10

    syllabus_topic = "Introduction to Cloud Computing"

    # Sample model answer
    model_answer = """
    Cloud computing provides convenient, on-demand network
    access to a shared pool of configurable computing resources.
    These resources can be rapidly provisioned and released
    with minimal management effort.
    """

    # Sample retrieved textbook material
    retrieved_chunks = [
        {
            "chunk_id": "test_chunk_1",
            "source_filename": "Cloud_Computing_Textbook.pdf",
            "page_number": 15,
            "text": """
            Cloud computing provides on-demand network access
            to a shared pool of configurable computing resources.
            Its characteristics include on-demand self-service,
            broad network access, resource pooling, rapid elasticity
            and measured service.
            """
        }
    ]

    print("\nGenerating marking scheme...\n")

    result = generate_marking_scheme(
        question=question,
        model_answer=model_answer,
        retrieved_chunks=retrieved_chunks,
        marks=marks,
        syllabus_topic=syllabus_topic,
        api_key=api_key
    )

    print("STATUS:", result["status"])

    if result["status"] != "generated":
        print("\nMarking scheme generation failed.")
        print(result)
        return

    print("\nGENERATED MARKING SCHEME:\n")
    print(result["marking_scheme"])

    print("\nSOURCES:", result["sources"])

    print("\nTOKEN USAGE:", result["usage"])

    # Validate allocated marks
    print("\nValidating marking scheme...\n")

    validation = validate_marking_scheme(
        result["marking_scheme"],
        marks
    )

    print("MARK VALIDATION:")
    print(validation)

    if validation["valid"]:
        print("\nSUCCESS: Mark allocation matches the question marks.")
    else:
        print("\nFAILED: Mark allocation does not match the expected marks.")


if __name__ == "__main__":
    main()
