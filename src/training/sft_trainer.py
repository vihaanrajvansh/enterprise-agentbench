from pathlib import Path
from typing import Any


class SFTTrainerError(Exception):
    pass


class SFTTrainer:
    def __init__(
        self,
        model_name: str,
        dataset_path: str | Path,
        output_directory: str | Path = "results/sft",
    ) -> None:
        if not model_name.strip():
            raise SFTTrainerError("Model name cannot be empty.")

        self.model_name = model_name
        self.dataset_path = Path(dataset_path)
        self.output_directory = Path(output_directory)

    def validate(self) -> None:
        if not self.dataset_path.is_file():
            raise SFTTrainerError(
                f"Dataset file does not exist: {self.dataset_path}"
            )

        if self.dataset_path.stat().st_size == 0:
            raise SFTTrainerError("Dataset file cannot be empty.")

    def train(self, **kwargs: Any) -> Path:
        self.validate()
        self.output_directory.mkdir(parents=True, exist_ok=True)

        raise SFTTrainerError(
            "Training runtime is not configured. Provide a model runtime "
            "and trainer implementation before calling train()."
        )
