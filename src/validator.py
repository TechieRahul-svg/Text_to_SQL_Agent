import sqlglot
from sqlglot import exp

MAX_ROWS = 100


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


def validate_sql(sql, fetch_extra=False):
    """
    Validate generated SQL.

    Rules:
    1. Exactly one SQL statement.
    2. Only SELECT-based queries are allowed.
    3. Block unsafe SQL operations.
    4. Enforce MAX_ROWS (add LIMIT if missing, clamp if larger).
       When fetch_extra=True, allow MAX_ROWS + 1 rows so the executor
       can accurately detect whether more rows exist.
    """

    if not sql or not sql.strip():
        raise ValueError("SQL query cannot be empty.")

    try:
        # Step 1: Parse SQL using SQLite dialect
        parsed_queries = sqlglot.parse(sql, read="sqlite")

    except sqlglot.errors.ParseError as error:
        raise ValueError(f"Invalid SQL syntax: {error}")

    # Step 2: Remove empty statements
    parsed_queries = [query for query in parsed_queries if query is not None]

    # Step 3: Allow exactly one statement
    if len(parsed_queries) != 1:
        raise ValueError("Only one SQL statement is allowed.")

    tree = parsed_queries[0]

    # Step 4: Allow only query expressions
    if not isinstance(tree, exp.Query):
        raise ValueError("Only SELECT-based queries are allowed.")

    # Step 5: Inspect every AST node
    for node in tree.walk():

        if node.key.lower() in BLOCKED_NODE_TYPES:
            raise ValueError(f"Unsafe SQL operation detected: {node.key}")

    # Step 6: Enforce MAX_ROWS (add LIMIT if missing, clamp if larger)
    limit_node = tree.args.get("limit")
    target_limit = MAX_ROWS + 1 if fetch_extra else MAX_ROWS

    if limit_node is None:
        tree = tree.limit(target_limit)
    else:
        limit_expr = limit_node.expression
        if isinstance(limit_expr, exp.Literal) and limit_expr.is_int:
            if int(limit_expr.this) > MAX_ROWS:
                tree = tree.limit(target_limit)
        else:
            # Non-literal LIMIT expressions cannot be statically bounded.
            tree = tree.limit(target_limit)

    # Step 7: Convert AST back to SQLite SQL
    validated_sql = tree.sql(dialect="sqlite")

    return validated_sql
