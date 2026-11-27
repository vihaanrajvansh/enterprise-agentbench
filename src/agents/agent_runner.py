import json
import logging
from dataclasses import asdict, dataclass, is_dataclass
from typing import Any

from src.agents.base_agent import AgentResponse
from src.agents.qwen_agent import QwenAgent
from src.tools.tool_executor import ToolExecutor

logger = logging.getLogger(__name__)


class AgentRunnerError(Exception):
    pass


@dataclass
class AgentRunResult:
    task_instruction: str
    final_response: str
    tool_calls: list[dict[str, Any]]
    iterations: int
    completed: bool
    termination_reason: str


class AgentRunner:
    def __init__(
        self,
        agent: QwenAgent,
        executor: ToolExecutor,
    ):
        self.agent = agent
        self.executor = executor

    @staticmethod
    def _serialize_result(value: Any) -> Any:
        if is_dataclass(value) and not isinstance(value, type):
            return asdict(value)

        if isinstance(value, (str, int, float, bool)) or value is None:
            return value

        if isinstance(value, (list, tuple)):
            return [AgentRunner._serialize_result(item) for item in value]

        if isinstance(value, dict):
            return {
                str(key): AgentRunner._serialize_result(item)
                for key, item in value.items()
            }

        return str(value)

    def run(
        self,
        task_instruction: str,
        tools: list[dict[str, Any]] | None = None,
    ) -> AgentRunResult:
        if not task_instruction or not task_instruction.strip():
            raise AgentRunnerError("Task instruction cannot be empty.")

        messages = self.agent.build_messages(task_instruction)

        executed_calls = []
        iterations = 0
        final_response = ""

        for iteration in range(self.agent.max_iterations):
            iterations = iteration + 1

            response: AgentResponse = self.agent.generate(
                messages=messages,
                tools=tools,
            )

            if not response.tool_calls:
                final_response = response.content

                self.agent.conversation_history = messages + [
                    {
                        "role": "assistant",
                        "content": final_response,
                    }
                ]

                return AgentRunResult(
                    task_instruction=task_instruction,
                    final_response=final_response,
                    tool_calls=executed_calls,
                    iterations=iterations,
                    completed=True,
                    termination_reason="final_response",
                )

            assistant_tool_calls = []

            for call in response.tool_calls:
                function = call["function"]

                assistant_tool_calls.append(
                    {
                        "id": call.get("id"),
                        "type": "function",
                        "function": {
                            "name": function["name"],
                            "arguments": json.dumps(function["arguments"]),
                        },
                    }
                )

            messages.append(
                {
                    "role": "assistant",
                    "content": response.content or None,
                    "tool_calls": assistant_tool_calls,
                }
            )

            for call in response.tool_calls:
                function = call["function"]
                tool_name = function["name"]
                arguments = function["arguments"]

                result = self.executor.execute(
                    tool_name=tool_name,
                    arguments=arguments,
                )

                executed_calls.append(
                    {
                        "tool_name": tool_name,
                        "arguments": arguments,
                        "success": result.success,
                        "execution_time": result.execution_time,
                        "error": result.error,
                    }
                )

                tool_output = {
                    "success": result.success,
                    "result": self._serialize_result(result.result),
                    "error": result.error,
                }

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id"),
                        "content": json.dumps(
                            tool_output,
                            default=str,
                        ),
                    }
                )

        self.agent.conversation_history = messages

        logger.warning("Agent reached its maximum iteration limit.")

        return AgentRunResult(
            task_instruction=task_instruction,
            final_response=final_response,
            tool_calls=executed_calls,
            iterations=iterations,
            completed=False,
            termination_reason="maximum_iterations_reached",
        )
