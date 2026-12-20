from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any, Literal, Protocol, runtime_checkable

from procure_stat.domain.models import Procurement
from procure_stat.domain.read_models import ProcurementRecord, UserRecord


class Source(Protocol):
    """Anything that provides raw records to the pipeline."""

    name: str

    def read(self) -> Iterator[dict[str, Any]]:
        """Returns an iterator of raw record dictionaries from the source."""
        ...


@runtime_checkable
class ProcurementSink(Protocol):
    """Minimal sink interface: supports only single-record and batch writes."""

    def add_many(self, records: Iterable[Procurement]) -> int:
        """Stores a batch of domain records and returns the number of inserted items."""
        ...


@runtime_checkable
class ProcurementRepository(ProcurementSink, Protocol):
    """Full repository: writing, reading, searching, and aggregation operations for the API."""

    def add(self, item: Procurement) -> None:
        """Stores a single domain procurement record."""
        ...

    def add_one(self, item: Procurement) -> ProcurementRecord:
        """Stores a single domain record and returns its persisted representation."""
        ...

    def count(self) -> int:
        """Returns the total number of records."""
        ...

    def get(self, record_id: str) -> ProcurementRecord | None:
        """Returns a record by its identifier, or `None` if no matching record is found."""
        ...

    def search(
        self,
        procurement: str | None = None,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
        max_amount: float | None = None,
        sort_by: Literal["id", "amount", "title"] = "id",
        sort_order: Literal["asc", "desc"] = "asc",
        limit: int = 20,
        offset: int = 0,
    ) -> list[ProcurementRecord]:
        """Searches records using text filters, sorting, limit, and offset."""
        ...

    def count_matching(
        self,
        procurement: str | None = None,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
        max_amount: float | None = None,
    ) -> int:
        """Returns the number of records matching the filters."""
        ...

    def by_company(self, company: str) -> list[Procurement]:
        """Returns procurements for a specific contracting company."""
        ...

    def top_companies(self, limit: int = 10) -> list[tuple[str, int]]:
        """Returns the top companies ranked by the number of procurements."""
        ...

    def top_categories(self, limit: int = 10) -> list[tuple[str, int]]:
        """Returns the top categories ranked by the number of procurements."""
        ...

    def average_amount(self) -> float:
        """Returns the average procurement amount."""
        ...

    def total_amount(self) -> float:
        """Returns the total amount of all procurements."""
        ...

    def count_companies(self) -> int:
        """Returns the number of unique companies."""
        ...

    def count_categories(self) -> int:
        """Returns the number of unique non-null categories."""
        ...


@runtime_checkable
class UserRepository(Protocol):
    """Repository interface for user account persistence."""

    def get_by_id(self, user_id: str) -> UserRecord | None:
        """Returns a user by identifier."""
        ...

    def get_by_email(self, email: str) -> UserRecord | None:
        """Returns a user by normalized email address."""
        ...

    def create(self, email: str, password_hash: str) -> UserRecord:
        """Creates a regular active user account."""
        ...

    def list_users(self, limit: int = 50, offset: int = 0) -> list[UserRecord]:
        """Returns users ordered by creation date, newest first."""
        ...

    def count(self) -> int:
        """Returns the total number of registered users."""
        ...


@runtime_checkable
class WatchlistRepository(Protocol):
    """Repository interface for user-specific procurement watchlists."""

    def add(self, user_id: str, procurement_id: str) -> bool:
        """Adds a procurement and returns whether it was newly inserted."""
        ...

    def remove(self, user_id: str, procurement_id: str) -> bool:
        """Removes a procurement and returns whether it existed."""
        ...

    def list_for_user(self, user_id: str) -> list[ProcurementRecord]:
        """Returns all procurements saved by a user."""
        ...

    def contains(self, user_id: str, procurement_id: str) -> bool:
        """Checks whether a procurement is saved by a user."""
        ...

    def count_for_user(self, user_id: str) -> int:
        """Returns the number of procurements saved by a user."""
        ...
