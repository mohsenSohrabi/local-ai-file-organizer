
import errno
from pathlib import Path

import pytest

from local_file_organizer.services.executor import (
    ExecutionError,
    FileExecutor,
)
from local_file_organizer.services.planner import PlannedMove


@pytest.fixture
def executor():
    return FileExecutor()


@pytest.fixture
def organization_root(tmp_path):
    root = tmp_path / "organized"
    root.mkdir()
    return root


@pytest.fixture
def source_file(organization_root):
    source = organization_root / "invoice.pdf"
    source.write_bytes(b"sample invoice content")
    return source


def make_plan(source, destination):
    return PlannedMove(
        source=source,
        destination=destination,
        category="documents",
        subcategory="pdf",
        confidence=0.95,
        reason="PDF document",
    )


def test_successful_move(
    executor,
    organization_root,
    source_file,
):
    destination = (
        organization_root / "documents" / "pdf" / "invoice.pdf"
    )

    plan = make_plan(source_file, destination)

    result = executor.execute(organization_root, plan)

    assert result.source == source_file
    assert result.destination == destination
    assert result.size_bytes == len(b"sample invoice content")
    assert result.method in {"hard_link", "copy_delete"}

    assert destination.exists()
    assert destination.read_bytes() == b"sample invoice content"
    assert not source_file.exists()


def test_destination_directories_are_created(
    executor,
    organization_root,
    source_file,
):
    destination = (
        organization_root
        / "documents"
        / "pdf"
        / "reports"
        / "invoice.pdf"
    )

    plan = make_plan(source_file, destination)

    executor.execute(organization_root, plan)

    assert destination.exists()
    assert destination.parent.is_dir()


def test_existing_destination_is_never_overwritten(
    executor,
    organization_root,
    source_file,
):
    destination = organization_root / "documents" / "invoice.pdf"
    destination.parent.mkdir()
    destination.write_text("existing content")

    plan = make_plan(source_file, destination)

    with pytest.raises(ExecutionError):
        executor.execute(organization_root, plan)

    assert source_file.exists()
    assert destination.read_text() == "existing content"


def test_missing_source_is_rejected(
    executor,
    organization_root,
):
    missing_source = organization_root / "missing.pdf"
    destination = organization_root / "documents" / "missing.pdf"

    plan = make_plan(missing_source, destination)

    with pytest.raises(ExecutionError):
        executor.execute(organization_root, plan)

    assert not destination.exists()


def test_source_outside_root_is_rejected(
    executor,
    organization_root,
    tmp_path,
):
    outside_source = tmp_path / "outside.pdf"
    outside_source.write_text("outside")

    destination = organization_root / "documents" / "outside.pdf"
    plan = make_plan(outside_source, destination)

    with pytest.raises(ExecutionError):
        executor.execute(organization_root, plan)

    assert outside_source.exists()
    assert not destination.exists()


def test_copy_fallback_on_cross_device_error(
    executor,
    organization_root,
    source_file,
    monkeypatch,
):
    destination = organization_root / "documents" / "invoice.pdf"

    def simulate_cross_device_error(source, destination):
        raise OSError(
            errno.EXDEV,
            "Invalid cross-device link",
        )

    monkeypatch.setattr(
        "local_file_organizer.services.executor.os.link",
        simulate_cross_device_error,
    )

    plan = make_plan(source_file, destination)

    result = executor.execute(organization_root, plan)

    assert result.method == "copy_delete"
    assert destination.exists()
    assert destination.read_bytes() == b"sample invoice content"
    assert not source_file.exists()


def test_copy_failure_preserves_source(
    executor,
    organization_root,
    source_file,
    monkeypatch,
):
    destination = organization_root / "documents" / "invoice.pdf"

    def simulate_cross_device_error(source, destination):
        raise OSError(errno.EXDEV, "Cross-device link")

    def simulate_copy_failure(source, destination):
        raise OSError("Simulated copy failure")

    monkeypatch.setattr(
        "local_file_organizer.services.executor.os.link",
        simulate_cross_device_error,
    )

    monkeypatch.setattr(
        "local_file_organizer.services.executor.shutil.copyfileobj",
        simulate_copy_failure,
    )

    plan = make_plan(source_file, destination)

    with pytest.raises(ExecutionError):
        executor.execute(organization_root, plan)

    assert source_file.exists()
    assert not destination.exists()


def test_source_and_destination_are_identical(
    executor,
    organization_root,
    source_file,
):
    plan = make_plan(source_file, source_file)

    with pytest.raises(ExecutionError):
        executor.execute(organization_root, plan)

    assert source_file.exists()
