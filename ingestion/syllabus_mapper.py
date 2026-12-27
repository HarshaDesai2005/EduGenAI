
import re


# --------------------------------------------------
# TEXT PREPROCESSING
# --------------------------------------------------

STOP_WORDS = {
    "the", "is", "are", "was", "were", "a", "an",
    "and", "or", "of", "to", "in", "on", "for",
    "with", "what", "why", "how", "explain",
    "describe", "discuss", "write", "define",
    "following", "give", "list", "using",
    "can", "could", "would", "should", "will",
    "their", "they", "this", "that", "these",
    "those", "from", "into", "about", "which"
}


def tokenize(text):
    """
    Convert text into lowercase keywords.
    Remove common English stop words.
    """

    words = re.findall(r"[a-zA-Z0-9]+", text.lower())

    return {
        word for word in words
        if word not in STOP_WORDS and len(word) > 1
    }


# --------------------------------------------------
# SIMILARITY CALCULATION
# --------------------------------------------------

def calculate_similarity(question_text, topic_text):
    """
    Calculate keyword overlap between a question and a topic.
    """

    question_words = tokenize(question_text)
    topic_words = tokenize(topic_text)

    if not question_words or not topic_words:
        return 0.0

    common_words = question_words.intersection(topic_words)

    return len(common_words) / len(topic_words)


# --------------------------------------------------
# MAP ONE QUESTION TO ONE SYLLABUS TOPIC
# --------------------------------------------------

def map_question_to_syllabus(question_text, modules):
    """
    Find the most relevant syllabus topic for a question.
    """

    best_match = None
    best_score = 0.0

    question_words = tokenize(question_text)

    for module in modules:

        module_number = module.get("module_number")

        module_title = module.get(
            "module_title",
            module.get("unit_title", "")
        )

        topics = module.get("topics", [])

        for topic in topics:

            score = calculate_similarity(
                question_text,
                topic
            )

            if score > best_score:

                best_score = score

                matched_keywords = sorted(
                    question_words.intersection(tokenize(topic))
                )

                best_match = {
                    "module_number": module_number,
                    "module_title": module_title,
                    "topic": topic,
                    "confidence": round(score, 2),
                    "matched_keywords": matched_keywords
                }

    if best_match is None:

        return {
            "module_number": None,
            "module_title": None,
            "topic": None,
            "confidence": 0.0,
            "matched_keywords": [],
            "status": "Unmapped"
        }

    if best_score >= 0.3:
        best_match["status"] = "Mapped"

    else:
        best_match["status"] = "Needs Review"

    return best_match


# --------------------------------------------------
# MAP ALL QUESTIONS AND SUBQUESTIONS
# --------------------------------------------------

def map_questions_to_syllabus(questions, modules):
    """
    Map every question and its individual subquestions
    to the most relevant syllabus topic.
    """

    results = []

    for question in questions:

        question_result = question.copy()

        subquestions = question.get("subquestions", [])

        if subquestions:

            mapped_subquestions = []

            subquestion_mappings = []

            for subquestion in subquestions:

                subquestion_result = subquestion.copy()

                mapping = map_question_to_syllabus(
                    subquestion.get("question_text", ""),
                    modules
                )

                subquestion_result["syllabus_mapping"] = mapping

                mapped_subquestions.append(subquestion_result)

                subquestion_mappings.append(mapping)

            question_result["subquestions"] = mapped_subquestions

            # Overall question mapping uses its best subquestion match.

            valid_mappings = [
                mapping for mapping in subquestion_mappings
                if mapping["module_number"] is not None
            ]

            if valid_mappings:

                question_result["syllabus_mapping"] = max(
                    valid_mappings,
                    key=lambda mapping: mapping["confidence"]
                )

            else:

                question_result["syllabus_mapping"] = (
                    map_question_to_syllabus(
                        question.get("question_text", ""),
                        modules
                    )
                )

        else:

            question_result["syllabus_mapping"] = (
                map_question_to_syllabus(
                    question.get("question_text", ""),
                    modules
                )
            )

        results.append(question_result)

    return results
