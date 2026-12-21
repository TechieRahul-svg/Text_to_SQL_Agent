import sqlite3
import time

from src.database import get_query_connection
from src.validator import validate_sql


MAX_ROWS = 100
QUERY_TIMEOUT_SECONDS = 3


def run_query(sql):

    # Security: validate SQL before execution.
    validated_sql = validate_sql(sql)

    connection = None

    try:
        connection = get_query_connection()

        # Set a query execution deadline.
        deadline = time.monotonic() + QUERY_TIMEOUT_SECONDS

        def progress_handler():
            return 1 if time.monotonic() >= deadline else 0

        # SQLite checks this callback every 1000 VM instructions.
        connection.set_progress_handler(progress_handler, 1000)

        cursor = connection.cursor()

        cursor.execute(validated_sql)

        columns = [column[0] for column in cursor.description]

        # Fetch one extra row to detect whether results exceed our cap.
        fetched_rows = cursor.fetchmany(MAX_ROWS + 1)

        truncated = len(fetched_rows) > MAX_ROWS
        fetched_rows = fetched_rows[:MAX_ROWS]

        rows = [
            dict(zip(columns, row))
            for row in fetched_rows
        ]

        return {
            "sql": validated_sql,
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "truncated": truncated,
        }

    except sqlite3.OperationalError as error:

        if "interrupted" in str(error).lower():
            raise TimeoutError(
                "SQL query exceeded the 3-second execution limit."
            ) from error

        raise RuntimeError(
            f"Database execution failed: {error}"
        ) from error

    except sqlite3.Error as error:
        raise RuntimeError(
            f"Database error: {error}"
        ) from error

    finally:
        if connection is not None:
            connection.close()
