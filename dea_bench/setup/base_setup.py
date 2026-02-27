"""Base setup — runs the task's setup.sh script and copies setup files."""

from pathlib import Path

from dea_bench.utils.logger import log_harness_info


def setup_base_files(terminal, session, task_id: str, variant: dict, trial_handler) -> None:
    """Copy task files and run setup.sh inside the container."""
    # Copy the task's setup directory if it exists
    setup_dir = trial_handler.task_setup_dir_path
    if setup_dir.exists():
        terminal.copy_to_container(
            paths=[setup_dir],
            container_dir="/app",
        )

    # Copy and run setup.sh if it exists
    setup_script = trial_handler.task_setup_script_path
    if setup_script.exists():
        terminal.copy_to_container(
            paths=[setup_script],
            container_dir="/app",
            container_filename="setup.sh",
        )
        terminal.container.exec_run("chmod +x /app/setup.sh")

        log_harness_info(None, task_id, "setup", "Running setup.sh...")
        session.send_keys(
            ["bash /app/setup.sh", "Enter"],
            block=True,
            max_timeout_sec=120,
        )

    # Copy seeds if they exist
    seeds_dir = trial_handler.seeds_dir
    if seeds_dir.exists():
        terminal.copy_to_container(
            paths=[seeds_dir],
            container_dir="/app",
        )
