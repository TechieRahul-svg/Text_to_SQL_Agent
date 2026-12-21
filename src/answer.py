import json

from src.llm import chat, SMALL


def generate_answer(question, query_result):

    # Keep the prompt reasonably small.
    result_for_llm = {
        "columns": query_result["columns"],
        "rows": query_result["rows"][:20],
        "row_count": query_result["row_count"],
        "truncated": query_result["truncated"],
    }

    result_json = json.dumps(result_for_llm, indent=2, default=str)

    prompt = f"""
You are a helpful data assistant.

Answer the user's question using ONLY the database results provided.

USER QUESTION:
{question}

EXECUTED SQL:
{query_result["sql"]}

DATABASE RESULTS:
{result_json}

INSTRUCTIONS:
1. Give a clear and concise answer.
2. Use only the values present in the database results.
3. Do not invent numbers, facts, or explanations.
4. If there are no rows, clearly say that no matching records were found.
5. If the results were truncated, mention that only the first
   100 rows are being shown.
6. Do not repeat the SQL query unless the user asks for it.
"""

    response = chat(SMALL, [{"role": "user", "content": prompt}])

    answer = response.choices[0].message.content

    return answer.strip()