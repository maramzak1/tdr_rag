"""
Logger structuré pour le système Agentic RAG.
Support JSON (production) et texte coloré (développement).
"""

import logging
import sys
import json
import time
from datetime import datetime
from typing import Any, Dict, Optional
from pathlib import Path


class JSONFormatter(logging.Formatter):
    """Formatter JSON structuré pour la production."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)

        # Ajouter les champs extra
        for key, value in record.__dict__.items():
            if key not in {
                "name", "msg", "args", "levelname", "levelno",
                "pathname", "filename", "module", "exc_info",
                "exc_text", "stack_info", "lineno", "funcName",
                "created", "msecs", "relativeCreated", "thread",
                "threadName", "processName", "process", "message",
            }:
                log_obj[key] = value

        return json.dumps(log_obj, ensure_ascii=False, default=str)


class ColoredFormatter(logging.Formatter):
    """Formatter coloré pour le développement."""

    COLORS = {
        "DEBUG": "\033[36m",    # cyan
        "INFO": "\033[32m",     # vert
        "WARNING": "\033[33m",  # jaune
        "ERROR": "\033[31m",    # rouge
        "CRITICAL": "\033[35m", # magenta
    }
    RESET = "\033[0m"
    BOLD = "\033[1m"

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, self.RESET)
        level = f"{color}{self.BOLD}{record.levelname:<8}{self.RESET}"
        ts = datetime.fromtimestamp(record.created).strftime("%H:%M:%S.%f")[:-3]
        name = f"\033[90m{record.name}\033[0m"
        msg = record.getMessage()

        line = f"{ts} {level} {name} | {msg}"

        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)

        return line


def get_logger(name: str, log_format: str = "text", level: str = "INFO",
               log_file: Optional[Path] = None) -> logging.Logger:
    """
    Crée et configure un logger.

    Args:
        name: Nom du logger (ex: "app.agents.rag")
        log_format: "json" pour production, "text" pour dev
        level: Niveau de log
        log_file: Optionnel — chemin vers un fichier de log

    Returns:
        Logger configuré
    """
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger  # déjà configuré

    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Handler console
    console_handler = logging.StreamHandler(sys.stdout)
    if log_format == "json":
        console_handler.setFormatter(JSONFormatter())
    else:
        console_handler.setFormatter(ColoredFormatter())
    logger.addHandler(console_handler)

    # Handler fichier optionnel
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(JSONFormatter())  # toujours JSON en fichier
        logger.addHandler(file_handler)

    logger.propagate = False
    return logger


class TimedLogger:
    """Context manager pour mesurer et logguer la durée d'une opération."""

    def __init__(self, logger: logging.Logger, operation: str, **kwargs: Any):
        self.logger = logger
        self.operation = operation
        self.kwargs = kwargs
        self.start: float = 0.0

    def __enter__(self) -> "TimedLogger":
        self.start = time.perf_counter()
        self.logger.debug(f"[START] {self.operation}", extra=self.kwargs)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        duration_ms = (time.perf_counter() - self.start) * 1000
        if exc_type:
            self.logger.error(
                f"[FAIL]  {self.operation} — {duration_ms:.1f}ms — {exc_val}",
                extra={**self.kwargs, "duration_ms": duration_ms}
            )
        else:
            self.logger.info(
                f"[DONE]  {self.operation} — {duration_ms:.1f}ms",
                extra={**self.kwargs, "duration_ms": duration_ms}
            )


# Logger racine de l'application
def setup_app_logging(log_format: str = "text", level: str = "INFO",
                      logs_dir: Optional[Path] = None) -> None:
    """Configure le logging global de l'application."""
    root = logging.getLogger("app")
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    if not root.handlers:
        handler = logging.StreamHandler(sys.stdout)
        if log_format == "json":
            handler.setFormatter(JSONFormatter())
        else:
            handler.setFormatter(ColoredFormatter())
        root.addHandler(handler)

    # Réduire le bruit des bibliothèques tierces
    for noisy in ["httpx", "httpcore", "urllib3", "chromadb", "sentence_transformers"]:
        logging.getLogger(noisy).setLevel(logging.WARNING)