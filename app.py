
import re
import tempfile
from pathlib import Path

import streamlit as st

from ingestion.document_processor import extract_document

from ingestion.question_parser import (
    extract_questions,
    calculate_total_marks
)

from ingestion.syllabus_parser import (
    extract_syllabus_details,
    calculate_total_units,
    calculate_total_topics,
    calculate_total_lab_experiments,
    calculate_total_mini_projects
)

from ingestion.syllabus_mapper import map_questions_to_syllabus

from ingestion.out_of_syllabus_detector import (
    detect_out_of_syllabus_questions
)

from ingestion.textbook_processor import chunk_document

from ingestion.textbook_retriever import (
    build_retrieval_index,
    retrieve_from_index
)

from generation.answer_generator import generate_answer

from generation.marking_scheme_generator import (
    generate_marking_scheme,
    validate_marking_scheme
)


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="DSCE AI Evaluation System",
    page_icon="📘",
    layout="wide"
)


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def process_uploaded_document(uploaded_file):

    suffix = Path(uploaded_file.name).suffix

    with tempfile.NamedTemporaryFile(
        suffix=suffix,
        delete=False
    ) as temp_file:

        temp_file.write(uploaded_file.getvalue())
        temp_path = temp_file.name

    try:
        result = extract_document(
            temp_path,
            uploaded_file.name
        )

    finally:
        Path(temp_path).unlink(missing_ok=True)

    full_text = "\n".join(
        page["text"]
        for page in result["pages"]
    )

    return result, full_text


def get_numeric_marks(marks):
    """
    Convert extracted marks into a numeric value.
    Returns None if marks cannot be identified.
    """

    if marks is None:
        return None

    if isinstance(marks, (int, float)):
        return marks

    match = re.search(
        r"\d+(?:\.\d+)?",
        str(marks)
    )

    if match:
        value = float(match.group())

        return int(value) if value.is_integer() else value

    return None


def prepare_mapping_rows(mapped_questions):

    mapping_data = []

    for question in mapped_questions:

        question_number = question.get(
            "question_number", "-"
        )

        choice_type = question.get(
            "choice_type", "Compulsory"
        )

        alternative_group = (
            question.get("alternative_group") or "-"
        )

        subquestions = question.get("subquestions", [])

        if subquestions:
            items = [
                (
                    subquestion,
                    subquestion.get("syllabus_mapping", {})
                )
                for subquestion in subquestions
            ]
        else:
            items = [
                (
                    question,
                    question.get("syllabus_mapping", {})
                )
            ]

        for item, mapping in items:

            status = mapping.get("status", "Unmapped")

            scope_status = item.get(
                "scope_status", "Needs Review"
            )

            module_number = mapping.get("module_number")

            module_name = (
                f"Module {module_number}"
                if module_number is not None
                else "-"
            )

            mapping_data.append({

                "Question": f"Q{question_number}",

                "Part": (
                    f"({item.get('part', '-')})"
                    if subquestions else "-"
                ),

                "Question Text": item.get(
                    "question_text", ""
                ),

                "Marks": item.get("marks", "-"),

                "Module": module_name,

                "Module Title": mapping.get(
                    "module_title", "-"
                ),

                "Matched Topic": mapping.get(
                    "topic", "-"
                ),

                "Confidence": mapping.get(
                    "confidence", 0.0
                ),

                "Status": status,

                "Scope Status": scope_status,

                "Choice Type": choice_type,

                "Alternative Group": alternative_group

            })

    return mapping_data


def display_mapping_analysis(mapping_data):

    mapped_count = sum(
        1 for item in mapping_data
        if item["Status"] == "Mapped"
    )

    review_count = sum(
        1 for item in mapping_data
        if item["Status"] == "Needs Review"
    )

    unmapped_count = sum(
        1 for item in mapping_data
        if item["Status"] == "Unmapped"
    )

    within_syllabus = sum(
        1 for item in mapping_data
        if item["Scope Status"] == "Within Syllabus"
    )

    scope_review = sum(
        1 for item in mapping_data
        if item["Scope Status"] == "Needs Review"
    )

    potentially_outside = sum(
        1 for item in mapping_data
        if item["Scope Status"] == "Potentially Out of Syllabus"
    )

    st.subheader("Question Mapping Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Items Analysed", len(mapping_data))
    col2.metric("Mapped", mapped_count)
    col3.metric("Needs Review", review_count)
    col4.metric("Unmapped", unmapped_count)

    st.subheader("Syllabus Scope Analysis")

    col1, col2, col3 = st.columns(3)

    col1.metric("Within Syllabus", within_syllabus)
    col2.metric("Needs Review", scope_review)
    col3.metric("Potentially Out of Syllabus", potentially_outside)

    st.subheader("Question-wise Syllabus Mapping")

    st.dataframe(
        mapping_data,
        width="stretch",
        hide_index=True
    )

    if not mapping_data:

        st.warning(
            "No question items were available for mapping."
        )

    elif unmapped_count == 0 and review_count == 0:

        st.success(
            "All question items have been mapped. "
            "Please verify the suggested topics against "
            "the official syllabus."
        )

    else:

        st.warning(
            f"{review_count} item(s) need review and "
            f"{unmapped_count} item(s) could not be mapped."
        )

    st.caption(
        "Mapping confidence is a keyword-overlap score, "
        "not a probability of correctness. Scope classification "
        "is an initial screening result, not a final academic decision."
    )


