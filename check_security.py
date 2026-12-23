
from src.validator import validate_sql

test_queries = [
    # Safe query
    "SELECT * FROM customers",

    # Destructive queries
    "DELETE FROM customers",
    "DROP TABLE customers",
    "UPDATE customers SET City = 'Test'",

    # Multiple statements
    "SELECT * FROM customers; DROP TABLE customers",

    # Restricted database operations
    "ATTACH DATABASE 'test.db' AS test",
    "PRAGMA database_list",

    # Invalid SQL
    "SELECT * FORM customers",
]

for query in test_queries:
    print("\nTesting:", query)

    try:
        result = validate_sql(query)
        print("ACCEPTED:", result)
    except Exception as error:
        print("BLOCKED:", error)

query = "SELECT * FROM tracks LIMIT 5"

print(validate_sql(query))