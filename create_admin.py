"""Create or reset an admin account (password stored as a salted PBKDF2 hash).
Run:  python tools/create_admin.py <username>      (the password is prompted, not echoed)"""
import getpass
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import database  # noqa: E402
import login  # noqa: E402


def main():
    user = sys.argv[1] if len(sys.argv) > 1 else input("Username: ").strip()
    pw = getpass.getpass("Password (min 6 chars): ")
    if pw != getpass.getpass("Repeat password: "):
        print("Passwords do not match")
        return 1
    database.init_db()
    try:
        login.create_or_update_admin(user, pw)
    except ValueError as exc:
        print(exc)
        return 1
    print(f"Admin '{user}' saved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
