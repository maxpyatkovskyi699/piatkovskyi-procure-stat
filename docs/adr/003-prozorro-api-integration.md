# ADR-003: Prozorro API Integration and Data Ingestion

- **Status:** Accepted
- **Date:** 2026-12-18

## Context

ProcureStat retrieves public procurement data from the Prozorro platform. The integration must handle network failures, API limitations, large data volumes, and inconsistent external responses.

## Decision

### API Integration

The application integrates with the Prozorro Public API using its configured base URL.

HTTP communication is implemented using `httpx`, with asynchronous requests used where concurrent data retrieval is beneficial.

### Configuration

API connection parameters are managed through application settings, including:

- API base URL.
- Request timeout.
- Requests per second limit.
- Maximum number of pages per synchronization.
- Optional API authentication token.

Sensitive credentials must be provided through environment variables or other secure configuration mechanisms and must never be committed to version control.

### Rate Limiting

Outgoing requests are subject to a configurable rate limit to avoid excessive API traffic and respect external service constraints.

### Error Handling and Retries

Network errors, timeouts, and transient server failures are handled explicitly.

Retry logic is limited to appropriate transient failures and uses bounded attempts with backoff.

Permanent client errors and invalid responses must not be retried indefinitely.

### Pagination

Data retrieval supports paginated API responses.

Synchronization limits are configurable to control resource consumption and execution time.

### Data Validation and Normalization

External API responses are validated and converted into internal domain representations before persistence.

The domain layer remains independent of Prozorro-specific response structures.

Invalid or incomplete records are handled without silently corrupting valid stored data.

### Persistence

Retrieved records are stored through the persistence layer.

Batch operations are used where appropriate to reduce database overhead when importing large datasets.

## Consequences

### Positive

- External API details are isolated from business logic.
- Network failures are handled in a controlled manner.
- Configurable limits help manage API load and resource consumption.
- Validation protects internal models from malformed external data.
- Batch persistence improves ingestion efficiency.

### Trade-offs

- Retry and rate-limiting mechanisms add implementation complexity.
- External API changes may require adapter updates.
- Synchronization limits can delay the collection of large datasets.
- Asynchronous execution requires careful management of concurrency and resources.

## Alternatives Considered

- **Direct API calls from route handlers:** rejected because it couples presentation logic to the external service.
- **Synchronous requests only:** not selected because asynchronous HTTP operations can improve throughput for concurrent retrieval.
- **Unbounded retries:** rejected because they can overload the external API and delay failure handling.
- **Persisting raw API responses directly as domain objects:** rejected because external response formats should not define internal business models.
