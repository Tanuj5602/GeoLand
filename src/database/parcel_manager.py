
import sqlite3
from .db_manager import get_connection


# ==========================================
# INITIALIZE PARCEL DATABASE
# ==========================================

def initialize_parcel_table():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS parcels (

                parcel_id TEXT PRIMARY KEY,

                owner_user_id INTEGER NOT NULL,

                owner_name TEXT NOT NULL,

                owner_wallet TEXT NOT NULL,

                survey_number TEXT,

                land_area REAL,

                location TEXT,

                document_filename TEXT,

                document_hash TEXT NOT NULL,

                registration_tx_hash TEXT NOT NULL,

                registration_block INTEGER NOT NULL,

                registered_by INTEGER NOT NULL,

                created_at TEXT DEFAULT CURRENT_TIMESTAMP

            )
        """)

        connection.commit()

    finally:
        connection.close()


# ==========================================
# SAVE REGISTERED PARCEL
# ==========================================

def save_parcel_record(
    parcel_id,
    owner_user_id,
    owner_name,
    owner_wallet,
    survey_number,
    land_area,
    location,
    document_filename,
    document_hash,
    registration_tx_hash,
    registration_block,
    registered_by
):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO parcels (
                parcel_id,
                owner_user_id,
                owner_name,
                owner_wallet,
                survey_number,
                land_area,
                location,
                document_filename,
                document_hash,
                registration_tx_hash,
                registration_block,
                registered_by
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            parcel_id,
            owner_user_id,
            owner_name,
            owner_wallet,
            survey_number,
            land_area,
            location,
            document_filename,
            document_hash,
            registration_tx_hash,
            registration_block,
            registered_by
        ))

        connection.commit()

        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# ==========================================
# GET PARCEL DETAILS
# ==========================================

def get_parcel_record(parcel_id):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM parcels WHERE parcel_id = ?",
            (parcel_id,)
        )

        record = cursor.fetchone()

        return dict(record) if record else None

    finally:
        connection.close()


# ==========================================
# GET ALL REGISTERED PARCELS
# ==========================================

def get_all_parcels():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM parcels
            ORDER BY created_at DESC
        """)

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()



# ==========================================
# UPDATE PARCEL OWNER AFTER BLOCKCHAIN TRANSFER
# ==========================================

def update_parcel_owner(
    parcel_id,
    new_owner_user_id,
    new_owner_name,
    new_owner_wallet,
    transfer_tx_hash
):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE parcels
            SET
                owner_user_id = ?,
                owner_name = ?,
                owner_wallet = ?
            WHERE parcel_id = ?
        """, (
            new_owner_user_id,
            new_owner_name,
            new_owner_wallet,
            parcel_id
        ))

        if cursor.rowcount != 1:
            raise ValueError(
                "Parcel record not found in the database."
            )

        connection.commit()

        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
