
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class BenchmarkTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(
        min_length=1,
        description="Unique identifier for the benchmark task.",
    )

    instruction: str = Field(
        min_length=1,
        description="Instruction given to the AI agent.",
    )

    category: str = Field(
        default="uncategorized",
        min_length=1,
    )

    difficulty: Literal[
        "easy",
        "intermediate",
        "advanced",
        "expert",
    ] = "easy"


class BenchmarkRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    experiment_id: str = Field(
        min_length=1,
        description="Unique identifier for this benchmark run.",
    )

    tasks: list[BenchmarkTaskRequest] = Field(
        min_length=1,
        description="Tasks to execute during the benchmark.",
    )


class BenchmarkTaskResponse(BaseModel):
    task_id: str
    category: str
    difficulty: str
    completed: bool
    final_response: str
    iterations: int
    execution_time: float
    tool_calls: list[dict[str, Any]] = Field(
        default_factory=list
    )
    termination_reason: str


class BenchmarkRunResponse(BaseModel):
    experiment_id: str
    model_name: str
    total_tasks: int
    successful_tasks: int
    failed_tasks: int
    average_execution_time: float
    task_results: list[BenchmarkTaskResponse]
    metrics: dict[str, Any]


class APIMessage(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: Literal["healthy", "unhealthy"]
    application: str
    version: str