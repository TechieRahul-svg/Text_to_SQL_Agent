from src.database import get_connection


connection = get_connection()

try:
    connection.execute("""
        CREATE TABLE test_table (
            id INTEGER
        )
    """)

except Exception as error:
    print("Write operation blocked successfully!")
    print(error)

finally:
    connection.close()