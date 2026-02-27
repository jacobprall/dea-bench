"""Postgres environment setup — waits for Postgres and runs init SQL."""

from pathlib import Path
from typing import Tuple

from dea_bench.utils.logger import log_harness_info


def setup_postgres(
    terminal,
    session,
    task_id: str,
    variant: dict,
    trial_handler,
) -> Tuple[bool, str]:
    """Wait for Postgres to be healthy and run any init SQL.

    Returns (success, error_message).
    """
    log_harness_info(None, task_id, "setup", "Waiting for Postgres to be ready...")

    # Postgres healthcheck is in docker-compose, but we also verify from the client
    try:
        session.send_keys(
            [
                "until pg_isready -h ${PGHOST:-postgres} -U ${PGUSER:-dea_bench}; "
                "do sleep 1; done",
                "Enter",
            ],
            block=True,
            max_timeout_sec=30,
        )
    except TimeoutError:
        return False, "Postgres did not become ready within 30 seconds"

    # Run the shared init.sql if it exists
    init_sql = trial_handler.shared_environments_path / "postgres" / "init.sql"
    if init_sql.exists():
        terminal.copy_to_container(
            paths=[init_sql],
            container_dir="/tmp",
            container_filename="init.sql",
        )
        session.send_keys(
            ["psql -f /tmp/init.sql", "Enter"],
            block=True,
            max_timeout_sec=15,
        )

    log_harness_info(None, task_id, "setup", "Postgres is ready.")
    return True, ""
