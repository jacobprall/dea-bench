from dataclasses import dataclass
from dea_bench.config import config


@dataclass
class TaskTimeouts:
    setup: float
    agent_execution: float
    test_execution: float
    cleanup: float

    @property
    def total_agent_operation(self) -> float:
        return self.setup + self.agent_execution + self.cleanup


class TimeoutManager:
    @staticmethod
    def get_timeouts_for_task(task) -> TaskTimeouts:
        return TaskTimeouts(
            setup=config.setup_timeout_sec,
            agent_execution=getattr(task, "max_agent_timeout_sec", config.default_agent_timeout_sec),
            test_execution=getattr(task, "max_test_timeout_sec", config.default_test_timeout_sec),
            cleanup=config.cleanup_timeout_sec,
        )
