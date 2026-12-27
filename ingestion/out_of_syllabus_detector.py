
# --------------------------------------------------
# OUT-OF-SYLLABUS DETECTION
# --------------------------------------------------

def classify_mapping(mapping):
    """
    Classify a question based on its syllabus mapping.
    """

    status = mapping.get("status", "Unmapped")

    if status == "Mapped":

        return "Within Syllabus"

    elif status == "Needs Review":

        return "Needs Review"

    else:

        return "Potentially Out of Syllabus"


# --------------------------------------------------
# CLASSIFY ALL QUESTIONS AND SUBQUESTIONS
# --------------------------------------------------

def detect_out_of_syllabus_questions(mapped_questions):
    """
    Add syllabus scope classification to every question
    and its individual subquestions.
    """

    results = []

    for question in mapped_questions:

        question_result = question.copy()

        subquestions = question.get("subquestions", [])

        if subquestions:

            updated_subquestions = []

            subquestion_statuses = []

            for subquestion in subquestions:

                subquestion_result = subquestion.copy()

                mapping = subquestion.get(
                    "syllabus_mapping",
                    {}
                )

                scope_status = classify_mapping(mapping)

                subquestion_result["scope_status"] = scope_status

                updated_subquestions.append(subquestion_result)

                subquestion_statuses.append(scope_status)

            question_result["subquestions"] = updated_subquestions

            # Determine overall question status

            if all(
                status == "Within Syllabus"
                for status in subquestion_statuses
            ):

                question_result["scope_status"] = "Within Syllabus"

            elif all(
                status == "Potentially Out of Syllabus"
                for status in subquestion_statuses
            ):

                question_result["scope_status"] = (
                    "Potentially Out of Syllabus"
                )

            else:

                question_result["scope_status"] = "Needs Review"

        else:

            mapping = question.get(
                "syllabus_mapping",
                {}
            )

            question_result["scope_status"] = classify_mapping(
                mapping
            )

        results.append(question_result)

    return results
