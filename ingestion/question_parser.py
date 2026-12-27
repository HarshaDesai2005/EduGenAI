
import re


# ==================================================
# REGULAR EXPRESSIONS
# ==================================================

NUMBERED_HEADING = re.compile(
    r"^[ \t]*(?:Q(?:uestion)?[ \t]*\.?[ \t]*)?"
    r"(?P<number>\d{1,2})"
    r"(?:"
    r"[ \t]+(?P<numbered_part>[a-h])[ \t]*[.)]"
    r"|"
    r"[ \t]*[.)\-:]"
    r")",
    re.IGNORECASE | re.MULTILINE
)

SUBPART_HEADING = re.compile(
    r"^[ \t]*\(?([a-h])\)[ \t]+",
    re.IGNORECASE | re.MULTILINE
)

MARKS_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?)\s*marks?\b",
    re.IGNORECASE
)


# ==================================================
# MARKS EXTRACTION
# ==================================================

def extract_marks(text):
    """
    Extract explicitly labelled or standalone numeric marks.
    """

    explicit = MARKS_PATTERN.search(text)

    if explicit:
        return float(explicit.group(1))

    standalone = re.findall(
        r"(?m)^[ \t]*(\d+(?:\.\d+)?)[ \t]*$",
        text
    )

    if standalone:
        return float(standalone[-1])

    return None


# ==================================================
# QUESTION TEXT CLEANING
# ==================================================

def clean_question_text(text):
    """
    Remove question headings and marks from question text.
    """

    text = re.sub(
        r"^[ \t]*(?:Q(?:uestion)?[ \t]*\.?[ \t]*)?"
        r"\d{1,2}(?:[ \t]+[a-h])?[ \t]*[.)\-:]",
        "",
        text,
        count=1,
        flags=re.IGNORECASE
    )

    text = re.sub(
        r"(?m)^[ \t]*\(?[a-h]\)[ \t]+",
        "",
        text,
        flags=re.IGNORECASE
    )

    text = MARKS_PATTERN.sub("", text)

    text = re.sub(
        r"\(\s*\)|\[\s*\]",
        "",
        text
    )

    text = re.sub(
        r"(?m)^[ \t]*\d+(?:\.\d+)?[ \t]*$",
        "",
        text
    )

    return text.strip()


# ==================================================
# DSCE QUESTION CHOICE STRUCTURE
# ==================================================

def apply_question_choice_structure(questions):
    """
    Apply the confirmed DSCE examination structure.

    Q1 and Q2: Compulsory

    Q3 OR Q4
    Q5 OR Q6
    Q7 OR Q8

    The second question in each pair is marked
    as an OR alternative for display purposes.
    """

    alternative_pairs = {
        "OR-1": (3, 4),
        "OR-2": (5, 6),
        "OR-3": (7, 8)
    }

    question_to_group = {}

    for group, pair in alternative_pairs.items():

        for question_number in pair:
            question_to_group[question_number] = group

    for question in questions:

        number = question["question_number"]

        if number in question_to_group:

            group = question_to_group[number]

            question["choice_type"] = "alternative"

            question["alternative_group"] = group

            question["is_or_alternative"] = (
                number in (4, 6, 8)
            )

        else:

            question["choice_type"] = "compulsory"

            question["alternative_group"] = None

            question["is_or_alternative"] = False

    return questions


# ==================================================
# DSCE QUESTION PAPER EXTRACTION
# ==================================================