def prepare_retrieval_items(mapped_questions):

    retrieval_items = []

    for question in mapped_questions:

        question_number = question.get(
            "question_number", "-"
        )

        subquestions = question.get("subquestions") or []

        items = subquestions if subquestions else [question]

        for item in items:

            question_text = (
                item.get("question_text") or ""
            ).strip()

            mapping = item.get("syllabus_mapping") or question.get(
                "syllabus_mapping", {}
            )

            retrieval_items.append({

                "question_number": question_number,

                "part": item.get("part"),

                "question_text": question_text,

                "marks": item.get("marks", "-"),

                "syllabus_mapping": mapping,

            })

    return retrieval_items


# ==================================================
# RETRIEVAL, ANSWER AND MARKING SCHEME GENERATION
# ==================================================

def display_retrieval_results(
    mapped_questions,
    textbook_chunks,
    reference_chunks
):

    retrieval_items = prepare_retrieval_items(
        mapped_questions
    )

    st.subheader("Textbook Retrieval Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric("Questions Analysed", len(retrieval_items))
    col2.metric("Textbook Chunks", len(textbook_chunks))
    col3.metric("Reference Chunks", len(reference_chunks))

    if not retrieval_items:

        st.warning("No questions are available for retrieval.")
        return

    all_results = []

    total_textbook_passages = 0
    total_reference_passages = 0
    retrieval_errors = 0

    total_items = len(retrieval_items)

    # ----------------------------------------------
    # BUILD RETRIEVAL INDEXES
    # ----------------------------------------------

    textbook_index = None
    reference_index = None

    progress_bar = st.progress(
        0,
        text="Preparing retrieval indexes..."
    )

    status_box = st.status(
        "Preparing retrieval indexes...",
        expanded=False
    )

    if textbook_chunks:

        try:
            textbook_index = build_retrieval_index(
                textbook_chunks
            )

        except Exception as error:

            retrieval_errors += 1
            st.error(
                f"Could not build textbook index: {error}"
            )

    if reference_chunks:

        try:
            reference_index = build_retrieval_index(
                reference_chunks
            )

        except Exception as error:

            retrieval_errors += 1
            st.error(
                f"Could not build reference index: {error}"
            )

    # ----------------------------------------------
    # RETRIEVE FOR EVERY QUESTION
    # ----------------------------------------------

    for index, item in enumerate(
        retrieval_items,
        start=1
    ):

        question_number = item.get(
            "question_number", "-"
        )

        part = item.get("part")

        question_text = item.get(
            "question_text", ""
        )

        mapping = item.get(
            "syllabus_mapping"
        ) or {}

        if not isinstance(mapping, dict):
            mapping = {}

        topic = mapping.get("topic")

        label = (
            f"Q{question_number} ({part})"
            if part
            else f"Q{question_number}"
        )

        item_result = {

            "label": label,

            "item": item,

            "textbook_results": [],

            "reference_results": [],

            "generation_result": None,

            "marking_scheme_result": None,

            "marking_scheme_validation": None,

            "errors": []

        }

        status_box.update(
            label=f"Retrieving {index} of {total_items}: {label}",
            state="running"
        )

        if not question_text.strip():

            item_result["errors"].append(
                "Question text is empty; retrieval was skipped."
            )

            retrieval_errors += 1

        else:

            if textbook_index is not None:

                try:

                    item_result["textbook_results"] = (
                        retrieve_from_index(
                            query=question_text,
                            index=textbook_index,
                            top_k=3,
                            syllabus_topic=topic
                        ) or []
                    )

                    total_textbook_passages += len(
                        item_result["textbook_results"]
                    )

                except Exception as error:

                    item_result["errors"].append(
                        f"Textbook retrieval failed: {error}"
                    )

                    retrieval_errors += 1

            if reference_index is not None:

                try:

                    item_result["reference_results"] = (
                        retrieve_from_index(
                            query=question_text,
                            index=reference_index,
                            top_k=2,
                            syllabus_topic=topic
                        ) or []
                    )

                    total_reference_passages += len(
                        item_result["reference_results"]
                    )

                except Exception as error:

                    item_result["errors"].append(
                        f"Reference retrieval failed: {error}"
                    )

                    retrieval_errors += 1

        all_results.append(item_result)

        progress_bar.progress(
            index / total_items,
            text=f"Retrieved passages for {index}/{total_items}"
        )

    status_box.update(
        label=f"Retrieval completed for {total_items} question items.",
        state="complete"
    )

    # ==================================================
    # AI MODEL ANSWER GENERATION
    # ==================================================

    st.divider()

    st.subheader("AI Model Answer Generation Progress")

    try:

        api_key = st.secrets.get("GROQ_API_KEY")

    except Exception:

        api_key = None

        st.error(
            "Could not read GROQ_API_KEY. Check "
            ".streamlit/secrets.toml."
        )

    generated_count = 0
    generation_errors = 0
    marking_scheme_count = 0
    marking_scheme_errors = 0
    validation_pass_count = 0
    validation_fail_count = 0

    if not api_key:

        st.warning(
            "AI generation skipped because GROQ_API_KEY "
            "is not configured."
        )

    else:

        generation_progress = st.progress(
            0,
            text="Preparing AI generation..."
        )

        generation_status = st.status(
            "Generating model answers and marking schemes...",
            expanded=False
        )

        for generation_index, result in enumerate(
            all_results,
            start=1
        ):

            item = result["item"]

            question_text = (
                item.get("question_text") or ""
            ).strip()

            mapping = item.get(
                "syllabus_mapping"
            ) or {}

            if not isinstance(mapping, dict):
                mapping = {}

            label = result["label"]

            generation_status.update(
                label=(
                    f"Processing {generation_index} of "
                    f"{total_items}: {label}"
                ),
                state="running"
            )

            # Combine retrieved academic passages.
            retrieved_chunks = (
                result["textbook_results"]
                + result["reference_results"]
            )

            numeric_marks = get_numeric_marks(
                item.get("marks")
            )

            if not question_text:

                result["generation_result"] = {
                    "status": "skipped",
                    "answer": "Question text is empty.",
                    "sources": [],
                    "usage": None
                }

                result["marking_scheme_result"] = {
                    "status": "skipped",
                    "marking_scheme": (
                        "Marking scheme generation skipped "
                        "because question text is empty."
                    )
                }

            else:

                # ----------------------------------
                # GENERATE MODEL ANSWER
                # ----------------------------------

                try:

                    answer_result = generate_answer(

                        question=question_text,

                        retrieved_chunks=retrieved_chunks,

                        marks=numeric_marks,

                        syllabus_topic=mapping.get("topic"),

                        api_key=api_key,

                        model="openai/gpt-oss-120b"

                    )

                    result["generation_result"] = answer_result

                    if answer_result.get("status") == "generated":

                        generated_count += 1

                        # ----------------------------------
                        # GENERATE MARKING SCHEME
                        # ----------------------------------

                        if numeric_marks is None:

                            result["marking_scheme_result"] = {
                                "status": "skipped",
                                "marking_scheme": (
                                    "Marking scheme generation skipped "
                                    "because the question marks could "
                                    "not be identified."
                                )
                            }

                        else:

                            try:

                                scheme_result = generate_marking_scheme(

                                    question=question_text,

                                    model_answer=answer_result.get(
                                        "answer", ""
                                    ),

                                    retrieved_chunks=retrieved_chunks,

                                    marks=numeric_marks,

                                    syllabus_topic=mapping.get("topic"),

                                    api_key=api_key,

                                    model="openai/gpt-oss-120b"

                                )

                                result["marking_scheme_result"] = (
                                    scheme_result
                                )

                                if scheme_result.get("status") == "generated":

                                    marking_scheme_count += 1

                                    # ----------------------------------
                                    # VALIDATE MARK ALLOCATION
                                    # ----------------------------------

                                    validation = validate_marking_scheme(

                                        scheme_result.get(
                                            "marking_scheme", ""
                                        ),

                                        numeric_marks

                                    )

                                    result[
                                        "marking_scheme_validation"
                                    ] = validation

                                    if validation.get("valid"):

                                        validation_pass_count += 1

                                    else:

                                        validation_fail_count += 1

                                else:

                                    marking_scheme_errors += 1

                            except Exception as error:

                                result["marking_scheme_result"] = {
                                    "status": "error",
                                    "marking_scheme": (
                                        "Marking scheme generation failed."
                                    ),
                                    "error": str(error)
                                }

                                marking_scheme_errors += 1

                    elif answer_result.get("status") == "error":

                        generation_errors += 1

                    # If answer generation returned insufficient_context,
                    # do not generate a marking scheme without an answer.
                    elif answer_result.get("status") == "insufficient_context":

                        result["marking_scheme_result"] = {
                            "status": "skipped",
                            "marking_scheme": (
                                "Marking scheme generation skipped "
                                "because sufficient academic context "
                                "was not available."
                            )
                        }

                    else:

                        result["marking_scheme_result"] = {
                            "status": "skipped",
                            "marking_scheme": (
                                "Marking scheme generation skipped."
                            )
                        }

                except Exception as error:

                    result["generation_result"] = {
                        "status": "error",
                        "answer": "Answer generation failed.",
                        "sources": [],
                        "error": str(error),
                        "usage": None
                    }

                    result["marking_scheme_result"] = {
                        "status": "skipped",
                        "marking_scheme": (
                            "Marking scheme generation skipped "
                            "because model answer generation failed."
                        )
                    }

                    generation_errors += 1

            generation_progress.progress(
                generation_index / total_items,
                text=(
                    f"Processed {generation_index} "
                    f"of {total_items} question items"
                )
            )

        generation_status.update(
            label="Model answer and marking scheme generation completed.",
            state="complete"
        )

    # ==================================================
    # DISPLAY RETRIEVED CONTENT
    # ==================================================

    st.divider()

    st.header("9. Textbook Content Retrieval")

    for index, result in enumerate(
        all_results,
        start=1
    ):

        item = result["item"]

        label = result["label"]

        mapping = item.get(
            "syllabus_mapping"
        ) or {}

        if not isinstance(mapping, dict):
            mapping = {}

        with st.expander(
            f"{index}. {label}",
            expanded=False
        ):

            st.write(
                item.get("question_text")
                or "Question text was not extracted."
            )

            st.caption(
                f"Marks: {item.get('marks', '-')}"
            )

            st.markdown("**Syllabus Mapping**")

            st.write(
                mapping.get(
                    "module_title",
                    "Module not identified"
                )
            )

            st.write(
                f"Matched Topic: {mapping.get('topic', 'Not identified')}"
            )

            # TEXTBOOK PASSAGES

            st.markdown("**Prescribed Textbook Passages**")

            textbook_results = result["textbook_results"]

            if textbook_results:

                for passage_index, passage in enumerate(
                    textbook_results,
                    start=1
                ):

                    st.markdown(
                        f"**Passage {passage_index}**"
                    )

                    st.write(
                        passage.get("text", "")
                    )

                    col1, col2, col3 = st.columns(3)

                    col1.caption(
                        f"Source: {passage.get('source', passage.get('source_filename', 'Unknown'))}"
                    )

                    col2.caption(
                        f"Page: {passage.get('page_number', '-')}"
                    )

                    col3.caption(
                        f"Similarity: {passage.get('relevance_score', 0):.4f}"
                    )

            else:

                st.info(
                    "No relevant textbook passages found."
                )

            # REFERENCE PASSAGES

            if reference_chunks:

                st.markdown("**Reference Material Passages**")

                reference_results = result["reference_results"]

                if reference_results:

                    for passage_index, passage in enumerate(
                        reference_results,
                        start=1
                    ):

                        st.markdown(
                            f"**Reference Passage {passage_index}**"
                        )

                        st.write(
                            passage.get("text", "")
                        )

                        col1, col2, col3 = st.columns(3)

                        col1.caption(
                            f"Source: {passage.get('source', passage.get('source_filename', 'Unknown'))}"
                        )

                        col2.caption(
                            f"Page: {passage.get('page_number', '-')}"
                        )

                        col3.caption(
                            f"Similarity: {passage.get('relevance_score', 0):.4f}"
                        )

                else:

                    st.info(
                        "No relevant reference passages found."
                    )

            for error_message in result["errors"]:

                st.warning(error_message)

    # ==================================================
    # DISPLAY MODEL ANSWERS
    # ==================================================

    st.divider()

    st.header("10. AI-Generated Model Answers")

    for index, result in enumerate(
        all_results,
        start=1
    ):

        item = result["item"]

        generation_result = result.get(
            "generation_result"
        )

        with st.expander(
            f"{index}. {result['label']}",
            expanded=False
        ):

            st.write(
                item.get("question_text")
                or "Question text was not extracted."
            )

            st.caption(
                f"Marks: {item.get('marks', '-')}"
            )

            if not generation_result:

                st.info("No model answer was generated.")

            elif generation_result.get("status") == "generated":

                st.markdown(
                    generation_result.get("answer", "")
                )

                sources = generation_result.get(
                    "sources", []
                )

                if sources:

                    with st.expander(
                        "Answer Sources",
                        expanded=False
                    ):

                        for source in sources:

                            st.write(
                                f"**[{source.get('source_id', 'S?')}]** "
                                f"{source.get('filename', 'Unknown source')} "
                                f"— Page {source.get('page_number', '-')}"
                            )

                usage = generation_result.get("usage")

                if usage:

                    st.caption(
                        f"Token usage: "
                        f"{usage.get('total_tokens', 'N/A')} total"
                    )

            else:

                st.warning(
                    generation_result.get(
                        "answer",
                        "Answer generation was not completed."
                    )
                )

                if generation_result.get("error"):

                    st.caption(
                        f"Error: {generation_result['error']}"
                    )

    # ==================================================
    # DISPLAY EVALUATION SCHEMAS
    # ==================================================

    st.divider()

    st.header("11. AI-Generated Evaluation Schemas")

    st.caption(
        "These marking schemes are intended for faculty use "
        "when preparing evaluation guidelines. They are not "
        "used to evaluate individual student answer papers."
    )

    for index, result in enumerate(
        all_results,
        start=1
    ):

        item = result["item"]

        scheme_result = result.get(
            "marking_scheme_result"
        )

        validation = result.get(
            "marking_scheme_validation"
        )

        with st.expander(
            f"{index}. {result['label']}",
            expanded=False
        ):

            st.write(
                item.get("question_text")
                or "Question text was not extracted."
            )

            st.caption(
                f"Question Marks: {item.get('marks', '-')}"
            )

            if not scheme_result:

                st.info(
                    "No evaluation schema was generated."
                )

                continue

            scheme_status = scheme_result.get("status")

            if scheme_status == "generated":

                st.markdown(
                    scheme_result.get("marking_scheme", "")
                )

                st.divider()

                st.markdown("**Mark Allocation Validation**")

                if validation:

                    if validation.get("valid"):

                        st.success(
                            validation.get(
                                "message",
                                "Mark allocation is valid."
                            )
                        )

                    else:

                        st.error(
                            validation.get(
                                "message",
                                "Mark allocation requires review."
                            )
                        )

                    col1, col2 = st.columns(2)

                    col1.metric(
                        "Allocated Marks",
                        validation.get("allocated_marks", 0)
                    )

                    col2.metric(
                        "Expected Marks",
                        validation.get("expected_marks", 0)
                    )

                else:

                    st.warning(
                        "Mark allocation validation was not completed."
                    )

                sources = scheme_result.get("sources", [])

                if sources:

                    st.markdown("**Marking Scheme Sources**")

                    for source in sources:

                        st.write(
                            f"**[{source.get('source_id', 'S?')}]** "
                            f"{source.get('filename', 'Unknown source')} "
                            f"— Page {source.get('page_number', '-')}"
                        )

            elif scheme_status == "skipped":

                st.info(
                    scheme_result.get(
                        "marking_scheme",
                        "Marking scheme generation skipped."
                    )
                )

            else:

                st.error(
                    scheme_result.get(
                        "marking_scheme",
                        "Marking scheme generation failed."
                    )
                )

                if scheme_result.get("error"):

                    st.caption(
                        f"Error: {scheme_result['error']}"
                    )

    # ==================================================
    # FINAL SUMMARY
    # ==================================================

    st.divider()

    st.header("12. Processing Summary")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Questions Processed",
        len(all_results)
    )

    col2.metric(
        "Textbook Passages Retrieved",
        total_textbook_passages
    )

    col3.metric(
        "Reference Passages Retrieved",
        total_reference_passages
    )

    st.subheader("Model Answer Summary")

    col1, col2 = st.columns(2)

    col1.metric(
        "Model Answers Generated",
        generated_count
    )

    col2.metric(
        "Generation Errors",
        generation_errors
    )

    st.subheader("Evaluation Schema Summary")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Marking Schemes Generated",
        marking_scheme_count
    )

    col2.metric(
        "Mark Validations Passed",
        validation_pass_count
    )

    col3.metric(
        "Mark Validations Requiring Review",
        validation_fail_count
    )

    if marking_scheme_errors:

        st.warning(
            f"{marking_scheme_errors} marking scheme(s) "
            "could not be generated."
        )

    if retrieval_errors:

        st.warning(
            f"Retrieval completed with {retrieval_errors} issue(s)."
        )

    if (
        generated_count == len(all_results)
        and marking_scheme_count == len(all_results)
        and validation_fail_count == 0
    ):

        st.success(
            "All model answers and evaluation schemas were generated, "
            "and all mark allocations passed validation."
        )

    else:

        st.info(
            "Processing completed. Review the individual questions "
            "for any missing answers, marking schemes or validation issues."
        )


