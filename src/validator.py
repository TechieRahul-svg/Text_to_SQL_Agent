
import sqlglot
from sqlglot import exp


# SQL operations and commands that are not allowed.
BLOCKED_NODE_TYPES = {
    "insert",
    "update",
    "delete",
    "merge",
    "replace",
    "drop",
    "create",
    "alter",
    "truncate",
    "command",
    "pragma",
    "attach",
    "detach",
    "transaction",
    "commit",
    "rollback",
    "set",
    "use",
    "copy",
    "execute",
    "call",
    "into",
    "lock",
    "vacuum",
    "analyze",
    "grant",
    "revoke",
}


def validate_sql(sql):
    """
    Validate generated SQL.

    Rules:
    1. Exactly one SQL statement.
    2. Only SELECT-based queries are allowed.
    3. Block unsafe SQL operations.
    4. Add LIMIT 100 if no limit exists.
    """

    if not sql or not sql.strip():
        raise ValueError("SQL query cannot be empty.")

    try:
        # Step 1: Parse SQL using SQLite dialect
        parsed_queries = sqlglot.parse(
            sql,
            read="sqlite"
        )

    except sqlglot.errors.ParseError as error:
        raise ValueError(
            f"Invalid SQL syntax: {error}"
        )

    # Step 2: Remove empty statements
    parsed_queries = [
        query for query in parsed_queries
        if query is not None
    ]

    # Step 3: Allow exactly one statement
    if len(parsed_queries) != 1:
        raise ValueError(
            "Only one SQL statement is allowed."
        )

    tree = parsed_queries[0]

    # Step 4: Allow only query expressions
    if not isinstance(tree, exp.Query):
        raise ValueError(
            "Only SELECT-based queries are allowed."
        )

    # Step 5: Inspect every AST node
    for node in tree.walk():

        if node.key.lower() in BLOCKED_NODE_TYPES:
            raise ValueError(
                f"Unsafe SQL operation detected: {node.key}"
            )

    # Step 6: Add LIMIT 100 if missing
    if tree.args.get("limit") is None:
        tree = tree.limit(100)

    # Step 7: Convert AST back to SQLite SQL
    validated_sql = tree.sql(
        dialect="sqlite"
    )

    return validated_sql
