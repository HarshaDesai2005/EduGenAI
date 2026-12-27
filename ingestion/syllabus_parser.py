
import re


# --------------------------------------------------
# REGULAR EXPRESSIONS
# --------------------------------------------------

MODULE_PATTERN = re.compile(
    r"^\s*(\d+)\.\s*(.*)$"
)

LAB_SECTION_PATTERN = re.compile(
    r"PART\s*A\s*:\s*LAB\s*EXPERIMENTS",
    re.IGNORECASE
)

MINI_PROJECT_PATTERN = re.compile(
    r"PART\s*B\s*:\s*MINI\s*PROJECT",
    re.IGNORECASE
)

TEXTBOOK_PATTERN = re.compile(
    r"TEXT\s*BOOKS\s*:|REFERENCE\s*BOOKS\s*:",
    re.IGNORECASE
)


# --------------------------------------------------
# TEXT CLEANING
# --------------------------------------------------

def clean_text(text):
    """Remove unnecessary spaces and formatting artifacts."""

    return re.sub(r"\s+", " ", text).strip()


# --------------------------------------------------
# TOPIC EXTRACTION
# --------------------------------------------------

def split_topics(content):
    """
    Split module content into individual topics.

    Example:
    Introduction, Cloud Computing, AWS

    Output:
    [
        Introduction,
        Cloud Computing,
        AWS
    ]
    """

    content = clean_text(content)

    if not content:
        return []

    topics = []

    for item in content.split(","):

        item = item.strip(" .;:-")

        if item and item not in topics:
            topics.append(item)

    return topics


# --------------------------------------------------
# MODULE TITLE EXTRACTION
# --------------------------------------------------

def extract_module_title_and_topics(content):
    """
    Extract module title and topics.

    Example:
    Virtualization: Introduction, Characteristics

    Title:
    Virtualization

    Topics:
    Introduction
    Characteristics
    """

    content = clean_text(content)

    if not content:
        return "", []

    if ":" in content:

        title, remaining_content = content.split(":", 1)

        title = title.strip()

        topics = split_topics(remaining_content)

    else:

        title = content.strip()

        topics = []

    return title, topics


# --------------------------------------------------
# ADD MODULE CONTENT
# --------------------------------------------------

def add_module_content(module, content):
    """Add extracted content to the appropriate module."""

    content = clean_text(content)

    if not content:
        return

    # First content line contains the module title.
    if not module["module_title"]:

        title, topics = extract_module_title_and_topics(content)

        module["module_title"] = title

        # Backward compatibility with previous app.py.
        module["unit_title"] = title

    else:

        # Remaining lines contain additional topics.
        topics = split_topics(content)

    for topic in topics:

        if topic not in module["topics"]:
            module["topics"].append(topic)


# --------------------------------------------------
# NUMBERED ITEM EXTRACTION
# --------------------------------------------------

def extract_numbered_items(lines):
    """
    Extract numbered lab experiments or mini-projects.

    Supports descriptions that continue across multiple lines.
    """

    items = []

    current_item = None

    for line in lines:

        line = clean_text(line)

        if not line:
            continue

        match = MODULE_PATTERN.match(line)

        if match:

            # Save the previous item.
            if current_item:
                items.append(current_item)

            current_item = {
                "number": int(match.group(1)),
                "description": match.group(2).strip()
            }

        elif current_item:

            # Add continuation text.
            current_item["description"] += " " + line

    # Save the final item.
    if current_item:
        items.append(current_item)

    # Clean descriptions.
    for item in items:

        item["description"] = clean_text(
            item["description"]
        )

    return items


# --------------------------------------------------
# MAIN SYLLABUS EXTRACTION
# --------------------------------------------------

