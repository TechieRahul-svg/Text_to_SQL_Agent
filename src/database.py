import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "chinook.db"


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
    import sqlite3

    denied_action_names = [
        "SQLITE_INSERT",
        "SQLITE_UPDATE",
        "SQLITE_DELETE",
        "SQLITE_CREATE_INDEX",
        "SQLITE_CREATE_TABLE",
        "SQLITE_CREATE_TEMP_INDEX",
        "SQLITE_CREATE_TEMP_TABLE",
        "SQLITE_CREATE_TEMP_TRIGGER",
        "SQLITE_CREATE_TEMP_VIEW",
        "SQLITE_CREATE_TRIGGER",
        "SQLITE_CREATE_VIEW",
        "SQLITE_DROP_INDEX",
        "SQLITE_DROP_TABLE",
        "SQLITE_DROP_TEMP_INDEX",
        "SQLITE_DROP_TEMP_TABLE",
        "SQLITE_DROP_TEMP_TRIGGER",
        "SQLITE_DROP_TEMP_VIEW",
        "SQLITE_DROP_TRIGGER",
        "SQLITE_DROP_VIEW",
        "SQLITE_ALTER_TABLE",
        "SQLITE_ATTACH",
        "SQLITE_DETACH",
        "SQLITE_PRAGMA",
        "SQLITE_TRANSACTION",
        "SQLITE_SAVEPOINT",
    ]

    denied_actions = {
        getattr(sqlite3, name)
        for name in denied_action_names
        if hasattr(sqlite3, name)
    }

    def authorizer(action, arg1, arg2, database_name, trigger_name):

        if action in denied_actions:
            return sqlite3.SQLITE_DENY

        # Block dangerous SQLite functions.
        if action == sqlite3.SQLITE_FUNCTION:
            function_name = (arg2 or "").lower()

            if function_name in {
                "load_extension",
                "readfile",
                "writefile",
            }:
                return sqlite3.SQLITE_DENY

        return sqlite3.SQLITE_OK

    connection.set_authorizer(authorizer)


def get_query_connection():
    connection = get_connection()
    set_readonly_authorizer(connection)
    return connection