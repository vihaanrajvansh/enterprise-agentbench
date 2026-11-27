
from dataclasses import dataclass, field
from typing import Any


class TaskEvaluationError(Exception):
    pass


@dataclass(frozen=True)
class TaskEvaluationResult:
    task_id: str
    passed: bool
    completion_score: float
    checks: dict[str, bool] = field(default_factory=dict)
    failures: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)


class TaskEvaluator:
    def evaluate(
        self,
        task_id: str,
        expected_state: dict[str, Any],
        actual_state: dict[str, Any],
        agent_claimed_success: bool = False,
    ) -> TaskEvaluationResult:
        if not task_id.strip():
            raise TaskEvaluationError("Task ID cannot be empty.")

        if not isinstance(expected_state, dict):
            raise TaskEvaluationError(
                "Expected state must be a dictionary."
            )

        if not isinstance(actual_state, dict):
            raise TaskEvaluationError(
                "Actual state must be a dictionary."
            )

        if not expected_state:
            raise TaskEvaluationError(
                "Expected state cannot be empty."
            )

        checks = {}
        failures = []

        for field_name, expected_value in expected_state.items():
            actual_value = actual_state.get(field_name)

            passed = actual_value == expected_value
            checks[field_name] = passed

            if not passed:
                failures.append(
                    f"{field_name}: expected {expected_value!r}, "
                    f"received {actual_value!r}."
                )

        total_checks = len(checks)
        successful_checks = sum(checks.values())

        completion_score = successful_checks / total_checks

        passed = all(checks.values())

        if agent_claimed_success and not passed:
            failures.append(
                "Agent claimed success, but the expected business "
                "state was not achieved."
            )

        return TaskEvaluationResult(
            task_id=task_id,
            passed=passed,
            completion_score=round(completion_score, 4),
            checks=checks,
            failures=failures,
            details={
                "total_checks": total_checks,
                "successful_checks": successful_checks,
                "agent_claimed_success": agent_claimed_success,
                "verified_completion": passed,
            },
        )