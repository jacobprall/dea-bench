"""Manages Docker Compose lifecycle for task environments."""

import os
import subprocess
from pathlib import Path

from dea_bench.utils.logger import logger


class DockerComposeManager:
    CONTAINER_TEST_DIR = Path("/tests")
    CONTAINER_SCRIPTS_DIR = Path("/scripts")
    CONTAINER_SEEDS_DIR = Path("/seeds")
    CONTAINER_SOLUTIONS_DIR = Path("/solutions")
    CONTAINER_LOGS_DIR = Path("/logs")

    def __init__(
        self,
        docker_compose_path: Path,
        build_context_dir: Path | None = None,
        docker_name_prefix: str = "dea-bench",
        no_rebuild: bool = False,
    ):
        self._docker_compose_path = docker_compose_path
        self._build_context_dir = build_context_dir
        self._docker_name_prefix = docker_name_prefix
        self._no_rebuild = no_rebuild
        self._logger = logger.getChild(__name__)

    @property
    def _repo_root(self) -> Path:
        return Path(__file__).parent.parent.parent

    def _get_env(self, **overrides) -> dict:
        env = os.environ.copy()
        env.update({
            "DEA_BENCH_REPO_ROOT": str(self._repo_root),
            "DEA_BENCH_TASK_PREFIX": self._docker_name_prefix,
            "DEA_BENCH_TASK_DOCKER_CLIENT_IMAGE_NAME": f"{self._docker_name_prefix}__client",
            "DEA_BENCH_TASK_DOCKER_CLIENT_CONTAINER_NAME": f"{self._docker_name_prefix}__client",
            "DEA_BENCH_TASK_LOGS_PATH": "/tmp/dea-bench-logs",
            "DEA_BENCH_CONTAINER_LOGS_PATH": str(self.CONTAINER_LOGS_DIR),
        })
        env.update(overrides)
        return env

    def up(self, **env_overrides) -> None:
        env = self._get_env(**env_overrides)
        cmd = ["docker", "compose", "-f", str(self._docker_compose_path), "up", "-d"]
        if not self._no_rebuild:
            cmd.append("--build")

        self._logger.debug(f"Starting environment: {' '.join(cmd)}")
        result = subprocess.run(cmd, env=env, capture_output=True, text=True)
        if result.returncode != 0:
            self._logger.error(f"docker compose up failed: {result.stderr}")
            raise RuntimeError(f"docker compose up failed: {result.stderr}")

    def down(self, volumes: bool = True) -> None:
        cmd = ["docker", "compose", "-f", str(self._docker_compose_path), "down"]
        if volumes:
            cmd.append("-v")

        self._logger.debug(f"Stopping environment: {' '.join(cmd)}")
        env = self._get_env()
        subprocess.run(cmd, env=env, capture_output=True, text=True)

    def get_client_container_name(self) -> str:
        return f"{self._docker_name_prefix}__client"
