from local_file_organizer.llm.config import OllamaConfig
import httpx
from local_file_organizer.llm.ollama_client import (
    ChatMessage,
    OllamaClient,
    OllamaConnectionError,
    OllamaResponseError,
)

def create_client(handler):
    transport = httpx.MockTransport(handler)

    return OllamaClient(
        OllamaConfig(
            base_url="http://localhost:11434",
            model="qwen3:1.7b",
        ),
        transport=transport,
    )

