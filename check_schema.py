from src.schema import get_schema, format_schema


def main():

    schema = get_schema()

    print("SCHEMA DISCOVERED SUCCESSFULLY\n")

    print("Total tables:", len(schema))

    print("\nTABLE INFORMATION\n")

    for table_name, details in schema.items():

        print(f"Table: {table_name}")

        print("Columns:")

        for column in details["columns"]:
            print(
                f"  {column['name']} "
                f"({column['type']})"
            )

            if column["primary_key"]:
                print("    -> PRIMARY KEY")

        print("Foreign Keys:")

        for fk in details["foreign_keys"]:
            print(
                f"  {fk['column']} -> "
                f"{fk['referenced_table']}."
                f"{fk['referenced_column']}"
            )

        print("-" * 40)

    print("\nFORMATTED SCHEMA FOR LLM\n")

    print(format_schema(schema))


if __name__ == "__main__":
    main()