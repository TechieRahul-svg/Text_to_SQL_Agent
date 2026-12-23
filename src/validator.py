import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import build_scope

from src.database import is_blocked_function, is_blocked_metadata_table
from src.schema import get_schema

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


def _get_allowed_tables():
    """Return lowercase application table names discovered from the database schema."""
    return {name.lower() for name in get_schema().keys()}


def _check_table_access(table_name, allowed_tables):
    """Validate that a physical table reference is allowed."""
    if not table_name:
        return

    lower = table_name.strip().lower()

    if is_blocked_metadata_table(lower):
        raise ValueError(f"Access to internal metadata table is not allowed: {table_name}")

    if is_blocked_function(lower):
        raise ValueError(f"Unsafe SQL function or PRAGMA table function detected: {table_name}")

    if lower not in allowed_tables:
        raise ValueError(f"Unknown or disallowed table: {table_name}")


def _validate_functions_and_tables(tree, allowed_tables):
    """Inspect AST functions and scope-resolved physical tables."""
    # Check all function calls (including Anonymous and table-valued PRAGMAs).
    for node in tree.walk():
        if isinstance(node, exp.Anonymous):
            func_name = (node.name or "").strip().lower()
            if is_blocked_function(func_name):
                raise ValueError(f"Unsafe SQL function detected: {func_name}")
        elif isinstance(node, exp.Func):
            func_name = (node.sql_name() or "").strip().lower()
            if is_blocked_function(func_name):
                raise ValueError(f"Unsafe SQL function detected: {func_name}")

    # Direct pass over all exp.Table nodes to catch system/PRAGMA names even
    # if embedded inside unusual constructs.
    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE) if cte.alias_or_name}

    root_scope = build_scope(tree)
    if root_scope is not None:
        for scope in root_scope.traverse():
            for table in scope.tables:
                table_name = (table.name or "").strip()
                if not table_name:
                    continue
                if table_name.lower() in cte_names:
                    # A CTE name shadows a physical table only within CTE scope;
                    # still never allow a CTE named after a blocked metadata table.
                    if is_blocked_metadata_table(table_name):
                        raise ValueError(
                            f"Access to internal metadata table is not allowed: {table_name}"
                        )
                    continue
                _check_table_access(table_name, allowed_tables)
    else:
        for table in tree.find_all(exp.Table):
            table_name = (table.name or "").strip()
            if not table_name or table_name.lower() in cte_names:
                continue
            _check_table_access(table_name, allowed_tables)


def validate_sql(sql, fetch_extra=False, allowed_tables=None):
    """
    Validate generated SQL.

    Rules:
    1. Exactly one SQL statement.
    2. Only SELECT-based queries are allowed.
    3. Block unsafe SQL operations, dangerous functions, and PRAGMA calls.
    4. Restrict physical table references to schema-discovered application tables.
    5. Enforce MAX_ROWS (add LIMIT if missing, clamp if larger).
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

    # Step 5: Inspect every AST node for blocked operations
    for node in tree.walk():
        if node.key.lower() in BLOCKED_NODE_TYPES:
            raise ValueError(f"Unsafe SQL operation detected: {node.key}")

    # Step 6: Validate functions and schema-based table allowlist
    effective_allowed_tables = (
        {name.lower() for name in allowed_tables}
        if allowed_tables is not None
        else _get_allowed_tables()
    )
    _validate_functions_and_tables(tree, effective_allowed_tables)

    # Step 7: Enforce MAX_ROWS (add LIMIT if missing, clamp if larger)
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

    # Step 8: Convert AST back to SQLite SQL
    validated_sql = tree.sql(dialect="sqlite")

    return validated_sql
