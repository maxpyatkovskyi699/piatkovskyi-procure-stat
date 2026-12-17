from __future__ import annotations

from procure_stat.interfaces.api.schemas import ProblemDetails

ERROR_EXAMPLES = {
    422: {
        "validation_error": {
            "summary": "Validation error",
            "value": {
                "type": "urn:procure-stat:error:validation-error",
                "title": "Validation error",
                "status": 422,
                "detail": "Request validation failed",
                "errors": [
                    {
                        "type": "string_too_short",
                        "loc": ["body", "title"],
                        "msg": "String should have at least 1 character",
                        "input": "",
                        "ctx": {"min_length": 1},
                    }
                ],
            },
        },
    },
    404: {
        "not_found": {
            "summary": "Resource not found",
            "value": {
                "type": "urn:procure-stat:error:not-found",
                "title": "Resource not found",
                "status": 404,
                "detail": "Procurement was not found",
            },
        },
    },
    409: {
        "conflict": {
            "summary": "Resource conflict",
            "value": {
                "type": "urn:procure-stat:error:conflict",
                "title": "Resource conflict",
                "status": 409,
                "detail": "Procurement already exists",
            },
        },
    },
    500: {
        "internal_error": {
            "summary": "Internal server error",
            "value": {
                "type": "urn:procure-stat:error:internal-error",
                "title": "Internal server error",
                "status": 500,
                "detail": "Internal server error",
            },
        },
    },
    503: {
        "service_unavailable": {
            "summary": "Service unavailable",
            "value": {
                "type": "urn:procure-stat:error:service-unavailable",
                "title": "Service unavailable",
                "status": 503,
                "detail": "Storage unavailable",
            },
        },
    },
}


def _error_response(
    status_code: int,
    description: str,
) -> dict[str, object]:
    """Builds an OpenAPI response definition for a standardized API error."""
    return {
        "description": description,
        "content": {
            "application/problem+json": {
                "schema": ProblemDetails.model_json_schema(),
                "examples": ERROR_EXAMPLES[status_code],
            },
        },
    }


API_ERROR_RESPONSES: dict[int | str, dict[str, object]] = {
    422: _error_response(422, "Request validation failed."),
    500: _error_response(500, "Internal server error."),
    503: _error_response(503, "Storage unavailable."),
}

PROCUREMENT_NOT_FOUND_RESPONSE = _error_response(
    404,
    "The requested procurement does not exist.",
)

PROCUREMENT_CONFLICT_RESPONSE = _error_response(
    409,
    "A procurement with the same title and company already exists.",
)
