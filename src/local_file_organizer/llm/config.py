import os 
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

def _read_bool_env(name:str, default:bool)->bool:
    """Read a boolean environment variable."""
    value = os.getenv(name)

    if value is None:
        return default

    normalized = value.strip().lower()
    if normalized in {"true","1","yes","on"}:
        return True

    if normalized in {"false","0","no","off"}:
        return False
    raise ValueError(
        f"Invalid boolean value for {name}:{value!r}"
    )

@dataclass(frozen=True)
class OllamaConfig:
    base_url: str = "http://localhost:11434"
    model: str = "qwen3.5:2b"
    timeout_seconds: float = 180
    think: bool = False
    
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
                "qwen3.5:2b",
            ),
            timeout_seconds=float(
                os.getenv("OLLAMA_TIMEOUT_SECONDS","180")
            ),
            think=_read_bool_env("OLLAMA_THINK",False),
        )

