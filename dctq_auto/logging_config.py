"""Centralized file logging for the desktop application."""

from __future__ import annotations

import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

TRACE_LEVEL = 5
logging.addLevelName(TRACE_LEVEL, "TRACE")
logging.addLevelName(logging.WARNING, "WARN")
logging.addLevelName(logging.ERROR, "ERRO")


def _trace(self: logging.Logger, message, *args, **kwargs) -> None:
    if self.isEnabledFor(TRACE_LEVEL):
        self._log(TRACE_LEVEL, message, args, **kwargs)


if not hasattr(logging.Logger, "trace"):
    logging.Logger.trace = _trace



def _log_format(
    self: logging.Logger,
    level: int,
    serial: str,
    account: str,
    label: str,
    action: str,
) -> None:
    self.log(level, "[%s] [%s] | %s - %s", serial, account, label, action)


if not hasattr(logging.Logger, "log_format"):
    logging.Logger.log_format = _log_format


def configure_logging(log_dir: str | Path) -> Path:
    """Configure UTF-8 daily log files and remove all console handlers."""
    directory = Path(log_dir)
    directory.mkdir(parents=True, exist_ok=True)
    log_path = directory / "dctq-auto.log"

    root = logging.getLogger()
    for handler in root.handlers[:]:
        root.removeHandler(handler)
        try:
            handler.close()
        except Exception:
            pass

    root.setLevel(logging.INFO)
    file_handler = TimedRotatingFileHandler(
        log_path,
        when="midnight",
        interval=1,
        backupCount=14,
        encoding="utf-8",
        delay=True,
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s.%(msecs)03d %(levelname)-5s %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root.addHandler(file_handler)
    return log_path
