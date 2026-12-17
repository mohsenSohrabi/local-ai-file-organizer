
import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

import pytest

from local_file_organizer.agent.models import (
    FileCategory,
    FileClassification,
)
from local_file_organizer.llm.ollama_client import (
    OllamaError,
)
from local_file_organizer.services.classifier import (
    ClassificationError,
    FileClassifier,
)
from local_file_organizer.services.scanner import ScannedFile


@pytest.fixture
def sample_file() -> ScannedFile:
    return ScannedFile(
        path=Path("/documents/invoice.pdf"),
        name="invoice.pdf",
        extension=".pdf",
        size_bytes=2048,
        modified_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def mock_ollama() -> Mock:
    return Mock()


@pytest.fixture
def classifier(mock_ollama: Mock) -> FileClassifier:
    return FileClassifier(mock_ollama)


def test_classifies_document(
    classifier: FileClassifier,
    mock_ollama: Mock,
    sample_file: ScannedFile,
) -> None:
    mock_ollama.chat.return_value = json.dumps({
        "category": "documents",
        "subcategory": "finance",
        "confidence": 0.95,
        "reason": "The filename suggests a financial invoice.",
    })

    result = classifier.classify(sample_file)

    assert isinstance(result, FileClassification)
    assert result.category == FileCategory.DOCUMENTS
    assert result.subcategory == "finance"
    assert result.confidence == 0.95


def test_sends_metadata_not_file_contents(
    classifier: FileClassifier,
    mock_ollama: Mock,
    sample_file: ScannedFile,
) -> None:
    mock_ollama.chat.return_value = json.dumps({
        "category": "documents",
        "subcategory": "finance",
        "confidence": 0.9,
        "reason": "Invoice filename.",
    })

    classifier.classify(sample_file)

    messages = mock_ollama.chat.call_args.args[0]
    user_message = messages[1].content

    assert "invoice.pdf" in user_message
    assert ".pdf" in user_message
    assert "2048" in user_message
    assert "file contents" not in user_message


def test_rejects_invalid_category(
    classifier: FileClassifier,
    mock_ollama: Mock,
    sample_file: ScannedFile,
) -> None:
    mock_ollama.chat.return_value = json.dumps({
        "category": "financial_documents",
        "subcategory": "finance",
        "confidence": 0.9,
        "reason": "Invoice filename.",
    })

    with pytest.raises(ClassificationError):
        classifier.classify(sample_file)


def test_rejects_invalid_confidence(
    classifier: FileClassifier,
    mock_ollama: Mock,
    sample_file: ScannedFile,
) -> None:
    mock_ollama.chat.return_value = json.dumps({
        "category": "documents",
        "subcategory": "finance",
        "confidence": 1.5,
        "reason": "Invoice filename.",
    })

    with pytest.raises(ClassificationError):
        classifier.classify(sample_file)


def test_handles_invalid_json(
    classifier: FileClassifier,
    mock_ollama: Mock,
    sample_file: ScannedFile,
) -> None:
    mock_ollama.chat.return_value = "This is not JSON"

    with pytest.raises(ClassificationError):
        classifier.classify(sample_file)


def test_handles_ollama_error(
    classifier: FileClassifier,
    mock_ollama: Mock,
    sample_file: ScannedFile,
) -> None:
    mock_ollama.chat.side_effect = OllamaError("Server unavailable")

    with pytest.raises(ClassificationError):
        classifier.classify(sample_file)


def test_handles_markdown_json_response(
    classifier: FileClassifier,
    mock_ollama: Mock,
    sample_file: ScannedFile,
) -> None:
    mock_ollama.chat.return_value = """```json
{
    "category": "documents",
    "subcategory": "finance",
    "confidence": 0.9,
    "reason": "Invoice filename."
}
```"""

    result = classifier.classify(sample_file)

    assert result.category == FileCategory.DOCUMENTS
