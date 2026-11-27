from dataclasses import asdict, dataclass
from typing import Any

from src.benchmarking.benchmark_runner import BenchmarkRunResult


class ModelComparisonError(Exception):
    pass


@dataclass
class ModelSummary:
    model_name: str
    experiment_id: str
    total_tasks: int
    final_response_count: int
    final_response_rate: float
    average_execution_time: float
    task_ids: list[str]


@dataclass
class MetricDifference:
    metric_name: str
    model_a_value: float
    model_b_value: float
    difference: float


@dataclass
class ModelComparison:
    model_a: ModelSummary
    model_b: ModelSummary
    same_task_set: bool
    common_task_count: int
    metric_differences: list[MetricDifference]
    notes: list[str]


class ModelComparator:
    """
    Compares two benchmark runs.

    A final response is not proof that an agent completed a task
    correctly. Actual task success must be determined by the
    task, policy, tool, and business-state evaluators.
    """

    def summarize(
        self,
        result: BenchmarkRunResult,
    ) -> ModelSummary:
        if not isinstance(result, BenchmarkRunResult):
            raise ModelComparisonError(
                "Expected a valid BenchmarkRunResult."
            )

        task_ids = [
            task.task_id
            for task in result.task_results
        ]

        if len(task_ids) != len(set(task_ids)):
            raise ModelComparisonError(
                "A benchmark run contains duplicate task IDs."
            )

        final_response_count = sum(
            task.completed
            for task in result.task_results
        )

        total_tasks = len(result.task_results)

        response_rate = (
            final_response_count / total_tasks
            if total_tasks
            else 0.0
        )

        return ModelSummary(
            model_name=result.model_name,
            experiment_id=result.experiment_id,
            total_tasks=total_tasks,
            final_response_count=final_response_count,
            final_response_rate=round(response_rate, 4),
            average_execution_time=result.average_execution_time,
            task_ids=task_ids,
        )

    def compare(
        self,
        result_a: BenchmarkRunResult,
        result_b: BenchmarkRunResult,
    ) -> ModelComparison:
        summary_a = self.summarize(result_a)
        summary_b = self.summarize(result_b)

        if summary_a.model_name == summary_b.model_name:
            raise ModelComparisonError(
                "The two benchmark runs must use different models."
            )

        task_set_a = set(summary_a.task_ids)
        task_set_b = set(summary_b.task_ids)

        common_tasks = task_set_a.intersection(task_set_b)
        same_task_set = task_set_a == task_set_b

        differences = [
            MetricDifference(
                metric_name="final_response_rate",
                model_a_value=summary_a.final_response_rate,
                model_b_value=summary_b.final_response_rate,
                difference=round(
                    summary_b.final_response_rate
                    - summary_a.final_response_rate,
                    4,
                ),
            ),
            MetricDifference(
                metric_name="average_execution_time",
                model_a_value=summary_a.average_execution_time,
                model_b_value=summary_b.average_execution_time,
                difference=round(
                    summary_b.average_execution_time
                    - summary_a.average_execution_time,
                    4,
                ),
            ),
        ]

        notes = [
            "Final response rate measures whether the agent produced "
            "a final response, not whether the task was completed correctly.",
            "Execution time is measured in seconds.",
            "Task success, policy compliance, and business-state accuracy "
            "must be connected to the evaluators before drawing performance conclusions.",
        ]

        if not same_task_set:
            notes.append(
                "The runs used different task sets. Compare results "
                "cautiously because the task coverage is not identical."
            )

        return ModelComparison(
            model_a=summary_a,
            model_b=summary_b,
            same_task_set=same_task_set,
            common_task_count=len(common_tasks),
            metric_differences=differences,
            notes=notes,
        )

    @staticmethod
    def serialize(
        comparison: ModelComparison,
    ) -> dict[str, Any]:
        return asdict(comparison)