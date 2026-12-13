"""Application exception hierarchy: one base exception and several specific subclasses."""

from __future__ import annotations


class ProcureStatError(Exception):
    """Base application exception."""


class SourceError(ProcureStatError):
    """Data source error: file, network, or format issue."""


class ParseError(SourceError):
    """The record could not be parsed."""


class ConfigError(ProcureStatError):
    """Invalid application configuration."""


class StorageError(ProcureStatError):
    """Storage error: connection, schema, or transaction issue."""


class UnsupportedFormatError(SourceError):
    """Raised when the file format is not supported."""

    def __init__(self, suffix: str) -> None:
        super().__init__(f"unsupported file type: {suffix}")
        self.suffix = suffix
