# ADR-001: Architecture and Technology Stack

- **Status:** Accepted
- **Date:** 2026-12-18

## Context

ProcureStat is an analytical system for monitoring and analyzing public procurement data from the Prozorro platform.

The project requires a maintainable architecture that supports data ingestion, persistence, analytical processing, API access, and a web interface. The solution should also be testable, extensible, and suitable for containerized deployment.

## Decision

The project uses the following architecture and technology stack.

### Application Architecture

The application follows a layered architecture:

- `domain` — core business models, rules, and exceptions.
- `services` — application use cases and business workflows.
- `adapters` — external integrations, persistence, and file operations.
- `interfaces` — API and web presentation layers.

Dependencies are directed inward. The domain layer does not depend on infrastructure or presentation layers.

### Backend

- Python 3.12 or newer.
- FastAPI for HTTP API and application routing.
- Pydantic for data validation and settings management.
- SQLAlchemy 2.x for database access.
- Alembic for database schema migrations.

### Data Storage

SQLite is used as the default database for local development and lightweight deployments.

SQLAlchemy provides an abstraction that can facilitate migration to alternative database engines. Such a migration would require additional configuration, compatibility checks, and testing.

### Web Interface

- Jinja2 for server-side HTML rendering.
- SCSS for maintainable stylesheets.
- JavaScript for client-side interactions.

### Deployment

Docker is used to package the application and its runtime dependencies.

Docker Compose is used for local container orchestration and deployment configuration.

### Quality Assurance

- pytest for automated testing.
- Ruff for linting and formatting.
- Mypy for static type checking.
- Import Linter for architecture boundary verification.
- Vulture for unused code detection.

## Consequences

### Positive

- Clear separation of responsibilities.
- Easier unit and integration testing.
- Infrastructure can be replaced without rewriting business logic.
- Consistent development and deployment environments.
- Automated checks help prevent architectural regressions.

### Trade-offs

- More initial structure and configuration than a single-module application.
- Additional maintenance of migrations, dependencies, and quality checks.
- SQLite may require replacement when deployment scale or concurrent write requirements increase.

## Alternatives Considered

- **Monolithic single-layer structure:** rejected because it would tightly couple business logic, persistence, and presentation.
- **Direct SQL without an ORM:** not selected because SQLAlchemy provides a consistent persistence abstraction.
- **Client-side-only frontend:** not selected because server-side rendering with Jinja2 is sufficient for the current project scope.
- **PostgreSQL as the default database:** deferred to a future deployment requirement; the current default remains SQLite.
