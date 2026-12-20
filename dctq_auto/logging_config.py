"""Centralized file logging for the desktop application."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

TRACE_LEVEL = 5
logging.addLevelName(TRACE_LEVEL, "TRACE")
logging.addLevelName(logging.WARNING, "WARN")
logging.addLevelName(logging.ERROR, "ERRO")
_LOG_LEVELS = {
    "trace": TRACE_LEVEL,
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
    "critical": logging.CRITICAL,
}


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


class _TruncatingRotatingFileHandler(RotatingFileHandler):
    """Clear the active log when it reaches its size limit, without backups."""

    def doRollover(self) -> None:
        if self.stream:
            self.stream.close()
            self.stream = None

        with open(self.baseFilename, "w", encoding=self.encoding):
            pass

        if not self.delay:
            self.stream = self._open()


def configure_logging(log_dir: str | Path, level: str | int = "info") -> Path:
    """Configure a size-limited UTF-8 log file and remove all console handlers."""
    if isinstance(level, str):
        normalized_level = level.strip().lower()
        if normalized_level not in _LOG_LEVELS:
            raise ValueError(f"Mức log không hợp lệ: {level}")
        level = _LOG_LEVELS[normalized_level]

    directory = Path(log_dir)
    directory.mkdir(parents=True, exist_ok=True)
    log_path = directory / "dctq-auto.log"

    # Tắt hoàn toàn log nội bộ từ Pillow (PIL).
    logging.getLogger("PIL").setLevel(logging.CRITICAL + 1)

    root = logging.getLogger()
    for handler in root.handlers[:]:
        root.removeHandler(handler)
        try:
            handler.close()
        except Exception:
            pass

    root.setLevel(level)
    file_handler = _TruncatingRotatingFileHandler(
        log_path,
        maxBytes=50 * 1024 * 1024,
        backupCount=0,
        encoding="utf-8",
        delay=True,
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s.%(msecs)03d %(levelname)-5s %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root.addHandler(file_handler)
    return log_path
