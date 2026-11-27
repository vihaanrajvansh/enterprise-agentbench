
from typing import Any

from src.agents.base_agent import (
    AgentError,
    AgentResponse,
    BaseAgent,
)
from src.agents.model_adapter import ModelAdapter


DEFAULT_SYSTEM_PROMPT = """
You are an AI agent operating inside Enterprise AgentBench.

Your responsibility is to complete business tasks accurately
using the tools provided to you.

Follow these rules:

1. Understand the customer's request before taking action.
2. Retrieve relevant business records before making decisions.
3. Use available tools instead of inventing information.
4. Follow all business policies.
5. Never claim an operation succeeded unless it was verified.
6. Do not invent customer, order, payment, or delivery information.
7. Ask for clarification when essential information is missing.
8. Explain rejected operations honestly.
9. Verify important business changes before reporting completion.
"""


class QwenAgent(BaseAgent):
    def __init__(
        self,
        model_name: str,
        adapter: ModelAdapter,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        max_iterations: int = 10,
    ):
        super().__init__(
            model_name=model_name,
            system_prompt=system_prompt,
            max_iterations=max_iterations,
        )

        self.adapter = adapter
        self.conversation_history: list[dict[str, Any]] = []

    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> AgentResponse:
        if not messages:
            raise AgentError(
                "Messages cannot be empty."
            )

        return self.adapter.generate(
            messages=messages,
            tools=tools,
        )

    def run_task(
        self,
        task_instruction: str,
        tools: list[dict[str, Any]] | None = None,
    ) -> AgentResponse:
        messages = self.build_messages(
            task_instruction=task_instruction,
            conversation_history=self.conversation_history,
        )

        response = self.generate(
            messages=messages,
            tools=tools,
        )

        self.conversation_history = messages + [
            {
                "role": "assistant",
                "content": response.content,
            }
        ]

        return response

    def reset(self) -> None:
        self.conversation_history.clear()

    def get_model_info(self) -> dict[str, Any]:
        info = super().get_model_info()
        info["provider"] = "Qwen"
        info["conversation_messages"] = len(
            self.conversation_history
        )

        return info