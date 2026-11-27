from dataclasses import dataclass, field
from typing import Any


class ToolEvaluationError(Exception):
    pass


@dataclass(frozen=True)
class ToolEvaluationResult:
    passed: bool
    tool_selection_score: float
    argument_accuracy: float
    required_calls_score: float
    unexpected_calls: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)


class ToolEvaluator:
    def evaluate(
        self,
        expected_calls: list[dict[str, Any]],
        actual_calls: list[dict[str, Any]],
    ) -> ToolEvaluationResult:
        if not isinstance(expected_calls, list):
            raise ToolEvaluationError(
                "Expected calls must be a list."
            )

        if not isinstance(actual_calls, list):
            raise ToolEvaluationError(
                "Actual calls must be a list."
            )

        failures = []
        unexpected_calls = []

        if not expected_calls:
            raise ToolEvaluationError(
                "Expected calls cannot be empty."
            )

        matched_actual_indices = set()
        matched_expected = 0
        correct_arguments = 0

        for expected in expected_calls:
            if not isinstance(expected, dict):
                raise ToolEvaluationError(
                    "Each expected call must be a dictionary."
                )

            expected_name = expected.get("tool_name")
            expected_arguments = expected.get("arguments", {})

            if not isinstance(expected_name, str) or not expected_name:
                raise ToolEvaluationError(
                    "Every expected call must have a valid tool_name."
                )

            if not isinstance(expected_arguments, dict):
                raise ToolEvaluationError(
                    "Expected arguments must be dictionaries."
                )

            match_index = None

            for index, actual in enumerate(actual_calls):
                if not isinstance(actual, dict):
                    raise ToolEvaluationError(
                        "Each actual call must be a dictionary."
                    )

                if index in matched_actual_indices:
                    continue

                if actual.get("tool_name") == expected_name:
                    match_index = index
                    break

            if match_index is None:
                failures.append(
                    f"Required tool '{expected_name}' was not called."
                )
                continue

            matched_actual_indices.add(match_index)
            matched_expected += 1

            actual_arguments = actual_calls[match_index].get(
                "arguments",
                {},
            )

            if not isinstance(actual_arguments, dict):
                raise ToolEvaluationError(
                    "Actual arguments must be dictionaries."
                )

            if actual_arguments == expected_arguments:
                correct_arguments += 1
            else:
                failures.append(
                    f"Incorrect arguments for tool '{expected_name}'."
                )

        for index, actual in enumerate(actual_calls):
            if index not in matched_actual_indices:
                unexpected_calls.append(
                    str(actual.get("tool_name", "unknown"))
                )

        total_expected = len(expected_calls)

        tool_selection_score = matched_expected / total_expected
        argument_accuracy = correct_arguments / total_expected
        required_calls_score = matched_expected / total_expected

        passed = (
            matched_expected == total_expected
            and correct_arguments == total_expected
            and not unexpected_calls
        )

        if unexpected_calls:
            failures.append(
                f"Unexpected tool calls: {unexpected_calls}"
            )

        return ToolEvaluationResult(
            passed=passed,
            tool_selection_score=round(tool_selection_score, 4),
            argument_accuracy=round(argument_accuracy, 4),
            required_calls_score=round(required_calls_score, 4),
            unexpected_calls=unexpected_calls,
            failures=failures,
            details={
                "expected_call_count": total_expected,
                "actual_call_count": len(actual_calls),
                "matched_call_count": matched_expected,
                "correct_argument_count": correct_arguments,
            },
        )