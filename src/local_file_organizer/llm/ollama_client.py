from dataclasses import dataclass
from typing import Literal
import httpx
from local_file_organizer.llm.config import OllamaConfig

MessageRole = Literal["system","user","assistant"]

@dataclass(frozen=True)
class ChatMessage:
    role:MessageRole
    content: str

class OllamaError(Exception):
    """Base exception for Ollama client errors"""

class OllamaConnectionError(OllamaError):
    """Raised when the client can not connect to Ollama."""

class OllamaResponseError(OllamaError):
    """Raised when Ollama returns an invalid response"""

class OllamaClient:
    def __init__(
            self,
            config: OllamaConfig | None = None,
            *,
            transport: httpx.BaseTransport | None = None
    ) -> None:
        self.config = config or OllamaConfig.from_env()
        self._http_client = httpx.Client(
            base_url= self.config.base_url,
            timeout=self.config.timeout_seconds,
            transport=transport
        )


    def chat(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float | None = None 
    ) -> str:
        """
        Send messages to Ollama abd resturn the assistance's response
        """

        if not messages:
            raise ValueError("At least one message is required")

        payload: dict = {
            "model": self.config.model,
            "messages":[
                {
                    "role":message.role,
                    "content":message.content
                }
                for message in messages
            ],
            "stream": False   
        }

        if temperature is not None:
            payload["options"] = {"temperature":temperature}
        try:
            response = self._http_client.post(
                "/api/chat",
                json=payload
            )

            response.raise_for_status()

        except httpx.TimeoutException as exc:
            raise OllamaConnectionError(
                "The request to Ollama timed out."
            ) from exc
        except httpx.RequestError as exc:
            raise OllamaConnectionError(
                f"Could not connect to Ollama: {exc}"
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise OllamaResponseError(
                f"Ollama returned HTTP {exc.response.status_code}: "
                f"{exc.response.text}"
            ) 

        try:
            data = response.json()
            content = data["message"]["content"]

            if not isinstance(content,str):
                raise TypeError("Response content is not a string")

            return content
        except (ValueError, KeyError, TypeError) as exc:
            raise OllamaResponseError(
                "Ollama returned an invalid chat response"
            ) from exc

    def close(self) -> None:
        self._http_client.close()
    def __enter__(self)->"OllamaClient":
        return self
    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close