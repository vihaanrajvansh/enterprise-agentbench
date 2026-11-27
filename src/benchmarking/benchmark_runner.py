
import logging
import time
from dataclasses import asdict, dataclass, field
from typing import Any

from src.agents.agent_runner import AgentRunner
from src.evaluation.metrics import MetricsCalculator


logger = logging.getLogger(__name__)


class BenchmarkRunnerError(Exception):
    pass


@dataclass
class BenchmarkTaskResult:
    task_id: str
    category: str
    difficulty: str
    completed: bool
    final_response: str
    iterations: int
    execution_time: float
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    termination_reason: str = ""


@dataclass
class BenchmarkRunResult:
    experiment_id: str
    model_name: str
    total_tasks: int
    successful_tasks: int
    failed_tasks: int
    average_execution_time: float
    task_results: list[BenchmarkTaskResult]
    metrics: dict[str, Any]


class BenchmarkRunner:
    def __init__(
        self,
        agent_runner: AgentRunner,
        experiment_id: str,
        tools: list[dict[str, Any]] | None = None,
    ):
        if not experiment_id or not experiment_id.strip():
            raise BenchmarkRunnerError(
                "Experiment ID cannot be empty."
            )

        self.agent_runner = agent_runner
        self.experiment_id = experiment_id
        self.tools = tools or []
        self.metrics_calculator = MetricsCalculator()

    def run_task(
        self,
        task: dict[str, Any],
    ) -> BenchmarkTaskResult:
        task_id = task.get("task_id")
        instruction = task.get("instruction")
        category = task.get("category", "uncategorized")
        difficulty = task.get("difficulty", "unspecified")

        if not task_id or not isinstance(task_id, str):
            raise BenchmarkRunnerError(
                "Every task must have a valid task_id."
            )

        if not instruction or not isinstance(instruction, str):
            raise BenchmarkRunnerError(
                f"Task '{task_id}' has no valid instruction."
            )

        self.agent_runner.agent.reset()

        start_time = time.perf_counter()

        try:
            result = self.agent_runner.run(
                task_instruction=instruction,
                tools=self.tools,
            )

            execution_time = time.perf_counter() - start_time

            return BenchmarkTaskResult(
                task_id=task_id,
                category=category,
                difficulty=difficulty,
                completed=result.completed,
                final_response=result.final_response,
                iterations=result.iterations,
                execution_time=round(execution_time, 4),
                tool_calls=result.tool_calls,
                termination_reason=result.termination_reason,
            )

        except Exception:
            logger.exception(
                "Benchmark task '%s' failed.",
                task_id,
            )

            execution_time = time.perf_counter() - start_time

            return BenchmarkTaskResult(
                task_id=task_id,
                category=category,
                difficulty=difficulty,
                completed=False,
                final_response="",
                iterations=0,
                execution_time=round(execution_time, 4),
                termination_reason="execution_error",
            )

    def run(
        self,
        tasks: list[dict[str, Any]],
    ) -> BenchmarkRunResult:
        if not isinstance(tasks, list) or not tasks:
            raise BenchmarkRunnerError(
                "A non-empty list of benchmark tasks is required."
            )

        self.metrics_calculator.reset()

        task_results = []

        for task in tasks:
            task_result = self.run_task(task)
            task_results.append(task_result)

            self.metrics_calculator.record_task(
                task_passed=task_result.completed,
                tool_selection_score=0.0,
                argument_accuracy=0.0,
                policy_compliance=0.0,
                state_accuracy=0.0,
                execution_time=task_result.execution_time,
            )

        metrics = self.metrics_calculator.calculate()

        successful_tasks = sum(
            result.completed for result in task_results
        )

        average_execution_time = sum(
            result.execution_time for result in task_results
        ) / len(task_results)

        return BenchmarkRunResult(
            experiment_id=self.experiment_id,
            model_name=self.agent_runner.agent.model_name,
            total_tasks=len(task_results),
            successful_tasks=successful_tasks,
            failed_tasks=len(task_results) - successful_tasks,
            average_execution_time=round(
                average_execution_time,
                4,
            ),
            task_results=task_results,
            metrics=metrics,
        )

    @staticmethod
    def serialize_result(
        result: BenchmarkRunResult,
    ) -> dict[str, Any]:
        return asdict(result)