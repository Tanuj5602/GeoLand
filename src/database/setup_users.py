
from getpass import getpass

from .db_manager import initialize_database
from .auth import register_user


# ==========================================
# GEOLAND INITIAL USER SETUP
# ==========================================

USER_ROLES = [
    ("registrar", "Registrar"),
    ("seller", "Landowner / Seller"),
    ("buyer", "Buyer"),
    ("survey_officer", "Survey Officer"),
    ("public", "Public Verifier"),
]


def create_initial_users():

    initialize_database()

    print("\n====================================")
    print(" GEOLAND INITIAL USER REGISTRATION")
    print("====================================")

    print(
        "\nCreate one account for each GeoLand role."
    )

    for role, role_label in USER_ROLES:

        print("\n------------------------------------")
        print("ROLE:", role_label)
        print("------------------------------------")

        username = input("Choose username: ").strip()

        full_name = input("Enter full name: ").strip()

        if not username or not full_name:
            print("Username and name are required.")
            print("Run the setup again for this account.")
            continue

        password = getpass("Create password (minimum 12 characters): ")
        confirm_password = getpass("Confirm password: ")

        if password != confirm_password:
            print("Passwords do not match. Account not created.")
            continue

        wallet_address = input(
            "Enter wallet address (leave blank if not applicable): "
        ).strip()

        if not wallet_address:
            wallet_address = None

        try:
            user_id = register_user(
                username=username,
                full_name=full_name,
                password=password,
                role=role,
                wallet_address=wallet_address,
            )

            print("Account created successfully.")
            print("User ID:", user_id)
            print("Assigned role:", role_label)

        except Exception as exc:
            print("Account creation failed:", str(exc))

    print("\n====================================")
    print(" GEOLAND USER SETUP FINISHED")
    print("====================================")


if __name__ == "__main__":
    create_initial_users()
