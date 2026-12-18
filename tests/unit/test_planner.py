
from datetime import datetime, timezone
from pathlib import Path

import pytest

from local_file_organizer.agent.models import (
    FileCategory,
    FileClassification,
)
from local_file_organizer.services.planner import (
    FilePlanner,
    PlanningError,
)
from local_file_organizer.services.scanner import ScannedFile


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return tmp_path


@pytest.fixture
def sample_file(root: Path) -> ScannedFile:
    file_path = root / "invoice.pdf"
    file_path.write_text("sample", encoding="utf-8")

    return ScannedFile(
        path=file_path,
        name="invoice.pdf",
        extension=".pdf",
        size_bytes=6,
        modified_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def classification() -> FileClassification:
    return FileClassification(
        category=FileCategory.DOCUMENTS,
        subcategory="finance",
        confidence=0.95,
        reason="The filename suggests a financial invoice.",
    )


def test_creates_expected_destination(
    root: Path,
    sample_file: ScannedFile,
    classification: FileClassification,
) -> None:
    planner = FilePlanner()

    result = planner.plan(
        root,
        sample_file,
        classification,
    )

    assert result.source == sample_file.path.resolve()

    assert result.destination == (
        root.resolve()
        / "documents"
        / "finance"
        / "invoice.pdf"
    )

    assert result.category == "documents"
    assert result.subcategory == "finance"
    assert result.confidence == 0.95


def test_does_not_move_file(
    root: Path,
    sample_file: ScannedFile,
    classification: FileClassification,
) -> None:
    planner = FilePlanner()

    planner.plan(root, sample_file, classification)

    assert sample_file.path.exists()

    assert not (
        root / "documents" / "finance" / "invoice.pdf"
    ).exists()


def test_sanitizes_subcategory(
    root: Path,
    sample_file: ScannedFile,
) -> None:
    planner = FilePlanner()

    malicious_classification = FileClassification(
        category=FileCategory.DOCUMENTS,
        subcategory="../../secret",
        confidence=0.8,
        reason="Test classification.",
    )

    result = planner.plan(
        root,
        sample_file,
        malicious_classification,
    )

    assert result.destination == (
        root.resolve()
        / "documents"
        / "secret"
        / "invoice.pdf"
    )


def test_rejects_source_outside_root(
    tmp_path: Path,
    classification: FileClassification,
) -> None:
    root = tmp_path / "root"
    root.mkdir()

    outside = tmp_path / "outside.pdf"
    outside.write_text("content", encoding="utf-8")

    scanned_file = ScannedFile(
        path=outside,
        name=outside.name,
        extension=".pdf",
        size_bytes=7,
        modified_at=datetime.now(timezone.utc),
    )

    with pytest.raises(PlanningError):
        FilePlanner().plan(root, scanned_file, classification)


def test_rejects_missing_source(
    root: Path,
    classification: FileClassification,
) -> None:
    missing = root / "missing.pdf"

    scanned_file = ScannedFile(
        path=missing,
        name=missing.name,
        extension=".pdf",
        size_bytes=0,
        modified_at=datetime.now(timezone.utc),
    )

    with pytest.raises(PlanningError):
        FilePlanner().plan(root, scanned_file, classification)


def test_rejects_missing_root(
    tmp_path: Path,
    sample_file: ScannedFile,
    classification: FileClassification,
) -> None:
    missing_root = tmp_path / "missing"

    with pytest.raises(PlanningError):
        FilePlanner().plan(
            missing_root,
            sample_file,
            classification,
        )
