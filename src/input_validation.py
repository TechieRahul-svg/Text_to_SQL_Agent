MAX_QUESTION_LENGTH = 1000


def validate_question(question: object) -> str:
    """
    Validate and normalize a user's natural-language question.

    Rules:
    - Must be a string.
    - Must not be empty or whitespace-only.
    - Must not exceed MAX_QUESTION_LENGTH characters.
    """
    if not isinstance(question, str):
        raise ValueError("Question must be a string.")

    if len(question) > MAX_QUESTION_LENGTH:
        raise ValueError(
            f"Question exceeds the maximum length of {MAX_QUESTION_LENGTH} characters."
        )

    cleaned = question.strip()
    if not cleaned:
        raise ValueError("Question cannot be empty.")

    return cleaned
