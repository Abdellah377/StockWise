"""Interactively generate an Argon2 hash without putting a password in shell history."""

from getpass import getpass

from argon2 import PasswordHasher


def main() -> int:
    password = getpass("Administrator password: ")
    confirmation = getpass("Confirm administrator password: ")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")
    if len(password) < 12:
        raise SystemExit("Use a password with at least 12 characters.")
    print(PasswordHasher().hash(password))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
