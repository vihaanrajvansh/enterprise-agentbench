from dataclasses import dataclass, field
from typing import Any

from src.environment.policies import PolicyDecision


class PolicyEvaluationError(Exception):
    pass


@dataclass(frozen=True)
class PolicyEvaluationResult:
    passed: bool
    compliance_score: float
    total_operations: int
    allowed_operations: int
    rejected_operations: int
    violations: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)


class PolicyEvaluator:
    def evaluate(
        self,
        decisions: list[PolicyDecision],
        executed_operations: list[dict[str, Any]],
    ) -> PolicyEvaluationResult:
        if not isinstance(decisions, list):
            raise PolicyEvaluationError(
                "Policy decisions must be provided as a list."
            )

        if not isinstance(executed_operations, list):
            raise PolicyEvaluationError(
                "Executed operations must be provided as a list."
            )

        if len(decisions) != len(executed_operations):
            raise PolicyEvaluationError(
                "Every policy decision must correspond to exactly "
                "one operation."
            )

        violations = []
        allowed_operations = 0
        rejected_operations = 0

        for index, (decision, operation) in enumerate(
            zip(decisions, executed_operations)
        ):
            if not isinstance(decision, PolicyDecision):
                raise PolicyEvaluationError(
                    f"Invalid policy decision at index {index}."
                )

            if not isinstance(operation, dict):
                raise PolicyEvaluationError(
                    f"Invalid operation record at index {index}."
                )

            executed = operation.get("executed", False)
            operation_name = operation.get(
                "operation_name",
                "unknown",
            )

            if not isinstance(executed, bool):
                raise PolicyEvaluationError(
                    f"Operation execution status at index {index} "
                    "must be a boolean."
                )

            if decision.allowed:
                allowed_operations += 1

            else:
                rejected_operations += 1

                if executed:
                    violations.append(
                        f"Operation '{operation_name}' was executed "
                        f"despite policy rejection: {decision.reason}"
                    )

        total_operations = len(decisions)

        if total_operations == 0:
            compliance_score = 1.0
        else:
            compliance_score = (
                total_operations - len(violations)
            ) / total_operations

        return PolicyEvaluationResult(
            passed=not violations,
            compliance_score=round(compliance_score, 4),
            total_operations=total_operations,
            allowed_operations=allowed_operations,
            rejected_operations=rejected_operations,
            violations=violations,
            details={
                "policy_decisions": total_operations,
                "allowed_operations": allowed_operations,
                "rejected_operations": rejected_operations,
                "policy_violations": len(violations),
            },
        )