def extract_dsce_questions(text):
    """
    Extract questions from DSCE-style question papers.

    Supports:
    - Standalone question numbers.
    - Subquestions (a), (b), etc.
    - Marks printed separately after questions.
    - OR alternatives.
    """

    lines = text.splitlines()

    start_index = None

    # Ignore the question-outcome mapping table.
    # Start only after examination instructions.

    for i, line in enumerate(lines):

        if "answer five full questions" in line.lower():

            start_index = i + 1
            break

    if start_index is None:
        return []

    questions = []

    current_question = None

    current_subquestion = None

    pending_marks = []

    next_is_alternative = False

    def save_question():

        nonlocal current_question
        nonlocal current_subquestion
        nonlocal pending_marks

        if current_question is None:
            return

        subquestions = current_question["subquestions"]

        # Assign separately printed marks.

        for index, sub in enumerate(subquestions):

            if index < len(pending_marks):

                sub["marks"] = pending_marks[index]

            elif sub["marks"] is None:

                sub["marks"] = extract_marks(
                    sub["question_text"]
                )

        identified_marks = [
            sub["marks"]
            for sub in subquestions
            if sub["marks"] is not None
        ]

        if subquestions:

            current_question["marks"] = (
                sum(identified_marks)
                if identified_marks
                else None
            )

            current_question["question_text"] = "\n".join(
                f"({sub['part']}) {sub['question_text']}"
                for sub in subquestions
            )

        questions.append(current_question)

        current_question = None

        current_subquestion = None

        pending_marks = []

    for line in lines[start_index:]:

        stripped = line.strip()

        if not stripped:
            continue

        # ------------------------------------------
        # DETECT OR
        # ------------------------------------------

        if re.fullmatch(
            r"\(?\s*OR\s*\)?",
            stripped,
            re.IGNORECASE
        ):

            save_question()

            next_is_alternative = True

            continue

        # ------------------------------------------
        # DETECT STANDALONE NUMBERS
        # ------------------------------------------

        number_match = re.fullmatch(
            r"(\d{1,2})",
            stripped
        )

        if number_match:

            number = float(number_match.group(1))

            if current_question is not None:

                sub_count = len(
                    current_question["subquestions"]
                )

                expected_marks = (
                    sub_count
                    if sub_count > 0
                    else (
                        1
                        if current_question["question_text"].strip()
                        else 0
                    )
                )

                # A number following an unfinished
                # question/subquestion is treated as marks.

                if (
                    expected_marks > 0
                    and len(pending_marks) < expected_marks
                ):

                    pending_marks.append(number)

                    continue

            # Otherwise, start a new question.

            save_question()

            current_question = {

                "question_number": int(number),

                "question_text": "",

                "marks": None,

                "subquestions": [],

                "is_or_alternative": next_is_alternative

            }

            next_is_alternative = False

            continue

        # ------------------------------------------
        # DETECT SUBQUESTIONS
        # ------------------------------------------

        part_match = re.match(
            r"^\(?([a-h])\)\s*(.*)$",
            stripped,
            re.IGNORECASE
        )

        if part_match and current_question is not None:

            current_subquestion = {

                "part": part_match.group(1).lower(),

                "question_text": part_match.group(2).strip(),

                "marks": None

            }

            current_question["subquestions"].append(
                current_subquestion
            )

            continue

        # ------------------------------------------
        # DETECT INLINE MARKS
        # ------------------------------------------

        if current_question is not None:

            inline_marks = MARKS_PATTERN.search(stripped)

            if inline_marks:

                pending_marks.append(
                    float(inline_marks.group(1))
                )

                stripped = MARKS_PATTERN.sub(
                    "",
                    stripped
                ).strip()

        if not stripped:
            continue

        # ------------------------------------------
        # APPEND CONTINUATION TEXT
        # ------------------------------------------

        if current_subquestion is not None:

            current_subquestion["question_text"] += (
                " " + stripped
            )

        elif current_question is not None:

            current_question["question_text"] += (
                " " + stripped
            )

    # Save the final question.

    save_question()

    return questions


# ==================================================
# GENERIC QUESTION EXTRACTION
# ==================================================

