
import sqlite3
from pathlib import Path

# ==========================================
# GEOLAND DATABASE CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIRECTORY = PROJECT_ROOT / "data"

DATABASE_PATH = DATA_DIRECTORY / "geoland_users.db"

# Allowed GeoLand user roles
ALLOWED_ROLES = (
    "registrar",
    "seller",
    "buyer",
    "survey_officer",
    "public",
)


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():
    """
    Create and return a SQLite database connection.
    """

    DATA_DIRECTORY.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)

    connection.row_factory = sqlite3.Row

    return connection


# ==========================================
# INITIALIZE DATABASE
# ==========================================

def initialize_database():
    """
    Create the GeoLand users table if it does not exist.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (

                user_id INTEGER PRIMARY KEY AUTOINCREMENT,

                username TEXT NOT NULL UNIQUE,

                full_name TEXT NOT NULL,

                password_hash TEXT NOT NULL,

                salt TEXT NOT NULL,

                role TEXT NOT NULL CHECK (
                    role IN (
                        'registrar',
                        'seller',
                        'buyer',
                        'survey_officer',
                        'public'
                    )
                ),

                wallet_address TEXT UNIQUE,

                is_active INTEGER NOT NULL DEFAULT 1,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

            )
            """
        )

        connection.commit()

    finally:
        connection.close()


# ==========================================
# DATABASE STATUS
# ==========================================

def database_exists():
    """
    Check whether the SQLite database file exists.
    """

    return DATABASE_PATH.exists()


def get_user_count():
    """
    Return the total number of registered application users.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT COUNT(*) FROM users"
        )

        return cursor.fetchone()[0]

    finally:
        connection.close()


# ==========================================
# TEST DATABASE INITIALIZATION
# ==========================================

if __name__ == "__main__":

    initialize_database()

    print("\n========== GEOLAND DATABASE ==========")

    print("Database initialized successfully.")

    print("Database location:")
    print(DATABASE_PATH)

    print("Database exists:", database_exists())

    print("Registered users:", get_user_count())

    print("\nGeoLand database setup completed.")
