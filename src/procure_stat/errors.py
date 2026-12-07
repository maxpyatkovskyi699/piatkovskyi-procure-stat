"""Ієрархія винятків застосунку: один корінь, кілька конкретних нащадків."""

from __future__ import annotations


class ProcureStatError(Exception):
    """Базовий виняток застосунку."""


class SourceError(ProcureStatError):
    """Проблема з джерелом даних: файл, мережа, формат."""


class ParseError(SourceError):
    """Запис не вдалося розібрати."""


class ConfigError(ProcureStatError):
    """Некоректна конфігурація застосунку."""


class StorageError(ProcureStatError):
    """Проблема зі сховищем: підключення, схема, транзакція."""


class UnsupportedFormatError(SourceError):
    """Виникає, коли формат файлу не підтримується."""

    def __init__(self, suffix: str) -> None:
        super().__init__(f"unsupported file type: {suffix}")
        self.suffix = suffix
