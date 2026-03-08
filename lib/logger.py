"""
lib/logger.py — JSONL structured logger with rotation.
Each log entry: {"ts": ..., "level": ..., "msg": ..., "data": {...}}
"""

import json
import logging
import logging.handlers
import sys
from datetime import datetime, timezone
from pathlib import Path

# Lazy import config to avoid circular issues — resolve log path manually
_LOG_FILE = Path(__file__).parent.parent / "workspace" / "nova.log"


class _JsonlFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "msg": record.getMessage(),
            "data": getattr(record, "data", {}),
        }
        return json.dumps(entry)


def _build_logger() -> logging.Logger:
    logger = logging.getLogger("nova")
    if logger.handlers:
        return logger  # already configured

    logger.setLevel(logging.DEBUG)

    # Ensure workspace dir exists
    _LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Rotating file handler — JSONL
    file_handler = logging.handlers.RotatingFileHandler(
        _LOG_FILE,
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(_JsonlFormatter())

    # Stdout handler — plain text at INFO level
    class _PlainFormatter(logging.Formatter):
        def format(self, record: logging.LogRecord) -> str:
            ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
            data = getattr(record, "data", {})
            suffix = f" | {data}" if data else ""
            return f"[{ts}] {record.levelname:<8} {record.getMessage()}{suffix}"

    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setLevel(logging.INFO)
    stdout_handler.setFormatter(_PlainFormatter())

    logger.addHandler(file_handler)
    logger.addHandler(stdout_handler)
    return logger


_logger = _build_logger()


def _log(level: int, msg: str, data: dict) -> None:
    record = _logger.makeRecord(
        _logger.name, level, "(nova)", 0, msg, (), None
    )
    record.data = data
    _logger.handle(record)


def info(msg: str, **data) -> None:
    _log(logging.INFO, msg, data)


def warning(msg: str, **data) -> None:
    _log(logging.WARNING, msg, data)


def error(msg: str, **data) -> None:
    _log(logging.ERROR, msg, data)


def debug(msg: str, **data) -> None:
    _log(logging.DEBUG, msg, data)
