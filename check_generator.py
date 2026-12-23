
from src.generator import generate_sql


def main():

    # Natural-language question
    question = "Which country's customers spent the most money?"

    print("=" * 50)
    print("TEXT-TO-SQL AGENT")
    print("=" * 50)

    print("\nUSER QUESTION:")
    print(question)

    print("\nGenerating SQL...\n")

    try:
        # Generate SQL using the LLM
        sql = generate_sql(question)

        print("GENERATED SQL:")
        print("-" * 50)
        print(sql)
        print("-" * 50)

    except Exception as error:
        print("\nSQL GENERATION FAILED!")
        print("Error:", error)


if __name__ == "__main__":
    main()
