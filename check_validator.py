
from src.validator import validate_sql


def test_query(sql, description):

    print("\n" + "=" * 50)
    print(description)
    print("=" * 50)

    try:
        validated_sql = validate_sql(sql)

        print("STATUS: ACCEPTED")
        print("VALIDATED SQL:")
        print(validated_sql)

    except ValueError as error:

        print("STATUS: REJECTED")
        print("REASON:", error)


def main():

    # Test 1: Normal SELECT
    test_query(
        "SELECT * FROM customers",
        "TEST 1: Normal SELECT query"
    )

    # Test 2: SELECT with existing LIMIT
    test_query(
        "SELECT * FROM customers LIMIT 10",
        "TEST 2: SELECT with LIMIT"
    )

    # Test 3: DELETE operation
    test_query(
        "DELETE FROM customers",
        "TEST 3: DELETE operation"
    )

    # Test 4: DROP operation
    test_query(
        "DROP TABLE customers",
        "TEST 4: DROP operation"
    )

    # Test 5: Multiple statements
    test_query(
        "SELECT * FROM customers; DROP TABLE customers",
        "TEST 5: Multiple SQL statements"
    )

    # Test 6: UPDATE operation
    test_query(
        "UPDATE customers SET Country = 'India'",
        "TEST 6: UPDATE operation"
    )

    # Test 7: Invalid SQL
    test_query(
        "SELECT FROM WHERE",
        "TEST 7: Invalid SQL syntax"
    )

    # Test 8: SELECT with JOIN
    test_query(
        """
        SELECT c.Country, SUM(i.Total)
        FROM customers c
        JOIN invoices i
        ON c.CustomerId = i.CustomerId
        GROUP BY c.Country
        ORDER BY SUM(i.Total) DESC
        """,
        "TEST 8: SELECT with JOIN and GROUP BY"
    )


if __name__ == "__main__":
    main()
