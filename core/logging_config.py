"""
core/logging_config.py — central logging configuration for RENCORA.

Replaces the previously scattered print(f"[module] ...") calls with a
uniform logging setup:
  - Console: short format, INFO and higher
  - File (logs/rencora.log): verbose format incl. timestamp, DEBUG and
    higher, with rotation (5 MB per file, 3 backups) so the log file does
    not grow unbounded.

Usage in every module:

    from core.logging_config import get_logger
    log = get_logger(__name__)
    log.info("Something happened")
    log.error("Something went wrong: %s", exc)

Migration from existing code:
    print(f"[open_app] Blocked: {app_name!r}")
    -> log.warning("Blocked: %r", app_name)

Note: this module sets up the root logging once (idempotent -
calling setup_logging() multiple times does not attach duplicate handlers).
Migrating the ~190 existing print(...) calls in actions/*.py to log.* is a
purely mechanical follow-up task and not yet done everywhere - the module
itself is ready to use immediately.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent
_LOG_DIR = _BASE_DIR / "logs"
_LOG_FILE = _LOG_DIR / "rencora.log"

_CONFIGURED = False


def setup_logging(level: int = logging.DEBUG) -> None:
    """Sets up console and file handlers on the root logger. Idempotent."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    _LOG_DIR.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(level)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter("[%(name)s] %(message)s"))

    file_handler = logging.handlers.RotatingFileHandler(
        _LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)-8s %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )

    root.addHandler(console_handler)
    root.addHandler(file_handler)
    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Returns a logger and ensures setup_logging() has already run
    (done automatically on the first call)."""
    if not _CONFIGURED:
        setup_logging()
    return logging.getLogger(name)
