import logging
from rich.console import Console
from rich.logging import RichHandler

logger = logging.getLogger("dea_bench")
logger.setLevel(logging.DEBUG)

console = Console()


def log_harness_info(
    log: logging.Logger | None,
    task_id: str,
    phase: str,
    message: str,
) -> None:
    """Structured log line for harness events."""
    formatted = f"[{task_id}] [{phase}] {message}"
    if log:
        log.info(formatted)
    else:
        logger.info(formatted)


def initialize_dynamic_logging(task_ids: list[str]) -> None:
    """Placeholder for Rich-based dynamic table logging."""
    pass
