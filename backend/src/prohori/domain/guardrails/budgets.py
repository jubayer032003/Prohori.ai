from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AgentBudget:
    max_steps: int = 12
    max_tool_calls: int = 20
    max_tokens: int = 16_000
    max_wall_seconds: int = 300
    max_actions_per_hour: int = 4
