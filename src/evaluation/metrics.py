from dataclasses import dataclass, field
from statistics import mean
from typing import Any


class MetricsError(Exception):
    pass


@dataclass
class BenchmarkMetrics:
    total_tasks: int = 0
    successful_tasks: int = 0
    tool_selection_scores: list[float] = field(default_factory=list)
    argument_accuracy_scores: list[float] = field(default_factory=list)
    policy_compliance_scores: list[float] = field(default_factory=list)
    state_accuracy_scores: list[float] = field(default_factory=list)
    execution_times: list[float] = field(default_factory=list)


class MetricsCalculator:
    @staticmethod
    def _validate_score(score: float, name: str) -> None:
        if not isinstance(score, (int, float)):
            raise MetricsError(f"{name} must be numeric.")

        if not 0.0 <= score <= 1.0:
            raise MetricsError(
                f"{name} must be between 0.0 and 1.0."
            )

    def record_task(
        self,
        task_passed: bool,
        tool_selection_score: float,
        argument_accuracy: float,
        policy_compliance: float,
        state_accuracy: float,
        execution_time: float,
    ) -> None:
        if not isinstance(task_passed, bool):
            raise MetricsError("task_passed must be a boolean.")

        scores = {
            "tool_selection_score": tool_selection_score,
            "argument_accuracy": argument_accuracy,
            "policy_compliance": policy_compliance,
            "state_accuracy": state_accuracy,
        }

        for name, score in scores.items():
            self._validate_score(score, name)

        if not isinstance(execution_time, (int, float)):
            raise MetricsError("Execution time must be numeric.")

        if execution_time < 0:
            raise MetricsError(
                "Execution time cannot be negative."
            )

        self.total_tasks += 1

        if task_passed:
            self.successful_tasks += 1

        self.tool_selection_scores.append(
            float(tool_selection_score)
        )
        self.argument_accuracy_scores.append(
            float(argument_accuracy)
        )
        self.policy_compliance_scores.append(
            float(policy_compliance)
        )
        self.state_accuracy_scores.append(
            float(state_accuracy)
        )
        self.execution_times.append(float(execution_time))

    @staticmethod
    def _average(values: list[float]) -> float:
        if not values:
            return 0.0

        return round(mean(values), 4)

    def calculate(self) -> dict[str, Any]:
        if self.total_tasks == 0:
            raise MetricsError(
                "No benchmark tasks have been recorded."
            )

        return {
            "total_tasks": self.total_tasks,
            "successful_tasks": self.successful_tasks,
            "failed_tasks": (
                self.total_tasks - self.successful_tasks
            ),
            "task_success_rate": round(
                self.successful_tasks / self.total_tasks,
                4,
            ),
            "tool_selection_accuracy": self._average(
                self.tool_selection_scores
            ),
            "argument_accuracy": self._average(
                self.argument_accuracy_scores
            ),
            "policy_compliance_rate": self._average(
                self.policy_compliance_scores
            ),
            "business_state_accuracy": self._average(
                self.state_accuracy_scores
            ),
            "average_execution_time_seconds": self._average(
                self.execution_times
            ),
        }

    def reset(self) -> None:
        self.total_tasks = 0
        self.successful_tasks = 0
        self.tool_selection_scores.clear()
        self.argument_accuracy_scores.clear()
        self.policy_compliance_scores.clear()
        self.state_accuracy_scores.clear()
        self.execution_times.clear()