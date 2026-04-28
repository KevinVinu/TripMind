"""
Structured application logger using Rich for colourful console output.
"""
import logging
import sys
from rich.logging import RichHandler
from core.config import LOG_LEVEL

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(message)s",
    datefmt="[%X]",
    handlers=[RichHandler(rich_tracebacks=True, markup=True)],
)

def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
