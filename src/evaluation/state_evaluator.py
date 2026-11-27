from dataclasses import dataclass, field
from typing import Any


class StateEvaluationError(Exception):
    pass


@dataclass(frozen=True)
class StateEvaluationResult:
    passed: bool
    accuracy_score: float
    total_checks: int
    successful_checks: int
    mismatches: list[dict[str, Any]] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)


class StateEvaluator:
    def evaluate(
        self,
        expected_state: dict[str, Any],
        actual_state: dict[str, Any],
    ) -> StateEvaluationResult:
        if not isinstance(expected_state, dict):
            raise StateEvaluationError("Expected state must be a dictionary.")

        if not isinstance(actual_state, dict):
            raise StateEvaluationError("Actual state must be a dictionary.")

        if not expected_state:
            raise StateEvaluationError("Expected state cannot be empty.")

        mismatches = []
        successful_checks = 0

        for field_name, expected_value in expected_state.items():
            if field_name not in actual_state:
                mismatches.append(
                    {
                        "field": field_name,
                        "expected": expected_value,
                        "actual": None,
                        "reason": "Field missing from actual state.",
                    }
                )
                continue

            actual_value = actual_state[field_name]

            if actual_value == expected_value:
                successful_checks += 1
            else:
                mismatches.append(
                    {
                        "field": field_name,
                        "expected": expected_value,
                        "actual": actual_value,
                        "reason": "Values do not match.",
                    }
                )

        total_checks = len(expected_state)

        accuracy_score = successful_checks / total_checks

        return StateEvaluationResult(
            passed=not mismatches,
            accuracy_score=round(accuracy_score, 4),
            total_checks=total_checks,
            successful_checks=successful_checks,
            mismatches=mismatches,
            details={
                "total_fields_checked": total_checks,
                "correct_fields": successful_checks,
                "incorrect_fields": len(mismatches),
            },
        )
