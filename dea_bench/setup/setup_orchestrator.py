"""
Setup orchestrator — coordinates task setup based on the environment.

Dispatches to environment-specific setup functions, then runs the task's
own setup.sh script.
"""

from typing import Dict, Any

from dea_bench.setup.base_setup import setup_base_files
from dea_bench.setup.duckdb_setup import setup_duckdb
from dea_bench.setup.postgres_setup import setup_postgres
from dea_bench.utils.logger import log_harness_info
from dea_bench.harness_models import PluginSet


class SetupOrchestrator:
    def __init__(
        self,
        logger=None,
        terminal=None,
        session=None,
        file_diff_handler=None,
        trial_handler=None,
        plugin_set: PluginSet | None = None,
    ):
        self.logger = logger
        self.terminal = terminal
        self.session = session
        self.file_diff_handler = file_diff_handler
        self.trial_handler = trial_handler
        self.plugin_set = plugin_set

    def setup_task(self, task_id: str, variant: Dict[str, Any]) -> bool:
        log_harness_info(self.logger, task_id, "setup", "Starting task setup...")

        environment = variant.get("environment", "duckdb")

        if environment == "postgres" or environment == "airflow-postgres":
            log_harness_info(self.logger, task_id, "setup", "Setting up Postgres...")
            success, error_msg = setup_postgres(
                self.terminal, self.session, task_id, variant, self.trial_handler
            )
            if not success:
                log_harness_info(self.logger, task_id, "done", f"SETUP_FAILED - {error_msg}")
                return False

        elif environment == "duckdb":
            log_harness_info(self.logger, task_id, "setup", "Setting up DuckDB...")
            success, error_msg = setup_duckdb(
                self.terminal, self.session, variant, self.trial_handler
            )
            if not success:
                log_harness_info(self.logger, task_id, "done", f"SETUP_FAILED - {error_msg}")
                return False

        # Take snapshot before running task setup script
        if self.file_diff_handler:
            self.file_diff_handler.handle_phase_diffing(
                self.terminal.container, "setup", task_id, self.logger
            )

        # Run the task's own setup.sh
        log_harness_info(self.logger, task_id, "setup", "Running task setup script...")
        setup_base_files(self.terminal, self.session, task_id, variant, self.trial_handler)
        log_harness_info(self.logger, task_id, "setup", "Task setup complete.")

        # Take final snapshot after setup
        if self.file_diff_handler:
            self.file_diff_handler.handle_phase_diffing(
                self.terminal.container, "setup", task_id, self.logger
            )

        return True
