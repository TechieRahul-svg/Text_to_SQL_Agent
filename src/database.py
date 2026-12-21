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
