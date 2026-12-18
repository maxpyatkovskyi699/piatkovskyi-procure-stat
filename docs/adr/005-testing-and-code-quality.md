# ADR-005: Testing and Code Quality Strategy

- **Status:** Accepted
- **Date:** 2026-12-18

## Context

ProcureStat contains multiple architectural layers, external integrations, database operations, API endpoints, and a web interface.

The project requires automated quality checks to detect defects, prevent architectural regressions, and maintain code consistency during development.

## Decision

### Automated Testing

pytest is used as the primary testing framework.

The test suite includes:

- Unit tests for domain logic and services.
- Integration tests for persistence, API endpoints, and external adapters.
- End-to-end tests for critical web application workflows.

Playwright is used for browser-based end-to-end testing.

### Code Coverage

pytest-cov measures test coverage.

The minimum required coverage threshold is 70%.

Coverage reports are generated as part of the test execution.

### Linting and Formatting

Ruff is used for Python linting and code formatting.

Code must pass Ruff checks and formatting verification before integration.

### Static Type Checking

Mypy is configured in strict mode.

Type errors must be resolved rather than ignored without justification.

### Architecture Verification

Import Linter verifies architectural boundaries between application layers.

Vulture identifies potentially unused code and helps reduce unnecessary implementation.

### Continuous Integration

Automated checks are executed through GitHub Actions.

The CI pipeline verifies code quality and runs the automated test suite.

End-to-end tests are executed in a dedicated workflow with the required browser dependencies.

### Local Development

The Makefile provides common commands for installing dependencies, running tests, formatting code, and executing quality checks.

Developers should run `make check` before submitting changes. End-to-end tests should also be executed using `make test-e2e` when changes affect browser-based workflows.

## Consequences

### Positive

- Consistent code quality across contributions.
- Early detection of type errors and architectural violations.
- Automated regression testing.
- Browser-level verification of critical user workflows.
- Reduced risk of introducing unused or poorly structured code.

### Trade-offs

- Automated checks increase development and CI execution time.
- E2E tests require browser installation and additional maintenance.
- Coverage percentage alone does not guarantee test quality.
- Strict type checking requires additional annotations and maintenance.

## Alternatives Considered

- **Manual testing only:** rejected because it does not provide sufficient regression protection.
- **Linting without static type checking:** rejected because type checking catches additional classes of defects.
- **Unit tests without E2E tests:** rejected because browser workflows also require verification.
- **No coverage threshold:** rejected because a minimum threshold encourages continued automated test coverage.
