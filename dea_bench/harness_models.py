"""Data models for DEA-Bench harness."""

import uuid
from enum import Enum
from typing import Any, List, Optional
from pathlib import Path
from collections import defaultdict

import yaml
import numpy as np
from pydantic import BaseModel, Field, computed_field

from dea_bench.parsers.base_parser import UnitTestStatus


class FailureMode(Enum):
    UNSET = "unset"
    NONE = "none"
    UNKNOWN = "unknown"
    SETUP_FAILED = "setup_failed"
    SETUP_TIMEOUT = "setup_timeout"
    AGENT_SETUP_TIMEOUT = "agent_setup_timeout"
    AGENT_TIMEOUT = "agent_timeout"
    TEST_TIMEOUT = "test_timeout"
    UNKNOWN_AGENT_ERROR = "unknown_agent_error"
    UNKNOWN_HARNESS_ERROR = "unknown_harness_error"
    HARNESS_PANIC = "harness_panic"
    PARSE_ERROR = "parse_error"
    FATAL_LLM_PARSE_ERROR = "fatal_llm_parse_error"
    CONTEXT_LENGTH_EXCEEDED = "context_length_exceeded"
    QUOTA_EXCEEDED = "quota_exceeded"
    BREAKPOINT = "breakpoint"

    def is_error(self) -> bool:
        return self in {
            FailureMode.SETUP_FAILED,
            FailureMode.SETUP_TIMEOUT,
            FailureMode.AGENT_SETUP_TIMEOUT,
            FailureMode.AGENT_TIMEOUT,
            FailureMode.TEST_TIMEOUT,
            FailureMode.UNKNOWN_AGENT_ERROR,
            FailureMode.UNKNOWN_HARNESS_ERROR,
            FailureMode.HARNESS_PANIC,
            FailureMode.PARSE_ERROR,
            FailureMode.FATAL_LLM_PARSE_ERROR,
            FailureMode.CONTEXT_LENGTH_EXCEEDED,
            FailureMode.QUOTA_EXCEEDED,
        }


class RunMetadata(BaseModel):
    run_id: str
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))
    dataset_path: str
    output_path: str
    agent_name: str
    no_rebuild: bool
    cleanup: bool
    log_level: int
    task_ids: list[str] | None = None
    exclude_task_ids: set[str] | None = None
    n_concurrent_trials: int = 4
    n_attempts: int = 1
    max_episodes: int = 50
    dataset_size: int = 0
    accuracy: float | None = None
    model_name: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    commit_hash: str = "unknown"
    username: str = "unknown"
    agent_kwargs: dict[str, Any] | None = None
    pass_at_k: dict[int, float | None] | None = None


class TrialResults(BaseModel):
    trial_name: str
    task_id: str
    task_prompt: str
    is_resolved: bool | None = None
    failure_mode: FailureMode = FailureMode.UNSET
    parser_results: dict[str, UnitTestStatus] | None = None
    expected_test_count: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_tokens: int | None = None
    num_turns: int | None = None
    runtime_ms: int | None = None
    cost_usd: float | None = None
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))
    recording_path: str | None = None
    agent: str | None = None
    model_name: str | None = None
    environment: str | None = None
    plugin_set_name: str | None = None
    plugin_set_skills: list[str] | None = None
    plugin_set_mcp_servers: list[str] | None = None
    tools_used: list[str] | None = None
    prompt_suffix: str | None = None


class BenchmarkResults(BaseModel):
    results: list[TrialResults] = []

    def _get_task_success_counts(self) -> dict[str, list[int]]:
        success_counts: dict[str, list[int]] = defaultdict(list)
        for result in self.results:
            success_counts[result.task_id].append(1 if result.is_resolved else 0)
        return success_counts

    def _pass_at_k_estimator(self, n: int, c: int, k: int) -> float:
        if n - c < k:
            return 1.0
        return float(1.0 - np.prod(1.0 - k / np.arange(n - c + 1, n + 1)))

    def _calculate_pass_at_k(self, k: int, task_counts: dict[str, list[int]]) -> float:
        passes = []
        for success in task_counts.values():
            if len(success) < k:
                continue
            passes.append(self._pass_at_k_estimator(len(success), sum(success), k))
        return float(np.mean(passes))

    @computed_field
    @property
    def pass_at_k(self) -> dict[int, float | None]:
        if not self.results:
            return {}
        task_counts = self._get_task_success_counts()
        min_attempts = min(len(counts) for counts in task_counts.values())
        k_values = sorted({2**i for i in range(1, int(np.log2(min_attempts)) + 1)})
        if min_attempts >= 5:
            k_values.append(5)
        if min_attempts >= 10:
            k_values.append(10)
        return {k: self._calculate_pass_at_k(k, task_counts) for k in k_values}

    @computed_field
    @property
    def n_resolved(self) -> int:
        return len([r for r in self.results if r.is_resolved])

    @computed_field
    @property
    def n_unresolved(self) -> int:
        return len([r for r in self.results if not r.is_resolved])

    @computed_field
    @property
    def resolved_ids(self) -> list[str]:
        return [r.task_id for r in self.results if r.is_resolved]

    @computed_field
    @property
    def unresolved_ids(self) -> list[str]:
        return [r.task_id for r in self.results if not r.is_resolved]

    @computed_field
    @property
    def accuracy(self) -> float:
        if not self.results:
            return 0.0
        return self.n_resolved / len(self.results)


class VariantConfig(BaseModel):
    """Configuration for a task variant."""

    environment: str = Field(
        default="duckdb",
        pattern="^(duckdb|postgres|airflow-postgres)$",
    )


class SolutionSeedConfig(BaseModel):
    """Configuration for a single solution seed table comparison."""

    table_name: str
    include_columns: Optional[List[str]] = None
    exclude_columns: Optional[List[str]] = None


class TaskMetadata(BaseModel):
    """Metadata for a task."""

    task_id: str
    description: str
    prompt: str
    difficulty: str = Field(pattern="^(easy|medium|hard)$")
    tags: List[str] = Field(default_factory=list)
    environment: str = "duckdb"
    variants: List[VariantConfig] = Field(default_factory=list)


class TerminalCommand(BaseModel):
    command: str
    min_timeout_sec: float = 0.0
    max_timeout_sec: float = 180.0
    block: bool = False
    append_enter: bool = True

    @classmethod
    def from_yaml_list(cls, path: Path) -> list["TerminalCommand"]:
        data = yaml.safe_load(path.read_text())
        return [cls.model_validate(obj) for obj in data]


class PluginSet(BaseModel):
    """Configuration for a set of plugins (skills and MCP servers)."""

    name: str
    description: str = ""
    default: bool = False
    agents: list[str] | None = None
    allowed_tools: list[str] = []
    prompt_suffix: str = ""

    def is_compatible_with_agent(self, agent_name: str) -> bool:
        if self.agents is None:
            return True
        return agent_name in self.agents


class PluginSetsConfig(BaseModel):
    """Root configuration containing all plugin sets."""

    sets: list[PluginSet]

    def get_defaults(self) -> list[PluginSet]:
        return [s for s in self.sets if s.default]

    def get_by_name(self, name: str) -> PluginSet | None:
        for s in self.sets:
            if s.name == name:
                return s
        return None
