from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class QLoRAConfig:
    r: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    bias: str = "none"
    task_type: str = "CAUSAL_LM"
    load_in_4bit: bool = True
    bnb_4bit_quant_type: str = "nf4"
    bnb_4bit_use_double_quant: bool = True

    def __post_init__(self) -> None:
        if self.r < 1:
            raise ValueError("r must be at least 1.")
        if self.lora_alpha < 1:
            raise ValueError("lora_alpha must be at least 1.")
        if not 0.0 <= self.lora_dropout < 1.0:
            raise ValueError("lora_dropout must be between 0.0 and 1.0.")

    def to_dict(self) -> dict:
        return asdict(self)
