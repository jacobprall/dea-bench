"""DuckDB environment setup — copies database files into the container."""

from typing import Tuple

from dea_bench.utils.logger import log_harness_info


def setup_duckdb(
    terminal,
    session,
    variant: dict,
    trial_handler,
) -> Tuple[bool, str]:
    """Copy DuckDB database file into the container if one exists.

    Returns (success, error_message).
    """
    db_name = variant.get("db_name")
    if not db_name:
        return True, ""

    db_path = trial_handler.get_duckdb_file_path(db_name)
    if db_path.exists():
        terminal.copy_to_container(
            paths=[db_path],
            container_dir="/app",
            container_filename=f"{db_name}.duckdb",
        )
        log_harness_info(None, trial_handler.task_id, "setup", f"Copied DuckDB: {db_name}")
    else:
        log_harness_info(
            None, trial_handler.task_id, "setup",
            f"No DuckDB file found at {db_path}, starting fresh",
        )

    return True, ""
