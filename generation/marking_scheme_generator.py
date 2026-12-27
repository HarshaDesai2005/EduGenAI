
from groq import Groq


def generate_marking_scheme(
    question,
    model_answer,
    retrieved_chunks,
    marks,
    syllabus_topic=None,
    api_key=None,
    model="openai/gpt-oss-120b",
    max_completion_tokens=1500
):
    """
    Generate a source-grounded marking scheme for an exam question.
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if not model_answer or not model_answer.strip():
        raise ValueError("Model answer cannot be empty.")

    if not retrieved_chunks:
        return {
            "status": "insufficient_context",
            "marking_scheme": (
                "A marking scheme cannot be generated because "
                "no supporting academic material was retrieved."
            ),
            "sources": [],
            "model": model,
            "usage": None
        }

    if not api_key:
        raise ValueError("Groq API key is required.")

    client = Groq(api_key=api_key)

    # Prepare academic source context.
    context_parts = []
    sources = []

    for index, chunk in enumerate(retrieved_chunks, start=1):

        source_id = f"S{index}"

        filename = (
            chunk.get("source_filename")
            or chunk.get("filename")
            or chunk.get("source")
            or "Unknown"
        )

        page_number = chunk.get("page_number", "-")

        chunk_id = chunk.get("chunk_id", chunk.get("id", "-"))

        context_parts.append(
            f"[{source_id}]\n"
            f"Source: {filename}\n"
            f"Page: {page_number}\n"
            f"Content: {chunk.get('text', '')}"
        )

        sources.append({
            "source_id": source_id,
            "filename": filename,
            "page_number": page_number,
            "chunk_id": chunk_id
        })

    academic_context = "\n\n".join(context_parts)

    system_prompt = """
You are an academic examination marking scheme generator.

Your task is to prepare a detailed, fair and structured marking scheme.

STRICT RULES:

1. Use only the supplied academic source material and model answer.
2. Do not introduce unsupported facts or concepts.
3. Divide the total marks among clear evaluation criteria.
4. Ensure that the allocated marks add up exactly to the
   question's total marks.
5. Include essential concepts and expected answer points.
6. Explain how partial marks should be awarded.
7. Accept alternative valid expressions where supported
   by the supplied material.
8. Include source citations such as [S1] wherever applicable.
9. Do not award marks for unsupported or irrelevant content.
10. If the supplied material is insufficient for a criterion,
    explicitly mention that it needs faculty verification.

OUTPUT FORMAT:

## Marking Scheme

### 1. Evaluation Criteria
Present a table with:
- Criterion
- Expected answer points
- Marks

### 2. Essential Keywords
List important terms and concepts expected in the answer.

### 3. Partial Marking Guidelines
Explain how partial credit should be awarded.

### 4. Alternative Valid Answers
Mention acceptable alternatives supported by the material.

### 5. Total Marks
Show the sum of all allocated marks.
"""

    user_prompt = f"""
QUESTION:
{question}

TOTAL MARKS:
{marks}

SYLLABUS TOPIC:
{syllabus_topic or "Not specified"}

GENERATED MODEL ANSWER:
{model_answer}

RETRIEVED ACADEMIC MATERIAL:
{academic_context}

Generate the detailed marking scheme.
Ensure the allocated marks add up exactly to {marks}.
"""

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        temperature=0.2,
        max_completion_tokens=max_completion_tokens
    )

    marking_scheme = response.choices[0].message.content

    usage = None

    if response.usage:
        usage = {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens
        }

    return {
        "status": "generated",
        "marking_scheme": marking_scheme,
        "sources": sources,
        "model": model,
        "usage": usage
    }


import re


def validate_marking_scheme(marking_scheme, expected_marks):
    """
    Checks whether the marks allocated in the marking scheme
    add up to the expected question marks.
    """

    allocated_marks = []

    for line in marking_scheme.splitlines():

        line = line.strip()

        if not line.startswith("|"):
            continue

        columns = [
            column.strip()
            for column in line.strip("|").split("|")
        ]

        if len(columns) < 3:
            continue

        criterion = columns[0].lower()

        # Ignore table headers and total rows
        if "criterion" in criterion or "total" in criterion:
            continue

        mark_match = re.fullmatch(
            r"\**\s*(\d+(?:\.\d+)?)\s*\**",
            columns[-1]
        )

        if mark_match:
            allocated_marks.append(float(mark_match.group(1)))

    if not allocated_marks:
        return {
            "valid": False,
            "allocated_marks": 0,
            "expected_marks": expected_marks,
            "message": "No evaluation criteria marks could be extracted."
        }

    total = sum(allocated_marks)

    valid = abs(total - float(expected_marks)) < 0.001

    return {
        "valid": valid,
        "allocated_marks": total,
        "expected_marks": float(expected_marks),
        "message": (
            "Mark allocation is valid."
            if valid
            else f"Allocated {total} marks, but expected {expected_marks}."
        )
    }
