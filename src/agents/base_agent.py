
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


class AgentError(Exception):
    pass


class AgentConfigurationError(AgentError):
    pass


@dataclass
class AgentResponse:
    content: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    raw_response: Any = None
    finish_reason: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)


class BaseAgent(ABC):
    def __init__(
        self,
        model_name: str,
        system_prompt: str,
        max_iterations: int = 10,
    ):
        if not model_name or not model_name.strip():
            raise AgentConfigurationError(
                "Model name cannot be empty."
            )

        if not system_prompt or not system_prompt.strip():
            raise AgentConfigurationError(
                "System prompt cannot be empty."
            )

        if max_iterations < 1:
            raise AgentConfigurationError(
                "Maximum iterations must be at least 1."
            )

        self.model_name = model_name
        self.system_prompt = system_prompt
        self.max_iterations = max_iterations

    @abstractmethod
    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> AgentResponse:
        """Generate a response using the underlying language model."""
        raise NotImplementedError

    @abstractmethod
    def reset(self) -> None:
        """Reset the agent's conversation state."""
        raise NotImplementedError

    def build_messages(
        self,
        task_instruction: str,
        conversation_history: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        if not task_instruction or not task_instruction.strip():
            raise AgentError(
                "Task instruction cannot be empty."
            )

        messages = [
            {
                "role": "system",
                "content": self.system_prompt,
            }
        ]

        if conversation_history:
            messages.extend(conversation_history)

        messages.append({
            "role": "user",
            "content": task_instruction,
        })

        return messages

    def get_model_info(self) -> dict[str, Any]:
        return {
            "model_name": self.model_name,
            "max_iterations": self.max_iterations,
        }