from src.generator import generate_sql
from src.validator import validate_sql
from src.executor import run_query
from src.answer import generate_answer


def ask_question(question):

    # Step 1: Validate the user's input.
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    try:
        # Step 2: Generate SQL using the LLM.
        print("\n[1/4] Generating SQL...")

        generated_sql = generate_sql(question)

        print("\nGenerated SQL:")
        print(generated_sql)

        # Step 3: Validate generated SQL.
        print("\n[2/4] Validating SQL...")

        validate_sql(generated_sql)

        print("SQL validation successful!")

        # Step 4: Execute validated SQL.
        # Pass the original SQL so run_query() can fetch MAX_ROWS + 1
        # rows to accurately detect truncation when no LIMIT was given.
        print("\n[3/4] Executing SQL...")

        query_result = run_query(generated_sql)

        print("SQL execution successful!")

        # Step 5: Generate a natural-language answer.
        print("\n[4/4] Generating answer...")

        answer = generate_answer(question, query_result)

        print("\nAnswer generated successfully!")

        return {
            "question": question,
            "sql": query_result["sql"],
            "results": query_result["rows"],
            "answer": answer,
            "row_count": query_result["row_count"],
            "truncated": query_result["truncated"],
        }

    except Exception as error:
        raise RuntimeError(
            f"Unable to process your question: {error}"
        ) from error