def extract_syllabus_details(text):
    """
    Extract the following sections from the DSCE syllabus:

    1. Theory modules
    2. Lab experiments
    3. Mini-project topics

    Returns a dictionary containing all three sections.
    """

    if not text or not text.strip():

        return {
            "modules": [],
            "lab_experiments": [],
            "mini_projects": []
        }

    lines = text.splitlines()

    modules = []

    lab_lines = []

    mini_project_lines = []

    current_module = None

    # Initially ignore numbered course objectives.
    section = "before_theory"

    for raw_line in lines:

        line = clean_text(raw_line)

        if not line:
            continue

        upper_line = line.upper()

        # ------------------------------------------
        # IGNORE PAGE HEADERS AND FOOTERS
        # ------------------------------------------

        if (
            "DAYANANDA SAGAR COLLEGE" in upper_line
            or "OUTCOME BASED EDUCATION" in upper_line
            or "DEPARTMENT OF INFORMATION" in upper_line
            or "2022 SCHEME" in upper_line
            or "VII SEMESTER" in upper_line
            or re.search(
                r"PAGE\s+\d+\s+OF\s+\d+",
                line,
                re.IGNORECASE
            )
        ):

            continue

        # ------------------------------------------
        # DETECT THEORY SYLLABUS TABLE
        # ------------------------------------------

        if (
            "MODULE CONTENTS" in upper_line
            and "HOURS" in upper_line
        ):

            section = "theory"

            current_module = None

            continue

        # ------------------------------------------
        # DETECT LAB SECTION
        # ------------------------------------------

        if LAB_SECTION_PATTERN.search(line):

            section = "lab"

            current_module = None

            continue

        # ------------------------------------------
        # DETECT MINI-PROJECT SECTION
        # ------------------------------------------

        if MINI_PROJECT_PATTERN.search(line):

            section = "mini_project"

            current_module = None

            continue

        # ------------------------------------------
        # STOP AT TEXTBOOK SECTION
        # ------------------------------------------

        if TEXTBOOK_PATTERN.search(line):

            section = "other"

            current_module = None

            continue

        # ------------------------------------------
        # LAB EXPERIMENT EXTRACTION
        # ------------------------------------------

        if section == "lab":

            # Ignore table headings.
            if upper_line in {
                "EXPT.",
                "NO",
                "CONTENTS OF THE EXPERIMENT",
                "HOURS",
                "EXPT. NO"
            }:

                continue

            # Remove trailing hours when present.
            line = re.sub(
                r"\s+\d+\s*$",
                "",
                line
            )

            if line:
                lab_lines.append(line)

            continue

        # ------------------------------------------
        # MINI-PROJECT EXTRACTION
        # ------------------------------------------

        if section == "mini_project":

            # Ignore explanatory paragraphs and notes.
            if (
                line.lower().startswith("each student")
                or line.lower().startswith("the project developed")
                or line.lower().startswith("at the completion")
                or line.lower().startswith("note:")
                or line.lower().startswith("evaluators")
            ):

                continue

            mini_project_lines.append(line)

            continue

        # ------------------------------------------
        # THEORY MODULE EXTRACTION
        # ------------------------------------------

        if section == "theory":

            match = MODULE_PATTERN.match(line)

            if match:

                module_number = int(match.group(1))

                remaining_text = match.group(2).strip()

                # Only theory modules 1 to 5.
                if 1 <= module_number <= 5:

                    current_module = {
                        "module_number": module_number,
                        "module_title": "",
                        "topics": [],
                        "hours": 8,

                        # Compatibility with older code.
                        "unit_number": str(module_number),
                        "unit_title": ""
                    }

                    modules.append(current_module)

                    if remaining_text:

                        # Remove trailing module hours.
                        remaining_text = re.sub(
                            r"\s+\d+\s*$",
                            "",
                            remaining_text
                        )

                        add_module_content(
                            current_module,
                            remaining_text
                        )

                else:

                    current_module = None

                continue

            # Handle module content on continuation lines.
            if current_module:

                # Ignore standalone hours or trailing hours.
                line = re.sub(
                    r"\s+\d+\s*$",
                    "",
                    line
                )

                if line:

                    add_module_content(
                        current_module,
                        line
                    )

    # --------------------------------------------------
    # EXTRACT LABS AND MINI-PROJECTS
    # --------------------------------------------------

    lab_experiments = extract_numbered_items(
        lab_lines
    )

    mini_projects = extract_numbered_items(
        mini_project_lines
    )

    # --------------------------------------------------
    # RETURN COMPLETE SYLLABUS STRUCTURE
    # --------------------------------------------------

    return {
        "modules": modules,
        "lab_experiments": lab_experiments,
        "mini_projects": mini_projects
    }


# --------------------------------------------------
# BACKWARD COMPATIBILITY
# --------------------------------------------------

def extract_syllabus_structure(text):
    """
    Returns only theory modules.
    Maintains compatibility with older app.py versions.
    """

    return extract_syllabus_details(text)["modules"]


# --------------------------------------------------
# STATISTICS
# --------------------------------------------------

def calculate_total_units(units):
    """Count theory modules."""

    return len(units)


def calculate_total_topics(units):
    """Count all theory topics."""

    return sum(
        len(unit["topics"])
        for unit in units
    )


def calculate_total_lab_experiments(experiments):
    """Count lab experiments."""

    return len(experiments)


def calculate_total_mini_projects(projects):
    """Count mini-project topics."""

    return len(projects)
