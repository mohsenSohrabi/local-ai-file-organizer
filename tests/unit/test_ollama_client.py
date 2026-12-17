from local_file_organizer.llm.config import OllamaConfig
import httpx
from local_file_organizer.llm.ollama_client import (
    ChatMessage,
    OllamaClient,
    OllamaConnectionError,
    OllamaResponseError,
)
import pytest

def create_client(handler):
    transport = httpx.MockTransport(handler)

    return OllamaClient(
        OllamaConfig(
            base_url="http://localhost:11434",
            model="qwen3.5:2b",
        ),
        transport=transport,
    )

def test_chat_returns_assistant_response():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"

        return httpx.Response(
            200,
            json={
                "message": {
                    "role": "assistant",
                    "content": "Hello! How can I help?",
                },
                "done": True,
            },
        )

    with create_client(handler) as client:
        result = client.chat([
            ChatMessage(role="user", content="Hello"),
        ])

    assert result == "Hello! How can I help?"


def test_chat_sends_correct_payload():
    def handler(request: httpx.Request) -> httpx.Response:
        import json

        payload = json.loads(request.content)

        assert payload["model"] == "qwen3.5:2b"
        assert payload["stream"] is False
        assert payload["messages"] == [
            {"role": "user", "content": "Organize my files"}
        ]

        return httpx.Response(
            200,
            json={
                "message": {
                    "role": "assistant",
                    "content": "I can help with that.",
                }
            },
        )

    with create_client(handler) as client:
        result = client.chat([
            ChatMessage(
                role="user",
                content="Organize my files",
            ),
        ])

    assert result == "I can help with that."

def test_chat_supports_temperature():
    def handler(request: httpx.Request) -> httpx.Response:
        import json

        payload = json.loads(request.content)

        assert payload["options"]["temperature"] == 0.2

        return httpx.Response(
            200,
            json={
                "message": {
                    "role": "assistant",
                    "content": "OK",
                }
            },
        )

    with create_client(handler) as client:
        client.chat(
            [ChatMessage(role="user", content="Hello")],
            temperature=0.2,
        )


def test_chat_rejects_empty_messages():
    with create_client(
        lambda request: httpx.Response(200, json={})
    ) as client:
        with pytest.raises(ValueError):
            client.chat([])


def test_chat_handles_invalid_response():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": "data"})

    with create_client(handler) as client:
        with pytest.raises(OllamaResponseError):
            client.chat([
                ChatMessage(role="user", content="Hello"),
            ])


def test_chat_handles_http_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            500,
            text="Internal server error",
        )

    with create_client(handler) as client:
        with pytest.raises(OllamaResponseError):
            client.chat([
                ChatMessage(role="user", content="Hello"),
            ])


def test_chat_handles_connection_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    with create_client(handler) as client:
        with pytest.raises(OllamaConnectionError):
            client.chat([
                ChatMessage(role="user", content="Hello"),
            ])

def test_chat_sends_json_schema():
    import json

    schema = {
        "type": "object",
        "properties": {
            "category": {"type": "string"},
            "confidence": {"type": "number"},
        },
        "required": ["category", "confidence"],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)

        assert payload["format"] == schema

        return httpx.Response(
            200,
            json={
                "message": {
                    "role": "assistant",
                    "content": '{"category": "documents", "confidence": 0.9}',
                }
            },
        )

    with create_client(handler) as client:
        client.chat(
            [ChatMessage(role="user", content="Classify a file")],
            response_format=schema,
        )