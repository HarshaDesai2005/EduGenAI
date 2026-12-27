
from ingestion.question_parser import (
    extract_questions,
    calculate_total_marks
)


def test_question_extraction():

    text = """
    Q1. Explain cloud computing. (5 marks)

    Q2. Explain service models. (10 marks)

    Q3. Differentiate IaaS and PaaS. (5 marks)
    """

    questions = extract_questions(text)

    assert len(questions) == 3

    assert questions[0]["marks"] == 5
    assert questions[1]["marks"] == 10
    assert questions[2]["marks"] == 5

    assert calculate_total_marks(questions) == 20


def test_different_question_formats():

    text = """
    Question 1. Explain networking. (5 marks)

    Q2) Explain databases. [10 marks]

    3. Explain operating systems. 5 marks
    """

    questions = extract_questions(text)

    assert len(questions) == 3

    assert [q["question_number"] for q in questions] == [1, 2, 3]

    assert calculate_total_marks(questions) == 20


def test_decimal_marks():

    text = """
    Q1. Explain the concept. (2.5 marks)
    Q2. Explain the application. (5 marks)
    """

    questions = extract_questions(text)

    assert len(questions) == 2
    assert questions[0]["marks"] == 2.5
    assert calculate_total_marks(questions) == 7.5


def test_question_without_marks():

    text = """
    Q1. Explain cloud computing.
    Q2. Explain virtualization. (5 marks)
    """

    questions = extract_questions(text)

    assert len(questions) == 2
    assert questions[0]["marks"] is None
    assert questions[1]["marks"] == 5

    assert calculate_total_marks(questions) == 5


def test_empty_input():

    assert extract_questions("") == []
    assert extract_questions("   ") == []


def test_subquestions_remain_with_parent():

    text = """
    Q1. Explain the following:
    (a) Cloud computing.
    (b) Virtualization.
    (c) Containerization.
    (10 marks)

    Q2. Explain networking. (5 marks)
    """

    questions = extract_questions(text)

    assert len(questions) == 2

    assert "(a)" in questions[0]["question_text"]
    assert "(b)" in questions[0]["question_text"]
    assert "(c)" in questions[0]["question_text"]

    assert questions[0]["marks"] == 10
    assert questions[1]["marks"] == 5


def test_dsce_question_paper_format():

    text = """
    Q. No

    1   a) Explain virtualization and its features.
        5

        b) Explain development and testing environments.
        5

    2   a) Compare public, private and hybrid cloud.
        5

        b) Explain cloud architecture.
        5

    3   a) Explain cloud computing economics.
        10

    (OR)

    4   a) Explain virtualization technologies.
        10
    """

    questions = extract_questions(text)

    assert len(questions) == 4

    assert questions[0]["question_number"] == 1
    assert len(questions[0]["subquestions"]) == 2
    assert questions[0]["marks"] == 10

    assert questions[1]["question_number"] == 2
    assert questions[1]["marks"] == 10

    assert questions[2]["question_number"] == 3
    assert questions[2]["marks"] == 10

    assert questions[3]["question_number"] == 4
    assert questions[3]["marks"] == 10

    assert calculate_total_marks(questions) == 40



def test_dsce_repeated_and_standalone_subparts():

    text = """
    1   a) Explain virtualization.
        5

        b) Explain cloud platforms.
        5

    2   a) Explain cloud deployment.
        10
    """

    questions = extract_questions(text)

    assert len(questions) == 2

    assert len(questions[0]["subquestions"]) == 2

    assert questions[0]["subquestions"][0]["part"] == "a"
    assert questions[0]["subquestions"][1]["part"] == "b"

    assert questions[0]["marks"] == 10
    assert questions[1]["marks"] == 10

    assert calculate_total_marks(questions) == 20



def test_dsce_question_choice_structure():

    text = """
    Answer five full questions; questions 1 and 2 are compulsory.

    1
    a) Explain virtualization.
    5
    b) Explain cloud models.
    5

    2
    a) Explain cloud architecture.
    5
    b) Explain resource pooling.
    5

    3
    a) Explain cloud economics.
    10

    (OR)

    4
    a) Explain virtualization technologies.
    10

    5
    a) Explain cloud security.
    10

    (OR)

    6
    a) Explain cloud challenges.
    10

    7
    a) Explain hypervisors.
    10

    (OR)

    8
    a) Explain hybrid cloud.
    10
    """

    questions = extract_questions(text)

    assert len(questions) == 8

    assert questions[0]["choice_type"] == "compulsory"
    assert questions[1]["choice_type"] == "compulsory"

    assert questions[2]["alternative_group"] == "OR-1"
    assert questions[3]["alternative_group"] == "OR-1"

    assert questions[4]["alternative_group"] == "OR-2"
    assert questions[5]["alternative_group"] == "OR-2"

    assert questions[6]["alternative_group"] == "OR-3"
    assert questions[7]["alternative_group"] == "OR-3"


def test_dsce_maximum_examination_marks():

    text = """
    Answer five full questions; questions 1 and 2 are compulsory.

    1
    a) Question one part a.
    5
    b) Question one part b.
    5

    2
    a) Question two part a.
    5
    b) Question two part b.
    5

    3
    a) Question three.
    10

    (OR)

    4
    a) Question four.
    10

    5
    a) Question five.
    10

    (OR)

    6
    a) Question six.
    10

    7
    a) Question seven.
    10

    (OR)

    8
    a) Question eight.
    10
    """

    questions = extract_questions(text)

    assert calculate_total_marks(questions) == 50
