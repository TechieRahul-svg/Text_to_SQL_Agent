from src.generator import generate_sql
from src.executor import run_query
from src.answer import generate_answer


def main():

    question = "Which country's customers spent the most money?"
    print("=" * 60)
    print("TEXT-TO-SQL ANSWER GENERATION TEST")
    print("=" * 60)

    try:
        print("\n1. Generating SQL...")
        sql = generate_sql(question)
        print(sql)

        print("\n2. Executing SQL...")
        result = run_query(sql)

        print("Execution successful!")

        print("\n3. Generating natural-language answer...")
        answer = generate_answer(question, result)

        print("\nFINAL ANSWER:")
        print("-" * 60)
        print(answer)
        print("-" * 60)

    except Exception as error:
        print("\nAGENT FAILED!")
        print("ERROR:", error)


if __name__ == "__main__":
    main()