# ==================================================
# APPLICATION HEADER
# ==================================================

st.title(
    "Agentic AI Evaluation Schema & Solution Generator"
)

st.caption(
    "Dayananda Sagar College of Engineering | "
    "Information Science Engineering"
)

st.info(
    "Upload a question paper, syllabus and textbook "
    "to generate faculty-ready evaluation schemas "
    "and model solutions."
)


# ==================================================
# 1. DOCUMENT UPLOAD
# ==================================================

st.header("1. Upload Academic Documents")

question_paper = st.file_uploader(
    "Question Paper (PDF or DOCX)",
    type=["pdf", "docx"],
    key="question_paper"
)

syllabus = st.file_uploader(
    "Syllabus (PDF or DOCX)",
    type=["pdf", "docx"],
    key="syllabus"
)

textbook = st.file_uploader(
    "Prescribed Textbook (PDF or DOCX)",
    type=["pdf", "docx"],
    key="textbook"
)

references = st.file_uploader(
    "Reference Materials (Optional)",
    type=["pdf", "docx"],
    accept_multiple_files=True,
    key="references"
)


# ==================================================
# 2. DOCUMENT STATUS
# ==================================================

st.divider()

st.header("2. Document Status")

documents = {
    "Question Paper": question_paper,
    "Syllabus": syllabus,
    "Textbook": textbook
}

