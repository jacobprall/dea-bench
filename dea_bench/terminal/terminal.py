"""Terminal management — spins up Docker containers with tmux sessions."""

import subprocess
import shutil
import tarfile
import io
from contextlib import contextmanager
from pathlib import Path

import docker

from dea_bench.terminal.tmux_session import TmuxSession
from dea_bench.terminal.docker_compose_manager import DockerComposeManager
from dea_bench.utils.logger import logger


class Terminal:
    def __init__(self, container, container_name: str):
        self.container = container
        self._container_name = container_name
        self._logger = logger.getChild(__name__)
        self._session_counter = 0

    def create_session(self, name: str) -> TmuxSession:
        """Create a new tmux session inside the container."""
        self._session_counter += 1
        session_name = f"{name}_{self._session_counter}"

        # Start tmux server if not running, then create session
        self.container.exec_run(f"tmux new-session -d -s {session_name}")
        self._logger.debug(f"Created tmux session: {session_name}")

        return TmuxSession(session_name, self._container_name)

    def copy_to_container(
        self,
        paths: Path | list[Path],
        container_dir: str,
        container_filename: str | None = None,
    ) -> None:
        """Copy files or directories into the container."""
        if isinstance(paths, Path):
            paths = [paths]

        # Ensure target directory exists
        self.container.exec_run(f"mkdir -p {container_dir}")

        for path in paths:
            if not path.exists():
                self._logger.warning(f"Path does not exist, skipping: {path}")
                continue

            # Create a tar archive in memory
            tar_stream = io.BytesIO()
            with tarfile.open(fileobj=tar_stream, mode="w") as tar:
                arcname = container_filename if container_filename else path.name
                tar.add(str(path), arcname=arcname)
            tar_stream.seek(0)

            self.container.put_archive(container_dir, tar_stream)
            self._logger.debug(f"Copied {path} -> {container_dir}/{container_filename or path.name}")


@contextmanager
def spin_up_terminal(
    client_container_name: str,
    client_image_name: str,
    docker_name_prefix: str,
    docker_compose_path: Path,
    sessions_path: Path | None = None,
    commands_path: Path | None = None,
    no_rebuild: bool = False,
    cleanup: bool = True,
    build_context_dir: Path | None = None,
    keep_alive: bool = False,
):
    """Context manager that starts Docker environment and yields a Terminal."""
    log = logger.getChild("spin_up_terminal")

    compose_mgr = DockerComposeManager(
        docker_compose_path=docker_compose_path,
        build_context_dir=build_context_dir,
        docker_name_prefix=docker_name_prefix,
        no_rebuild=no_rebuild,
    )

    try:
        # Bring up the environment
        compose_mgr.up(
            DEA_BENCH_TASK_DOCKER_CLIENT_CONTAINER_NAME=client_container_name,
            DEA_BENCH_TASK_DOCKER_CLIENT_IMAGE_NAME=client_image_name,
            DEA_BENCH_TASK_LOGS_PATH=str(sessions_path) if sessions_path else "/tmp/dea-bench-logs",
        )

        # Get the client container
        docker_client = docker.from_env()
        container = docker_client.containers.get(client_container_name)

        terminal = Terminal(container, client_container_name)
        yield terminal

    finally:
        if cleanup and not keep_alive:
            compose_mgr.down()
        elif keep_alive:
            log.info(f"Keeping containers alive for debugging: {docker_name_prefix}")
