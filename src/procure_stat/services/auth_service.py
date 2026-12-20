"""Application service for user registration and authentication."""

import re

from sqlalchemy.exc import IntegrityError

from procure_stat.domain.ports import UserRepository
from procure_stat.domain.read_models import UserRecord
from procure_stat.services.auth import hash_password, verify_password

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9_%+-]+(?:\.[A-Za-z0-9_%+-]+)*"
    r"@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+$"
)


class AuthService:
    """Handles user registration and authentication."""

    def __init__(self, users: UserRepository) -> None:
        self.users = users

    def register(self, email: str, password: str) -> UserRecord:
        """Registers a new regular user account."""
        normalized_email = email.strip().lower()

        if not self._is_valid_email(normalized_email):
            raise ValueError("Please enter a valid email address.")

        if self.users.get_by_email(normalized_email) is not None:
            raise ValueError("An account with this email already exists.")

        password_hash = hash_password(password)

        try:
            return self.users.create(normalized_email, password_hash)
        except IntegrityError:
            raise ValueError("An account with this email already exists.") from None

    def authenticate(self, email: str, password: str) -> UserRecord | None:
        """Authenticates an active user using email and password."""
        normalized_email = email.strip().lower()

        if not self._is_valid_email(normalized_email):
            return None

        user = self.users.get_by_email(normalized_email)

        if user is None or not user.is_active:
            return None

        if not verify_password(password, user.password_hash):
            return None

        return user

    @staticmethod
    def _is_valid_email(email: str) -> bool:
        """Validates an email using a practical provider-compatible format."""
        if len(email) > 254:
            return False

        local, separator, domain = email.partition("@")

        if not separator or not local or not domain:
            return False

        if len(local) > 64 or len(domain) > 253:
            return False

        return EMAIL_PATTERN.fullmatch(email) is not None
