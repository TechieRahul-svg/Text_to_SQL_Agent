
from src.database import get_connection


def get_schema():
    """
    Extract tables, columns, primary keys
    and foreign keys from the database.
    """

    connection = get_connection()

    schema = {}

    try:
        cursor = connection.cursor()

        # Step 1: Get all application tables
        cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'
            ORDER BY name;
        """)

        tables = cursor.fetchall()

        # Step 2: Extract information from each table
        for (table_name,) in tables:

            # Get columns and primary keys
            cursor.execute(
                f'PRAGMA table_info("{table_name}")'
            )

            columns = cursor.fetchall()

            column_details = []

            for column in columns:

                column_details.append({
                    "name": column[1],
                    "type": column[2],
                    "not_null": bool(column[3]),
                    "primary_key": bool(column[5])
                })

            # Get foreign key relationships
            cursor.execute(
                f'PRAGMA foreign_key_list("{table_name}")'
            )

            foreign_keys = cursor.fetchall()

            foreign_key_details = []

            for fk in foreign_keys:

                foreign_key_details.append({
                    "column": fk[3],
                    "referenced_table": fk[2],
                    "referenced_column": fk[4]
                })

            # Store everything
            schema[table_name] = {
                "columns": column_details,
                "foreign_keys": foreign_key_details
            }

        return schema

    finally:
        connection.close()


def format_schema(schema):
    """
    Convert structured schema information
    into readable text for the LLM.
    """

    formatted_schema = []

    for table_name, details in schema.items():

        formatted_schema.append(
            f"Table: {table_name}"
        )

        formatted_schema.append("Columns:")

        for column in details["columns"]:

            description = (
                f"- {column['name']} "
                f"({column['type'] or 'unspecified'})"
            )

            if column["primary_key"]:
                description += " [PRIMARY KEY]"

            if column["not_null"]:
                description += " [NOT NULL]"

            formatted_schema.append(description)

        if details["foreign_keys"]:

            formatted_schema.append("Foreign Keys:")

            for fk in details["foreign_keys"]:

                formatted_schema.append(
                    f"- {fk['column']} references "
                    f"{fk['referenced_table']}."
                    f"{fk['referenced_column']}"
                )

        formatted_schema.append("")

    return "\n".join(formatted_schema)
