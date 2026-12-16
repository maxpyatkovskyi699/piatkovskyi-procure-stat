"""Authentication utilities."""

from pwdlib import PasswordHash

password_hasher = PasswordHash.recommended()

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


def validate_password(password: str) -> None:
    """Validates password length."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must contain at least {MIN_PASSWORD_LENGTH} characters.")

    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must contain no more than {MAX_PASSWORD_LENGTH} characters.")


def hash_password(password: str) -> str:
    """Returns a secure password hash."""
    validate_password(password)
    return password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Checks a password against its stored hash."""
    return password_hasher.verify(password, hashed_password)
