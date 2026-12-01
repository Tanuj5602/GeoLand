
import hashlib
import hmac
import secrets

from .db_manager import get_connection, ALLOWED_ROLES


# ==========================================
# PASSWORD SECURITY CONFIGURATION
# ==========================================

HASH_ALGORITHM = "sha256"
PBKDF2_ITERATIONS = 600_000
SALT_LENGTH = 32


# ==========================================
# GENERATE SECURE PASSWORD HASH
# ==========================================

def hash_password(password):
    """
    Generate a salted PBKDF2 password hash.
    """

    if not isinstance(password, str) or len(password) < 12:
        raise ValueError(
            "Password must contain at least 12 characters."
        )

    salt = secrets.token_bytes(SALT_LENGTH)

    password_hash = hashlib.pbkdf2_hmac(
        HASH_ALGORITHM,
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )

    return (
        password_hash.hex(),
        salt.hex(),
    )


# ==========================================
# VERIFY PASSWORD
# ==========================================

def verify_password(password, stored_hash, stored_salt):
    """
    Verify a password against its stored salted hash.
    """

    try:
        salt = bytes.fromhex(stored_salt)

        calculated_hash = hashlib.pbkdf2_hmac(
            HASH_ALGORITHM,
            password.encode("utf-8"),
            salt,
            PBKDF2_ITERATIONS,
        )

        return hmac.compare_digest(
            calculated_hash.hex(),
            stored_hash,
        )

    except (ValueError, TypeError, AttributeError):
        return False


# ==========================================
# REGISTER APPLICATION USER
# ==========================================

def register_user(
    username,
    full_name,
    password,
    role,
    wallet_address=None,
):
    """
    Create a new GeoLand application user.
    """

    username = username.strip().lower()
    full_name = full_name.strip()
    role = role.strip().lower()

    if not username or not full_name:
        raise ValueError(
            "Username and full name are required."
        )

    if role not in ALLOWED_ROLES:
        raise ValueError("Invalid GeoLand user role.")

    if wallet_address:
        wallet_address = wallet_address.strip()

    password_hash, salt = hash_password(password)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO users (
                username,
                full_name,
                password_hash,
                salt,
                role,
                wallet_address
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                username,
                full_name,
                password_hash,
                salt,
                role,
                wallet_address,
            ),
        )

        connection.commit()

        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# ==========================================
# AUTHENTICATE USER
# ==========================================

def authenticate_user(username, password):
    """
    Verify username, password and account status.

    Returns user details on success, otherwise None.
    """

    username = username.strip().lower()

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                user_id,
                username,
                full_name,
                password_hash,
                salt,
                role,
                wallet_address,
                is_active
            FROM users
            WHERE username = ?
            """,
            (username,),
        )

        user = cursor.fetchone()

        if user is None:
            return None

        if user["is_active"] != 1:
            return None

        if not verify_password(
            password,
            user["password_hash"],
            user["salt"],
        ):
            return None

        return {
            "user_id": user["user_id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"],
            "wallet_address": user["wallet_address"],
        }

    finally:
        connection.close()


# ==========================================
# CHECK USER ROLE
# ==========================================

def has_role(user, required_roles):
    """
    Check whether the authenticated user has an allowed role.
    """

    if user is None:
        return False

    if isinstance(required_roles, str):
        required_roles = [required_roles]

    return user["role"] in required_roles
