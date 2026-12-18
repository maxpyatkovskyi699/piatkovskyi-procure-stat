# ADR-004: Authentication and Authorization Strategy

- **Status:** Accepted
- **Date:** 2026-12-18

## Context

ProcureStat provides user-specific functionality, including account management, personal watchlists, and administrative operations.

The application requires a consistent authentication and authorization mechanism that protects user data and restricts privileged operations.

## Decision

### Authentication

The application uses session-based authentication.

Users can register accounts and authenticate using their email address and password.

### Password Security

Passwords are hashed using Argon2 through the pwdlib library.

Plain-text passwords must never be stored or logged.

### Session Management

Starlette SessionMiddleware is used to manage authenticated sessions.

The session signing key is supplied through environment configuration and must be kept secret.

Production deployments must use a strong session secret and enable HTTPS-only session cookies.

### Authorization

The application distinguishes between two roles:

- `user` - standard authenticated user.
- `admin` - user with access to administrative functionality.

Authorization checks are performed on protected operations and routes.

Administrative functionality must not rely solely on hiding interface elements.

### User Data Protection

Users may access and manage only their own profile and watchlist entries.

Administrative operations are restricted to users with the administrator role.

### Configuration and Secrets

Authentication-related secrets and security settings are managed through application configuration.

Secrets must not be committed to version control or exposed in application logs.

## Consequences

### Positive

- Passwords are stored using a modern password hashing algorithm.
- Session-based authentication is suitable for the server-rendered web interface.
- Role-based authorization separates ordinary and administrative privileges.
- User-specific data is protected by ownership checks.
- Security settings can be adjusted through environment configuration.

### Trade-offs

- Session management requires secure cookie configuration.
- Session signing keys must be managed during deployment.
- Authorization checks must be maintained consistently across protected routes.
- Session-based authentication is less suitable than token-based authentication for some external API clients.

## Alternatives Considered

- **Plain-text password storage:** rejected because it exposes credentials if the database is compromised.
- **JWT-only authentication:** not selected because the current application primarily uses a server-rendered web interface.
- **Single shared administrator password:** rejected because individual accounts and roles provide better access control.
- **Authorization based only on frontend visibility:** rejected because access restrictions must be enforced on the server.
