from src.agent import ask_question

def main():

    print("=" * 60)
    print("TEXT-TO-SQL AGENT")
    print("=" * 60)

    question = input("\nAsk your database a question: ")

    try:

        response = ask_question(question)

        print("\n" + "=" * 60)
        print("FINAL RESPONSE")
        print("=" * 60)

        print("\nUSER QUESTION:")
        print(response["question"])

        print("\nGENERATED SQL:")
        print(response["sql"])

        print("\nDATABASE RESULTS:")
        for row in response["results"]:
            print(row)

        print("\nFINAL ANSWER:")
        print(response["answer"])

        print("\nTOTAL ROWS:", response["row_count"])

    except Exception as error:
        print("\nERROR:")
        print(error)


if __name__ == "__main__":
    main()