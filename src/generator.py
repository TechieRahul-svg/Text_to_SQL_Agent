import re

from src.llm import chat, BIG
from src.schema import get_schema, format_schema


def clean_sql(response_text):
    """
    Remove Markdown code fences and extra whitespace
    from the LLM response.
    """

    sql = response_text.strip()

    # Remove ```sql ... ``` or ``` ... ```
    sql = re.sub(r"^```(?:sql)?\s*|\s*```$", "", sql, flags=re.IGNORECASE)

    return sql.strip()


def generate_sql(question):
    """
    Generate an SQL query from a natural-language question.
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    # Step 1: Retrieve database schema
    schema = get_schema()

    # Step 2: Convert schema into readable text
    schema_description = format_schema(schema)

    # Step 3: Create the LLM prompt
    prompt = f"""
You are an expert SQLite SQL query generator.

Your task is to convert the user's question into
a correct SQLite SQL query.

DATABASE SCHEMA:
{schema_description}

USER QUESTION:
{question}

INSTRUCTIONS:
1. Generate a query using only tables and columns
   present in the provided schema.
2. Use correct JOIN conditions based on foreign keys.
   Choose JOIN type based on the semantic intent of the question:
   - Prefer INNER JOIN when the question asks about entities
     participating in a relationship (for example, records associated
     with a role, activity, or related entity).
   - Use LEFT JOIN only when the question explicitly requests all
     records from the primary entity including those without matching
     records, or specifically asks for unmatched, zero-count, or
     never-associated entities.
   - Interpret phrases like "each", "every", "all", "including those with none",
     and "without any" in context; words such as "each" and "every" do not
     automatically require LEFT JOIN.

   Example A:
   Question: "How many projects does each project lead manage?"
   Expected JOIN: INNER JOIN.
   Reason: Return project leads who participate in the project relationship.

   Example B:
   Question: "How many projects does each staff member manage, including those with none?"
   Expected JOIN: LEFT JOIN.
   Reason: Preserve every staff member, including those without matching projects.
3. Use SQLite-compatible SQL syntax.
4. Generate exactly one read-only SELECT query.
5. Do not generate INSERT, UPDATE, DELETE, DROP,
   CREATE, ALTER, or other modification statements.
6. Do not invent table names or column names.
7. Do not include explanations or Markdown code fences.
8. Return only the SQL query.

SQL QUERY:
"""

    # Step 4: Send prompt to the LLM
    response = chat(BIG, [{"role": "user", "content": prompt}])

    # Step 5: Extract LLM response
    response_text = response.choices[0].message.content

    if not response_text:
        raise ValueError("LLM returned an empty response.")

    # Step 6: Clean the generated SQL
    sql = clean_sql(response_text)

    return sql