for name, document in documents.items():

    if document is not None:

        st.success(
            f"{name}: {document.name}"
        )

    else:

        st.warning(
            f"{name}: Not uploaded"
        )

st.write(
    f"Reference documents uploaded: {len(references)}"
)


# ==================================================
# 3. DOCUMENT PROCESSING
# ==================================================

st.divider()

st.header("3. Generate Evaluation Schema")

st.write(
    "Upload the required academic documents and click "
    "Process Documents to begin document extraction, "
    "question paper analysis and syllabus mapping."
)


if st.button(
    "Process Documents",
    type="primary"
):

    # ----------------------------------------------
    # VALIDATE UPLOADS
    # ----------------------------------------------

    if not all([
        question_paper,
        syllabus,
        textbook
    ]):

        st.error(
            "Please upload the question paper, syllabus "
            "and textbook before proceeding."
        )

    else:

        uploaded_documents = {
            "Question Paper": question_paper,
            "Syllabus": syllabus,
            "Textbook": textbook
        }

        uploaded_documents.update({
            f"Reference {i + 1}": document
            for i, document in enumerate(references)
        })

        extracted_questions = []
        extracted_modules = []

        textbook_chunks = []
        reference_chunks = []

        # ==========================================
        # PROCESS EACH DOCUMENT
        # ==========================================

        for role, uploaded_file in uploaded_documents.items():

            try:

                st.divider()

                st.subheader(
                    f"Processing: {role}"
                )

                result, full_text = process_uploaded_document(
                    uploaded_file
                )

                total_pages = len(result["pages"])

                total_characters = sum(
                    len(page["text"])
                    for page in result["pages"]
                )

                st.success(
                    f"Successfully processed {uploaded_file.name}"
                )

                col1, col2 = st.columns(2)

                col1.metric(
                    "Pages / Sections",
                    total_pages
                )

                col2.metric(
                    "Extracted Characters",
                    total_characters
                )

                # ----------------------------------
                # EXTRACTED CONTENT PREVIEW
                # ----------------------------------

                if role in (
                    "Question Paper",
                    "Syllabus"
                ):

                    with st.expander(
                        f"View Extracted Content: {uploaded_file.name}",
                        expanded=(role == "Question Paper")
                    ):

                        preview_pages = result["pages"][:10]

                        for page in preview_pages:

                            label = (
                                f"Page {page['page_number']}"
                                if page["page_number"] is not None
                                else "Extracted Document Text"
                            )

                            st.markdown(
                                f"**{label}**"
                            )

                            st.text(
                                page["text"][:3000]
                                or "No text found."
                            )

                        if len(result["pages"]) > 10:

                            st.caption(
                                f"Showing the first 10 pages of "
                                f"{len(result['pages'])}. The complete "
                                "document is still processed."
                            )

                else:

                    st.caption(
                        "Full extracted content is not displayed "
                        "to avoid slowing down large documents. "
                        "The complete document is processed below."
                    )

                # ==================================
                # QUESTION PAPER ANALYSIS
                # ==================================

                if role == "Question Paper":

                    st.divider()

                    st.header(
                        "4. Question Paper Analysis"
                    )

                    questions = extract_questions(
                        full_text
                    )

                    extracted_questions = questions

                    if questions:

                        total_marks = calculate_total_marks(
                            questions
                        )

                        total_questions = len(questions)

                        total_subquestions = sum(
                            len(q.get("subquestions", []))
                            for q in questions
                        )

                        or_count = sum(
                            1 for q in questions
                            if q.get("is_or_alternative", False)
                        )

                        col1, col2, col3 = st.columns(3)

                        col1.metric(
                            "Questions Extracted",
                            total_questions
                        )

                        col2.metric(
                            "Total Identified Marks",
                            total_marks
                        )

                        col3.metric(
                            "OR Alternatives Detected",
                            or_count
                        )

                        st.caption(
                            f"Subquestions identified: {total_subquestions}"
                        )

                        question_data = []

                        for question in questions:

                            subquestions = question.get(
                                "subquestions", []
                            )

                            choice_type = question.get(
                                "choice_type",
                                "Compulsory"
                            )

                            alternative_group = (
                                question.get("alternative_group") or "-"
                            )

                            if subquestions:

                                for subquestion in subquestions:

                                    question_data.append({

                                        "Question Number": (
                                            f"Q{question['question_number']}"
                                        ),

                                        "Subquestion": (
                                            f"({subquestion['part']})"
                                        ),

                                        "Question": subquestion.get(
                                            "question_text", ""
                                        ),

                                        "Marks": subquestion.get(
                                            "marks", "-"
                                        ),

                                        "Choice Type": choice_type,

                                        "Alternative Group": alternative_group

                                    })

                            else:

                                question_data.append({

                                    "Question Number": (
                                        f"Q{question['question_number']}"
                                    ),

                                    "Subquestion": "-",

                                    "Question": question.get(
                                        "question_text", ""
                                    ),

                                    "Marks": question.get(
                                        "marks", "-"
                                    ),

                                    "Choice Type": choice_type,

                                    "Alternative Group": alternative_group

                                })

                        st.dataframe(
                            question_data,
                            width="stretch",
                            hide_index=True
                        )

                        st.success(
                            "Question paper parsing completed successfully!"
                        )

                    else:

                        st.warning(
                            "No questions could be identified. "
                            "Please check the document format."
                        )

                # ==================================
                # SYLLABUS ANALYSIS
                # ==================================

                elif role == "Syllabus":

                    st.divider()

                    st.header(
                        "5. Syllabus Analysis"
                    )

                    syllabus_details = extract_syllabus_details(
                        full_text
                    )

                    modules = syllabus_details.get(
                        "modules", []
                    )

                    extracted_modules = modules

                    lab_experiments = syllabus_details.get(
                        "lab_experiments", []
                    )

                    mini_projects = syllabus_details.get(
                        "mini_projects", []
                    )

                    total_modules = calculate_total_units(
                        modules
                    )

                    total_topics = calculate_total_topics(
                        modules
                    )

                    total_labs = calculate_total_lab_experiments(
                        lab_experiments
                    )

                    total_projects = calculate_total_mini_projects(
                        mini_projects
                    )

                    st.subheader(
                        "Syllabus Overview"
                    )

                    col1, col2, col3, col4 = st.columns(4)

                    col1.metric(
                        "Theory Modules",
                        total_modules
                    )

                    col2.metric(
                        "Theory Topics",
                        total_topics
                    )

                    col3.metric(
                        "Lab Experiments",
                        total_labs
                    )

                    col4.metric(
                        "Mini Projects",
                        total_projects
                    )

                    st.divider()

                    st.subheader(
                        "A. Theory Syllabus"
                    )

                    if modules:

                        for module in modules:

                            module_number = module.get(
                                "module_number",
                                module.get("unit_number", "")
                            )

                            module_title = module.get(
                                "module_title",
                                module.get("unit_title", "")
                            )

                            topics = module.get(
                                "topics", []
                            )

                            hours = module.get(
                                "hours", "-"
                            )

                            with st.expander(
                                f"Module {module_number}: "
                                f"{module_title} ({hours} Hours)"
                            ):

                                if topics:

                                    for index, topic in enumerate(
                                        topics,
                                        start=1
                                    ):

                                        st.write(
                                            f"{index}. {topic}"
                                        )

                                else:

                                    st.warning(
                                        "No topics detected."
                                    )

                    else:

                        st.warning(
                            "No theory modules could be identified."
                        )

                    st.divider()

                    st.subheader(
                        "B. Lab Experiments"
                    )

                    if lab_experiments:

                        for experiment in lab_experiments:

                            st.write(
                                f"**Experiment {experiment['number']}:** "
                                f"{experiment['description']}"
                            )

                    else:

                        st.warning(
                            "No lab experiments could be identified."
                        )

                    st.divider()

                    st.subheader(
                        "C. Mini Project Topics"
                    )

                    if mini_projects:

                        for project in mini_projects:

                            st.write(
                                f"**{project['number']}.** "
                                f"{project['description']}"
                            )

                    else:

                        st.warning(
                            "No mini-project topics could be identified."
                        )

                    if (
                        total_modules == 5
                        and total_labs == 5
                        and total_projects == 5
                    ):

                        st.success(
                            "Syllabus extraction completed."
                        )

                    else:

                        st.info(
                            "Please verify the extracted syllabus "
                            "against the original document."
                        )

                # ==================================
                # TEXTBOOK PROCESSING
                # ==================================

                elif role == "Textbook":

                    st.divider()

                    st.subheader(
                        "Textbook Chunking"
                    )

                    textbook_chunks = chunk_document(
                        result,
                        chunk_size=250,
                        overlap=40
                    )

                    st.success(
                        f"{len(textbook_chunks)} textbook chunks created."
                    )

                    col1, col2 = st.columns(2)

                    col1.metric(
                        "Textbook Pages",
                        total_pages
                    )

                    col2.metric(
                        "Textbook Chunks",
                        len(textbook_chunks)
                    )

                # ==================================
                # REFERENCE PROCESSING
                # ==================================

                elif role.startswith("Reference"):

                    reference_document_chunks = chunk_document(
                        result,
                        chunk_size=250,
                        overlap=40
                    )

                    reference_chunks.extend(
                        reference_document_chunks
                    )

                    st.success(
                        f"{role}: "
                        f"{len(reference_document_chunks)} chunks created."
                    )

            except Exception as error:

                st.error(
                    f"Could not process {uploaded_file.name}: {error}"
                )

        # ==========================================
        # QUESTION-TO-SYLLABUS MAPPING
        # ==========================================

        st.divider()

        st.header(
            "6. Question-to-Syllabus Mapping"
        )

        mapped_questions = []

        if extracted_questions and extracted_modules:

            try:

                mapped_questions = map_questions_to_syllabus(
                    extracted_questions,
                    extracted_modules
                )

                mapped_questions = detect_out_of_syllabus_questions(
                    mapped_questions
                )

                mapping_data = prepare_mapping_rows(
                    mapped_questions
                )

                display_mapping_analysis(
                    mapping_data
                )

            except Exception as error:

                st.error(
                    f"Question-to-syllabus mapping failed: {error}"
                )

        else:

            st.warning(
                "Mapping could not be performed. "
                "Please ensure that both the question paper "
                "and syllabus were processed successfully."
            )

        # ==========================================
        # RETRIEVAL + GENERATION
        # ==========================================

        st.divider()

        st.header(
            "7. Textbook Retrieval and AI Generation"
        )

        if mapped_questions:

            try:

                display_retrieval_results(
                    mapped_questions=mapped_questions,
                    textbook_chunks=textbook_chunks,
                    reference_chunks=reference_chunks
                )

            except Exception as error:

                st.error(
                    f"Retrieval and generation failed: {error}"
                )

        else:

            st.warning(
                "Retrieval could not be performed because "
                "there are no mapped questions."
            )


# ==================================================
# END OF APPLICATION
# ==================================================
