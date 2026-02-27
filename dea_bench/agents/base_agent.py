"""Base agent interface for DEA-Bench."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from dea_bench.harness_models import FailureMode


@dataclass
class AgentResult:
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cache_tokens: Optional[int] = None
    num_turns: Optional[int] = None
    runtime_ms: Optional[int] = None
    cost_usd: Optional[float] = None
    model_name: Optional[str] = None
    failure_mode: FailureMode = FailureMode.NONE
    timestamped_markers: list = field(default_factory=list)


class BaseAgent(ABC):
    @abstractmethod
    def perform_task(
        self,
        task_prompt: str,
        session,
        logging_dir: Path,
        task_name: str | None = None,
    ) -> AgentResult:
        """Execute the task in the given terminal session."""
        pass

    def format_agent_log(self, log_path: Path) -> str | None:
        """Optional: format raw agent log into readable text. Returns None if no formatting."""
        return None

    def extract_tools_used(self, log_path: Path) -> list[str] | None:
        """Optional: extract list of tools used from agent log."""
        return None
