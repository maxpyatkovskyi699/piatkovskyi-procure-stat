# ADR-002: Database and Persistence Strategy

- **Status:** Accepted
- **Date:** 2026-12-18

## Context

ProcureStat stores procurement records, user accounts, and watchlist entries. The application requires a consistent persistence strategy that supports reliable data access, schema evolution, and automated testing.

## Decision

### ORM and Database Access

SQLAlchemy 2.x is used as the ORM and database access layer.

Database operations are encapsulated in repository classes. Application services depend on repository abstractions rather than directly accessing database models or sessions.

### Database Engine

SQLite is the default database engine for local development and lightweight deployments.

The current persistence implementation targets SQLite. Using another SQLAlchemy-supported database engine may require changes to database configuration, connection handling, and database-specific behavior.

### Schema Migrations

Alembic manages database schema changes.

All production schema changes must be introduced through version-controlled migration scripts. Automatic schema creation is not a replacement for migrations.

### Transactions and Sessions

Database sessions are managed through explicit session lifecycle management and dependency injection.

Transactions should be scoped to individual application operations to prevent unintended persistence of partial changes.

### Query Optimization

Database indexes are introduced for frequently filtered, searched, joined, or sorted columns.

Query performance should be evaluated using actual query plans and benchmarks rather than assumptions.

### Testing

Persistence components are tested using isolated test databases and fixtures.

Tests should verify repository behavior, transaction handling, relationships, and migration compatibility where applicable.

## Consequences

### Positive

- Centralized and consistent data access.
- Controlled database schema evolution.
- Reduced coupling between application services and database implementation.
- Easier testing and potential database engine replacement.
- Improved query performance through targeted indexing.

### Trade-offs

- Repository abstractions introduce additional code.
- Migrations require maintenance and review.
- SQLite has limitations for concurrent writes and large-scale deployments.
- Database-specific behavior may require additional testing when changing engines.

## Alternatives Considered

- **Direct database access from route handlers:** rejected because it couples presentation logic to persistence.
- **SQLAlchemy without repositories:** rejected because it would make application services more dependent on ORM details.
- **Automatic schema creation in production:** rejected as a replacement for controlled migrations.
- **PostgreSQL as the default engine:** deferred until deployment requirements justify the additional infrastructure.
