import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any


class DatasetBuilderError(Exception):
    pass


class DatasetBuilder:
    def build_sft_records(
        self,
        records: Iterable[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        records_list = list(records)
        output = []

        for index, record in enumerate(records_list):
            if not isinstance(record, dict):
                raise DatasetBuilderError(
                    f"Dataset record at index {index} must be a dictionary."
                )

            instruction = record.get("instruction")
            response = record.get("response")

            if not isinstance(instruction, str) or not instruction.strip():
                raise DatasetBuilderError(
                    f"Dataset record at index {index} has no instruction."
                )

            if not isinstance(response, str) or not response.strip():
                raise DatasetBuilderError(
                    f"Dataset record at index {index} has no response."
                )

            output.append(
                {
                    "messages": [
                        {"role": "user", "content": instruction.strip()},
                        {"role": "assistant", "content": response.strip()},
                    ]
                }
            )

        return output

    def write_jsonl(
        self,
        records: Iterable[dict[str, Any]],
        output_path: str | Path,
    ) -> Path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        formatted = self.build_sft_records(records)

        try:
            with path.open("w", encoding="utf-8") as file:
                for record in formatted:
                    file.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError as exc:
            raise DatasetBuilderError(f"Could not write dataset: {exc}") from exc

        return path
