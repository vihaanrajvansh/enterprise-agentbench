
import json
from pathlib import Path
from typing import Any


class ReportGeneratorError(Exception):
    pass


class ReportGenerator:
    def __init__(self, output_directory: str = "results"):
        self.output_directory = Path(output_directory)
        self.output_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

    @staticmethod
    def _validate_report_data(
        report: dict[str, Any],
    ) -> None:
        if not isinstance(report, dict):
            raise ReportGeneratorError(
                "Report data must be a dictionary."
            )

        required_fields = {
            "experiment_id",
            "model_name",
            "total_tasks",
            "successful_tasks",
            "failed_tasks",
            "average_execution_time",
            "metrics",
            "task_results",
        }

        missing_fields = required_fields - report.keys()

        if missing_fields:
            raise ReportGeneratorError(
                f"Missing report fields: {sorted(missing_fields)}"
            )

    def generate_json_report(
        self,
        report: dict[str, Any],
        filename: str | None = None,
    ) -> Path:
        self._validate_report_data(report)

        if filename is None:
            filename = f"{report['experiment_id']}.json"

        if Path(filename).name != filename:
            raise ReportGeneratorError(
                "Filename must not contain directory paths."
            )

        if not filename.endswith(".json"):
            raise ReportGeneratorError(
                "JSON report filename must end with .json."
            )

        output_path = self.output_directory / filename

        try:
            with output_path.open(
                "w",
                encoding="utf-8",
            ) as file:
                json.dump(
                    report,
                    file,
                    indent=4,
                    ensure_ascii=False,
                    default=str,
                )

        except OSError as exc:
            raise ReportGeneratorError(
                f"Could not save JSON report: {exc}"
            ) from exc

        return output_path

    def generate_text_report(
        self,
        report: dict[str, Any],
        filename: str | None = None,
    ) -> Path:
        self._validate_report_data(report)

        if filename is None:
            filename = f"{report['experiment_id']}.txt"

        if Path(filename).name != filename:
            raise ReportGeneratorError(
                "Filename must not contain directory paths."
            )

        if not filename.endswith(".txt"):
            raise ReportGeneratorError(
                "Text report filename must end with .txt."
            )

        metrics = report["metrics"]

        lines = [
            "ENTERPRISE AGENTBENCH REPORT",
            "=" * 40,
            f"Experiment ID: {report['experiment_id']}",
            f"Model: {report['model_name']}",
            "",
            "TASK PERFORMANCE",
            "-" * 40,
            f"Total tasks: {report['total_tasks']}",
            f"Successful tasks: {report['successful_tasks']}",
            f"Failed tasks: {report['failed_tasks']}",
            f"Average execution time: "
            f"{report['average_execution_time']} seconds",
            "",
            "BENCHMARK METRICS",
            "-" * 40,
        ]

        for metric_name, metric_value in metrics.items():
            lines.append(
                f"{metric_name}: {metric_value}"
            )

        lines.extend([
            "",
            "INDIVIDUAL TASK RESULTS",
            "-" * 40,
        ])

        for task in report["task_results"]:
            lines.extend([
                f"Task ID: {task.get('task_id', 'Unknown')}",
                f"Category: {task.get('category', 'Unknown')}",
                f"Difficulty: {task.get('difficulty', 'Unknown')}",
                f"Completed: {task.get('completed', False)}",
                f"Execution time: "
                f"{task.get('execution_time', 0)} seconds",
                f"Termination reason: "
                f"{task.get('termination_reason', 'Unknown')}",
                "",
            ])

        output_path = self.output_directory / filename

        try:
            output_path.write_text(
                "\n".join(lines),
                encoding="utf-8",
            )

        except OSError as exc:
            raise ReportGeneratorError(
                f"Could not save text report: {exc}"
            ) from exc

        return output_path