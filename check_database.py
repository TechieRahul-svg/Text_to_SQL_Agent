
from src.database import get_connection


def check_database():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    AND name NOT LIKE 'sqlite_%'
    ORDER BY name;
""")

        tables = cursor.fetchall()

        print("Database connected successfully!")
        print(f"Total tables: {len(tables)}")

        for table in tables:
            print(table[0])

    finally:
        connection.close()


if __name__ == "__main__":
    check_database()