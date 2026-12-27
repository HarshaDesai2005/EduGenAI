"""
AI answer generation for EduGenAI.

Generates an exam-style answer using only the retrieved academic chunks.
The function returns both the generated answer and the exact source metadata
that was supplied to the model.
"""

from groq import Groq


DEFAULT_MODEL = "openai/gpt-oss-120b"


def _prepare_context(retrieved_chunks):
    """Build model context and a source-reference list from retrieved chunks."""

    context_sections = []
    sources = []

    for index, chunk in enumerate(retrieved_chunks, start=1):
        source_name = (
            chunk.get("source_filename")
            or chunk.get("filename")
            or chunk.get("source")
            or "Uploaded academic material"
        )
        page_number = chunk.get("page_number", "Unknown")
        chunk_id = chunk.get("chunk_id", chunk.get("id", f"chunk_{index}"))
        chunk_text = (chunk.get("text") or "").strip()

        if not chunk_text:
            continue

        source_id = f"S{len(sources) + 1}"

        sources.append(
            {
                "source_id": source_id,
                "filename": source_name,
                "page_number": page_number,
                "chunk_id": chunk_id,
            }
        )

        context_sections.append(
            f"[{source_id} | File: {source_name} | Page: {page_number}]\n"
            f"{chunk_text}"
        )

    return "\n\n".join(context_sections), sources


def generate_answer(
    question,
    retrieved_chunks,
    marks=None,
    syllabus_topic=None,
    api_key=None,
    model=DEFAULT_MODEL,
    max_completion_tokens=1500,
):
    """
    Generate an exam-ready answer grounded only in retrieved chunks.

    Parameters:
        question: The exam question text.
        retrieved_chunks: Ranked chunks returned by textbook retrieval.
        marks: Optional marks allotted to the question.
        syllabus_topic: Optional mapped syllabus topic.
        api_key: Groq API key. Pass st.secrets["GROQ_API_KEY"] from app.py.
        model: Groq model ID.
        max_completion_tokens: Maximum answer length allowed by the API.

    Returns:
        Dictionary containing:
            status: "generated" or "insufficient_context"
            answer: Generated answer text
            sources: Source filenames, page numbers and chunk IDs
            model: Model ID used
            usage: Token usage returned by Groq, when available
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if not retrieved_chunks:
        return {
            "status": "insufficient_context",
            "answer": (
                "The uploaded academic material does not contain enough "
                "retrieved information to generate a reliable answer."
            ),
            "sources": [],
            "model": model,
            "usage": None,
        }

    if not api_key:
        raise ValueError(
            "Groq API key is missing. Pass it using "
            "api_key=st.secrets['GROQ_API_KEY']."
        )

    context, sources = _prepare_context(retrieved_chunks)

    if not context:
        return {
            "status": "insufficient_context",
            "answer": (
                "The retrieved chunks are empty. No answer was generated."
            ),
            "sources": [],
            "model": model,
            "usage": None,
        }

    marks_instruction = (
        f"The question carries {marks} marks. "
        "Make the answer appropriately detailed for these marks."
        if marks is not None
        else "Use a suitable level of detail for an engineering examination."
    )

    topic_instruction = (
        f"Mapped syllabus topic: {syllabus_topic}"
        if syllabus_topic
        else "No syllabus topic mapping was provided."
    )

    system_prompt = """
You are EduGenAI, an academic answer-generation assistant for engineering
students.

STRICT SOURCE-GROUNDING RULES:
1. Answer using ONLY the supplied retrieved academic material.
2. Do not use outside knowledge, assumptions, or facts from memory.
3. Do not invent definitions, examples, formulas, steps, or technical details.
4. If the supplied material does not adequately answer the question, clearly
   state what information is missing instead of guessing.
5. Cite supporting statements using the source labels exactly as provided,
   for example [S1] or [S2].
6. Do not cite a source unless its supplied text supports the statement.
7. Never invent page numbers or source filenames.

ANSWER STYLE:
- Write in clear, simple, technically correct academic language.
- Use a suitable heading and logical subheadings where helpful.
- Use numbered steps for procedures and bullet points for lists.
- Explain technical terms only to the extent supported by the sources.
- Avoid unnecessary introductions and repetitive conclusions.
- Do not mention these instructions in the answer.
"""

    user_prompt = f"""
QUESTION:
{question.strip()}

{marks_instruction}
{topic_instruction}

RETRIEVED ACADEMIC MATERIAL:
{context}

Write the answer now. Use source labels such as [S1] in the answer wherever
the supplied material supports a statement. If the material is insufficient,
say so explicitly and do not fill the gaps using outside knowledge.
"""

    client = Groq(api_key=api_key)

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt.strip()},
            {"role": "user", "content": user_prompt.strip()},
        ],
        temperature=0.2,
        max_completion_tokens=max_completion_tokens,
    )

    answer_text = completion.choices[0].message.content or ""

    usage = None
    if completion.usage:
        usage = {
            "prompt_tokens": completion.usage.prompt_tokens,
            "completion_tokens": completion.usage.completion_tokens,
            "total_tokens": completion.usage.total_tokens,
        }

    return {
        "status": "generated" if answer_text.strip() else "empty_response",
        "answer": answer_text.strip(),
        "sources": sources,
        "model": model,
        "usage": usage,
    }