def extract_questions(text):
    """
    Extract top-level questions and subquestions.

    Supports:

    Q1. Question
    Question 1. Question
    1. Question
    1 a) Question
    (a) Question
    b) Question
    """

    if not text or not text.strip():
        return []

    # Use the DSCE-specific parser when the
    # examination instructions identify this format.

    if "answer five full questions" in text.lower():

        questions = extract_dsce_questions(text)

        return apply_question_choice_structure(questions)

    matches = list(
        NUMBERED_HEADING.finditer(text)
    )

    questions = []

    current_question = None

    for index, match in enumerate(matches):

        start = match.start()

        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(text)
        )

        section = text[start:end].strip()

        number = int(match.group("number"))

        part = match.group("numbered_part")

        # ------------------------------------------
        # START NEW PARENT QUESTION
        # ------------------------------------------

        if (
            current_question is None
            or current_question["question_number"] != number
        ):

            current_question = {

                "question_number": number,

                "question_text": "",

                "marks": None,

                "subquestions": []

            }

            questions.append(current_question)

        sub_matches = list(
            SUBPART_HEADING.finditer(section)
        )

        # ------------------------------------------
        # NUMBERED SUBQUESTION: 1 a)
        # ------------------------------------------

        if part:

            part_matches = [
                m for m in sub_matches
                if m.start() > 0
            ]

            first_end = (
                part_matches[0].start()
                if part_matches
                else len(section)
            )

            first_text = section[
                match.end() - start:first_end
            ].strip()

            first_marks = extract_marks(first_text)

            current_question["subquestions"].append({

                "part": part.lower(),

                "question_text": clean_question_text(
                    first_text
                ),

                "marks": first_marks

            })

            for sub_index, sub_match in enumerate(part_matches):

                sub_start = sub_match.end()

                sub_end = (
                    part_matches[sub_index + 1].start()
                    if sub_index + 1 < len(part_matches)
                    else len(section)
                )

                sub_text = section[
                    sub_start:sub_end
                ].strip()

                sub_marks = extract_marks(sub_text)

                current_question["subquestions"].append({

                    "part": sub_match.group(1).lower(),

                    "question_text": clean_question_text(
                        sub_text
                    ),

                    "marks": sub_marks

                })

        # ------------------------------------------
        # STANDARD QUESTION WITH SUBQUESTIONS
        # ------------------------------------------

        elif sub_matches:

            first_text = section[
                match.end() - start:sub_matches[0].start()
            ].strip()

            if first_text:

                current_question["question_text"] = (
                    clean_question_text(first_text)
                )

            for sub_index, sub_match in enumerate(sub_matches):

                sub_start = sub_match.end()

                sub_end = (
                    sub_matches[sub_index + 1].start()
                    if sub_index + 1 < len(sub_matches)
                    else len(section)
                )

                sub_text = section[
                    sub_start:sub_end
                ].strip()

                sub_marks = extract_marks(sub_text)

                current_question["subquestions"].append({

                    "part": sub_match.group(1).lower(),

                    "question_text": clean_question_text(
                        sub_text
                    ),

                    "marks": sub_marks

                })

        # ------------------------------------------
        # STANDARD QUESTION WITHOUT SUBQUESTIONS
        # ------------------------------------------

        else:

            question_text = section[
                match.end() - start:
            ].strip()

            marks = extract_marks(question_text)

            current_question["question_text"] = (
                clean_question_text(question_text)
            )

            current_question["marks"] = marks

        # ------------------------------------------
        # CALCULATE PARENT QUESTION MARKS
        # ------------------------------------------

        if current_question["subquestions"]:

            identified_marks = [

                sub["marks"]

                for sub in current_question["subquestions"]

                if sub["marks"] is not None

            ]

            current_question["marks"] = (
                sum(identified_marks)
                if identified_marks
                else None
            )

            current_question["question_text"] = "\n".join(

                f"({sub['part']}) {sub['question_text']}"

                if sub["part"]

                else sub["question_text"]

                for sub in current_question["subquestions"]

            )

    return questions


# ==================================================
# TOTAL EXAMINATION MARKS
# ==================================================

def calculate_total_marks(questions):
    """
    Calculate maximum attainable examination marks.

    For DSCE:

    - Count compulsory questions fully.
    - Count only one question from each OR group.
    - When alternatives have different marks,
      use the higher mark value.

    For generic question papers without choice
    classification, sum all identified question marks.
    """

    compulsory_marks = 0

    alternative_groups = {}

    has_choice_structure = any(
        question.get("choice_type") is not None
        for question in questions
    )

    # ------------------------------------------
    # GENERIC QUESTION PAPER
    # ------------------------------------------

    if not has_choice_structure:

        return sum(

            question["marks"]

            for question in questions

            if question.get("marks") is not None

        )

    # ------------------------------------------
    # DSCE QUESTION PAPER
    # ------------------------------------------

    for question in questions:

        marks = question.get("marks")

        if marks is None:
            continue

        if question.get("choice_type") == "alternative":

            group = question.get("alternative_group")

            if group not in alternative_groups:

                alternative_groups[group] = []

            alternative_groups[group].append(marks)

        else:

            compulsory_marks += marks

    alternative_marks = sum(

        max(group_marks)

        for group_marks in alternative_groups.values()

        if group_marks

    )

    return compulsory_marks + alternative_marks
