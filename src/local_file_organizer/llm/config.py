import os 
from dataclasses import dataclass

@dataclass(frozen=True)
class OllamaConfig:
    base_url: str = "http://localhost:11434"
    model: str = "qwen3:1.7b"
    timeout_seconds: float = 120
    def __post_init__(self) -> None:
        if not self.base_url.strip():
            raise ValueError("Ollama base_url cannot be empty")
        if not self.model.strip():
            raise ValueError("Ollama model can not be empty")
        if self.timeout_seconds <=0:
            raise ValueError("timeout_seconds must be greater than 0")

    @classmethod
    def from_env(cls) -> "OllamaConfig":
        """ Build configuration from envionment variables. """
        return cls(
            base_url = os.getenv(
                "OLLAMA_BASE_URL",
                "http://localhost:11434"
            ).rstrip("/"),
            model= os.getenv(
                "OLLAMA_MODEL",
                "qwen3:1.7b",
            ),
            timeout_seconds=float(
                os.getenv("OLLAMA_TIMEOUT_SECONDS","120")
            ),
        )

