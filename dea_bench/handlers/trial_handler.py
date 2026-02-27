"""Trial handler — manages paths, task config, and state for a single trial."""

import json
from enum import Enum
from importlib.resources import files
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from dea_bench.parsers.parser_factory import ParserFactory
from dea_bench.utils.logger import logger
from dea_bench.harness_models import VariantConfig, SolutionSeedConfig
from dea_bench.config import config


class TaskPrompt(BaseModel):
    key: str = Field(default="base")
    prompt: str


class TaskDifficulty(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    UNKNOWN = "unknown"


class Task(BaseModel):
    prompts: list[TaskPrompt]
    author_name: str
    author_email: str
    difficulty: TaskDifficulty
    tags: list[str] = Field(default=[])

    # Timeouts
    max_agent_timeout_sec: float = Field(
        default_factory=lambda: config.default_agent_timeout_sec,
    )
    max_test_timeout_sec: float = Field(
        default_factory=lambda: config.default_test_timeout_sec,
    )

    # Task config
    run_tests_in_same_shell: bool = Field(default=False)
    variants: list[VariantConfig] = Field(default_factory=list)
    solution_seeds: list[str | dict] = Field(default=[])
    test_setup: str | None = Field(default=None)
    file_diff_exclude_paths: list[str] | None = Field(default=None)

    @property
    def task_prompt_dict(self) -> dict[str, str]:
        return {task.key: task.prompt for task in self.prompts}

    def get_solution_seed_configs(self) -> list[SolutionSeedConfig]:
        configs = []
        for item in self.solution_seeds:
            if isinstance(item, str):
                configs.append(SolutionSeedConfig(table_name=item))
            elif isinstance(item, dict):
                configs.append(SolutionSeedConfig.model_validate(item))
        return configs

    @classmethod
    def from_yaml(cls, path: Path) -> "Task":
        data = yaml.safe_load(path.read_text())
        return cls.model_validate(data)


class TrialHandler:
    def __init__(
        self,
        trial_name: str,
        input_path: Path,
        output_path: Path | None = None,
        task_key: str = "base",
        variant_config: dict | None = None,
        agent_name=None,
    ):
        self.trial_name = trial_name
        self.input_path = input_path
        self.output_path = output_path
        self.task_key = task_key
        self.variant_config = variant_config or {}
        self.agent_name = agent_name

        self._logger = logger.getChild(__name__)
        self.task = Task.from_yaml(self._task_config_path)

        environment = self.variant_config.get("environment", "duckdb")
        self.parser = ParserFactory.get_parser(environment, task_name=self.task_id)

        if self.output_path is not None:
            self._task_output_path.mkdir(parents=True, exist_ok=True)
            self._panes_path.mkdir(parents=True, exist_ok=True)
            self.sessions_path.mkdir(parents=True, exist_ok=True)
            self.agent_logging_dir.mkdir(parents=True, exist_ok=True)

    @property
    def task_id(self) -> str:
        if self.task_key != "base":
            return f"{self.input_path.name}.{self.task_key}"
        return self.input_path.name

    @property
    def _task_config_path(self) -> Path:
        return self.input_path / "task.yaml"

    @property
    def task_prompt(self) -> str:
        if self.task_key not in self.task.task_prompt_dict:
            available_keys = ", ".join(self.task.task_prompt_dict.keys())
            raise ValueError(
                f"Task key '{self.task_key}' not found. Available: {available_keys}"
            )
        return self.task.task_prompt_dict[self.task_key]

    # --- Docker naming ---

    @property
    def docker_image_prefix(self) -> str:
        return f"dea-bench__{self.task_id}".replace(".", "-")

    @property
    def client_container_name(self) -> str:
        return f"{self.trial_name}__client".replace(".", "-")

    @property
    def client_image_name(self) -> str:
        return f"{self.docker_image_prefix}__client"

    # --- Shared paths ---

    @property
    def _shared_path(self) -> Path:
        return Path(__file__).parent.parent.parent / "shared"

    @property
    def shared_environments_path(self) -> Path:
        return self._shared_path / "environments"

    @property
    def shared_scripts_path(self) -> Path:
        return self._shared_path / "scripts"

    @property
    def shared_databases_path(self) -> Path:
        return self._shared_path / "databases"

    @property
    def _defaults_path(self) -> Path:
        return self._shared_path / "defaults"

    # --- Docker compose ---

    @property
    def docker_compose_path(self) -> Path:
        # Task-specific docker-compose takes priority
        task_compose = self.input_path / "docker-compose.yaml"
        if task_compose.exists():
            return task_compose

        # Otherwise use the environment's docker-compose
        environment = self.variant_config.get("environment", "duckdb")
        return self.shared_environments_path / environment / "docker-compose.yaml"

    # --- Task file paths ---

    @property
    def test_dir(self) -> Path:
        return self.input_path / "tests"

    @property
    def seeds_dir(self) -> Path:
        return self.input_path / "seeds"

    @property
    def solutions_dir(self) -> Path:
        return self.input_path / "solutions"

    @property
    def task_setup_script_path(self) -> Path:
        return self.input_path / "setup.sh"

    @property
    def task_setup_dir_path(self) -> Path:
        return self.input_path / "setup"

    @property
    def run_tests_path(self) -> Path:
        task_run_tests = self.input_path / "run-tests.sh"
        if task_run_tests.exists():
            return task_run_tests
        return self._defaults_path / "run-tests.sh"

    @property
    def solution_path(self) -> Path:
        for name in ("solution.sh", "solution.yaml"):
            path = self.input_path / name
            if path.exists():
                return path
        raise FileNotFoundError(f"No solution file found for task {self.task_id}")

    # --- Output paths ---

    @property
    def _task_output_path(self) -> Path:
        if self.output_path is None:
            raise ValueError("Output path is not set")
        return self.output_path / self.task_id / self.trial_name

    @property
    def sessions_path(self) -> Path:
        return self._task_output_path / "sessions"

    @property
    def _panes_path(self) -> Path:
        return self._task_output_path / "panes"

    @property
    def pre_agent_pane_path(self) -> Path:
        return self._panes_path / "pre-agent.txt"

    @property
    def agent_pane_path(self) -> Path:
        return self._panes_path / "agent.txt"

    @property
    def post_agent_pane_path(self) -> Path:
        return self._panes_path / "post-agent.txt"

    @property
    def commands_path(self) -> Path:
        return self._task_output_path / "commands.txt"

    @property
    def results_path(self) -> Path:
        return self._task_output_path / "results.json"

    @property
    def agent_logging_dir(self) -> Path:
        return self._task_output_path / "agent-logs"

    # --- Database helpers ---

    def get_duckdb_file_path(self, db_name: str) -> Path:
        return (self.shared_databases_path / "duckdb" / f"{db_name}.duckdb").resolve()
