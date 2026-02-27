"""Agent factory — creates agent instances by name."""

from dea_bench.agents.base_agent import BaseAgent


class AgentFactory:
    def __init__(self, agent_name: str):
        self.agent_name = agent_name

    def get_agent(self, **kwargs) -> BaseAgent:
        """Create and return an agent instance.

        Agent implementations are registered here. For now, this is a placeholder
        that will be extended as agents are integrated.
        """
        raise NotImplementedError(
            f"Agent '{self.agent_name}' is not yet implemented. "
            "Implement a BaseAgent subclass and register it here."
        )
