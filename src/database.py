import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "chinook.db"

BLOCKED_METADATA_TABLES = frozenset(
    {
        "sqlite_master",
        "sqlite_schema",
        "sqlite_temp_master",
        "sqlite_temp_schema",
        "sqlite_sequence",
    }
)

BLOCKED_FUNCTIONS = frozenset(
    {
        "load_extension",
        "readfile",
        "writefile",
        "zeroblob",
        "randomblob",
        "fts3_tokenizer",
        "sqlite_offset",
    }
)


def is_blocked_metadata_table(table_name):
    lower = (table_name or "").strip().lower()
    return lower in BLOCKED_METADATA_TABLES or lower.startswith("sqlite_stat")


def is_blocked_function(function_name):
    lower = (function_name or "").strip().lower()
    return lower in BLOCKED_FUNCTIONS or lower.startswith("pragma_")


def get_connection():
    """
    Create a read-only connection to the Chinook database.
    """

    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found at: {DB_PATH}")

    connection_uri = f"{DB_PATH.as_uri()}?mode=ro"
    connection = sqlite3.connect(connection_uri, uri=True)
    return connection


def set_readonly_authorizer(connection):
    allowed_action_names = [
        "SQLITE_SELECT",
        "SQLITE_READ",
        "SQLITE_FUNCTION",
        "SQLITE_RECURSIVE",
    ]

    allowed_actions = {
        getattr(sqlite3, name)
        for name in allowed_action_names
        if hasattr(sqlite3, name)
    }

    def authorizer(action, arg1, arg2, database_name, trigger_name):
        if action not in allowed_actions:
            return sqlite3.SQLITE_DENY

        if action == sqlite3.SQLITE_READ:
            if is_blocked_metadata_table(arg1):
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        if action == sqlite3.SQLITE_FUNCTION:
            if is_blocked_function(arg2):
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        return sqlite3.SQLITE_OK

    connection.set_authorizer(authorizer)


def get_query_connection():
    connection = get_connection()
    if hasattr(connection, "enable_load_extension"):
        connection.enable_load_extension(False)
    set_readonly_authorizer(connection)
    return connection
