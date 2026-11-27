
import json
import os
from typing import Any

import httpx

from src.agents.base_agent import AgentResponse


class ModelAdapterError(Exception):
    pass


class ModelAPIError(ModelAdapterError):
    pass


class ModelResponseError(ModelAdapterError):
    pass


class ModelAdapter:
    def __init__(
        self,
        model_name: str,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
    ):
        self.model_name = model_name
        self.api_key = api_key or os.getenv("QWEN_API_KEY")
        self.base_url = (
            base_url or os.getenv("QWEN_BASE_URL")
        )

        if not self.model_name.strip():
            raise ValueError("Model name cannot be empty.")

        if not self.api_key:
            raise ValueError("Model API key is required.")

        if not self.base_url:
            raise ValueError("Model API base URL is required.")

        if timeout <= 0:
            raise ValueError("Timeout must be greater than zero.")

        self.base_url = self.base_url.rstrip("/")

        if not self.base_url.endswith("/chat/completions"):
            self.base_url += "/chat/completions"

        self.timeout = timeout

        self.client = httpx.Client(
            timeout=self.timeout,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )

    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> AgentResponse:
        if not messages:
            raise ValueError("Messages cannot be empty.")

        if not 0.0 <= temperature <= 2.0:
            raise ValueError(
                "Temperature must be between 0.0 and 2.0."
            )

        if max_tokens < 1:
            raise ValueError("max_tokens must be positive.")

        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        try:
            response = self.client.post(
                self.base_url,
                json=payload,
            )

            response.raise_for_status()

        except httpx.TimeoutException as exc:
            raise ModelAPIError(
                "The model API request timed out."
            ) from exc

        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            raise ModelAPIError(
                f"Model API returned HTTP {status_code}."
            ) from exc

        except httpx.RequestError as exc:
            raise ModelAPIError(
                "Could not connect to the model API."
            ) from exc

        try:
            data = response.json()
            choice = data["choices"][0]
            message = choice["message"]

        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ModelResponseError(
                "The model API returned an invalid response."
            ) from exc

        content = message.get("content") or ""
        raw_tool_calls = message.get("tool_calls") or []

        if not isinstance(content, str):
            raise ModelResponseError(
                "Model response content must be a string."
            )

        tool_calls = []

        for call in raw_tool_calls:
            try:
                function = call["function"]
                arguments = function.get("arguments", "{}")

                if isinstance(arguments, str):
                    arguments = json.loads(arguments)

                if not isinstance(arguments, dict):
                    raise ValueError(
                        "Tool arguments must be a JSON object."
                    )

                tool_calls.append({
                    "id": call.get("id"),
                    "type": call.get("type", "function"),
                    "function": {
                        "name": function["name"],
                        "arguments": arguments,
                    },
                })

            except (KeyError, TypeError, ValueError) as exc:
                raise ModelResponseError(
                    "The model returned an invalid tool call."
                ) from exc

        usage = data.get("usage") or {}

        return AgentResponse(
            content=content,
            tool_calls=tool_calls,
            raw_response=data,
            finish_reason=choice.get("finish_reason"),
            usage=usage,
        )

    def close(self) -> None:
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()