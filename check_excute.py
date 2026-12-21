from src.generator import generate_sql
from src.executor import run_query


def main():

    question = "Which country's customers spent the most money?"

    print("=" * 60)
    print("SQL EXECUTOR TEST")
    print("=" * 60)

    print("\nUSER QUESTION:")
    print(question)

    print("\nGenerating SQL...")

    sql = generate_sql(question)

    print("\nGENERATED SQL:")
    print(sql)

    print("\nExecuting SQL...")

    try:
        result = run_query(sql)

        print("\nEXECUTION SUCCESSFUL!")

        print("\nCOLUMNS:")
        print(result["columns"])

        print("\nRESULTS:")

        for row in result["rows"]:
            print(row)

        print("\nTOTAL ROWS:", result["row_count"])
        print("TRUNCATED:", result["truncated"])

    except Exception as error:
        print("\nEXECUTION FAILED!")
        print("ERROR:", error)


if __name__ == "__main__":
    main()
