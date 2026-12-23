import logging

from src.answer import generate_answer
from src.executor import run_query
from src.generator import generate_sql
from src.input_validation import validate_question
from src.validator import validate_sql

logger = logging.getLogger(__name__)

_SAFE_ERROR_MESSAGES = {
    "sql_generation": "Unable to process your question: SQL generation failed.",
    "sql_validation": (
        "Unable to process your question: Generated SQL was rejected by security validation."
    ),
    "sql_execution": "Unable to process your question: Query execution failed.",
    "sql_timeout": "Unable to process your question: Query execution timed out.",
    "answer_generation": "Unable to process your question: Answer generation failed.",
}


def ask_question(question):

    # Step 1: Validate the user's input before any LLM or DB calls.
    cleaned_question = validate_question(question)

    stage = "sql_generation"
    try:
        # Step 2: Generate SQL using the LLM.
        print("\n[1/4] Generating SQL...")

        generated_sql = generate_sql(cleaned_question)

        print("\nGenerated SQL:")
        print(generated_sql)

        # Step 3: Validate generated SQL.
        stage = "sql_validation"
        print("\n[2/4] Validating SQL...")

        validate_sql(generated_sql)

        print("SQL validation successful!")

        # Step 4: Execute validated SQL.
        # Pass the original SQL so run_query() can fetch MAX_ROWS + 1
        # rows to accurately detect truncation when no LIMIT was given.
        stage = "sql_execution"
        print("\n[3/4] Executing SQL...")

        query_result = run_query(generated_sql)

        print("SQL execution successful!")

        # Step 5: Generate a natural-language answer.
        stage = "answer_generation"
        print("\n[4/4] Generating answer...")

        answer = generate_answer(cleaned_question, query_result)

        print("\nAnswer generated successfully!")

        return {
            "question": cleaned_question,
            "sql": query_result["sql"],
            "results": query_result["rows"],
            "answer": answer,
            "row_count": query_result["row_count"],
            "truncated": query_result["truncated"],
        }

    except Exception as error:
        logger.exception("Agent pipeline failed during stage=%s", stage)

        if stage == "sql_execution" and isinstance(error, TimeoutError):
            safe_message = _SAFE_ERROR_MESSAGES["sql_timeout"]
        else:
            safe_message = _SAFE_ERROR_MESSAGES.get(
                stage, "Unable to process your question."
            )

        raise RuntimeError(safe_message) from None
