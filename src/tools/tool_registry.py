
from dataclasses import dataclass
from typing import Any, Callable


class ToolRegistryError(Exception):
    pass


class ToolAlreadyRegisteredError(ToolRegistryError):
    pass


class ToolNotFoundError(ToolRegistryError):
    pass


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., Any]

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("Tool name cannot be empty.")

        if not self.description or not self.description.strip():
            raise ValueError("Tool description cannot be empty.")

        if not isinstance(self.parameters, dict):
            raise ValueError("Tool parameters must be a dictionary.")

        if not callable(self.handler):
            raise ValueError("Tool handler must be callable.")


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        if not isinstance(tool, ToolDefinition):
            raise TypeError(
                "Only ToolDefinition instances can be registered."
            )

        if tool.name in self._tools:
            raise ToolAlreadyRegisteredError(
                f"Tool '{tool.name}' is already registered."
            )

        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDefinition:
        tool = self._tools.get(name)

        if tool is None:
            raise ToolNotFoundError(
                f"Tool '{name}' is not registered."
            )

        return tool

    def unregister(self, name: str) -> None:
        if name not in self._tools:
            raise ToolNotFoundError(
                f"Tool '{name}' is not registered."
            )

        del self._tools[name]

    def list_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())

    def get_tool_schemas(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            }
            for tool in self._tools.values()
        ]

    def has_tool(self, name: str) -> bool:
        return name in self._tools

    def clear(self) -> None:
        self._tools.clear()

    def __len__(self) -> int:
        return len(self._tools)