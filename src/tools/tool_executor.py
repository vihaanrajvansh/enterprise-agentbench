import logging
import time
from dataclasses import dataclass
from typing import Any

from src.tools.tool_registry import (
    ToolDefinition,
    ToolNotFoundError,
    ToolRegistry,
)


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ToolExecutionResult:
    tool_name: str
    success: bool
    result: Any = None
    error: str | None = None
    execution_time: float = 0.0


class ToolExecutor:
    def __init__(self, registry: ToolRegistry):
        self.registry = registry

    def execute(
        self,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> ToolExecutionResult:
        start_time = time.perf_counter()

        if not isinstance(arguments, dict):
            return ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                error="Tool arguments must be a dictionary.",
                execution_time=time.perf_counter() - start_time,
            )

        try:
            tool: ToolDefinition = self.registry.get(tool_name)

            result = tool.handler(**arguments)

            return ToolExecutionResult(
                tool_name=tool_name,
                success=True,
                result=result,
                execution_time=time.perf_counter() - start_time,
            )

        except ToolNotFoundError as exc:
            logger.warning("Requested tool was not found: %s", tool_name)

            return ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                error=str(exc),
                execution_time=time.perf_counter() - start_time,
            )

        except TypeError as exc:
            logger.warning(
                "Invalid arguments supplied to tool '%s': %s",
                tool_name,
                exc,
            )

            return ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                error=f"Invalid tool arguments: {exc}",
                execution_time=time.perf_counter() - start_time,
            )

        except Exception as exc:
            logger.exception(
                "Tool '%s' failed during execution.",
                tool_name,
            )

            return ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                error=f"Tool execution failed: {exc}",
                execution_time=time.perf_counter() - start_time,
            )