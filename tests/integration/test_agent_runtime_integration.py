
from pathlib import Path
from types import SimpleNamespace

import pytest

from local_file_organizer.agent.models import (
    FileCategory,
    FileClassification,
)
from local_file_organizer.agent.runtime import (
    AgentRuntime,
    AgentRuntimeError,
)
from local_file_organizer.agent.state import FileProcessingStatus
from local_file_organizer.services.planner import (
    FilePlanner,
    PlanningError,
)
from local_file_organizer.services.scanner import scan_directory


class FakeClassifier:
    def __init__(self):
        self.should_fail = False

    def classify(self, scanned_file):
        if self.should_fail:
            raise RuntimeError("Simulated classification failure")

        return FileClassification(
            category=FileCategory.DOCUMENTS,
            subcategory="pdf",
            confidence=0.95,
            reason="PDF document",
        )


class FakeOperationManager:
    def __init__(self, approved=True, should_fail=False):
        self.approved = approved
        self.should_fail = should_fail
        self.executed_plans = []

    def execute_approved_move(self, root_directory, planned_move):
        if self.should_fail:
            raise RuntimeError("Simulated execution failure")

        self.executed_plans.append(planned_move)

        if not self.approved:
            return None

        return SimpleNamespace(
            source=planned_move.source,
            destination=planned_move.destination,
            size_bytes=planned_move.source.stat().st_size,
            method="hard_link",
        )


@pytest.fixture
def organization_root(tmp_path):
    root = tmp_path / "organized"
    root.mkdir()

    (root / "invoice.pdf").write_text("invoice")
    (root / "report.pdf").write_text("report")

    return root


def create_runtime(
    operation_manager=None,
    classifier=None,
    planner=None,
):
    return AgentRuntime(
        classifier=classifier or FakeClassifier(),
        planner=planner or FilePlanner(),
        operation_manager=(
            operation_manager or FakeOperationManager()
        ),
        scanner=scan_directory,
    )


def test_runtime_processes_all_files(organization_root):
    operation_manager = FakeOperationManager()

    runtime = create_runtime(
        operation_manager=operation_manager,
    )

    result = runtime.run(organization_root)

    assert result.scanned_count == 2
    assert result.moved_count == 2
    assert result.rejected_count == 0
    assert result.failed_count == 0

    assert len(operation_manager.executed_plans) == 2


def test_runtime_records_rejected_files(organization_root):
    operation_manager = FakeOperationManager(approved=False)

    runtime = create_runtime(
        operation_manager=operation_manager,
    )

    result = runtime.run(organization_root)

    assert result.scanned_count == 2
    assert result.moved_count == 0
    assert result.rejected_count == 2
    assert result.failed_count == 0


def test_runtime_continues_after_classification_failure(
    organization_root,
):
    class OneFailureClassifier:
        def classify(self, scanned_file):
            if scanned_file.name == "invoice.pdf":
                raise RuntimeError("Classification failed")

            return FileClassification(
                category=FileCategory.DOCUMENTS,
                subcategory="pdf",
                confidence=0.95,
                reason="PDF document",
            )

    operation_manager = FakeOperationManager()

    runtime = create_runtime(
        classifier=OneFailureClassifier(),
        operation_manager=operation_manager,
    )

    result = runtime.run(organization_root)

    assert result.scanned_count == 2
    assert result.failed_count == 1
    assert result.moved_count == 1

    failed = [
        item for item in result.files
        if item.status == FileProcessingStatus.CLASSIFICATION_FAILED
    ]

    assert len(failed) == 1
    assert failed[0].error == "Classification failed"


def test_runtime_records_planning_failure(organization_root):
    class FailingPlanner:
        def plan(self, root_directory, scanned_file, classification):
            raise PlanningError("Cannot create plan")

    runtime = create_runtime(
        planner=FailingPlanner(),
    )

    result = runtime.run(organization_root)

    assert result.failed_count == 2

    assert all(
        item.status == FileProcessingStatus.PLANNING_FAILED
        for item in result.files
    )


def test_runtime_records_operation_failure(organization_root):
    operation_manager = FakeOperationManager(should_fail=True)

    runtime = create_runtime(
        operation_manager=operation_manager,
    )

    result = runtime.run(organization_root)

    assert result.failed_count == 2

    assert all(
        item.status == FileProcessingStatus.OPERATION_FAILED
        for item in result.files
    )


def test_runtime_rejects_missing_directory(tmp_path):
    runtime = create_runtime()

    with pytest.raises(AgentRuntimeError):
        runtime.run(tmp_path / "missing")


def test_runtime_rejects_file_instead_of_directory(tmp_path):
    file_path = tmp_path / "file.txt"
    file_path.write_text("test")

    runtime = create_runtime()

    with pytest.raises(AgentRuntimeError):
        runtime.run(file_path)


def test_runtime_handles_empty_directory(tmp_path):
    empty_directory = tmp_path / "empty"
    empty_directory.mkdir()

    runtime = create_runtime()

    result = runtime.run(empty_directory)

    assert result.scanned_count == 0
    assert result.moved_count == 0
    assert result.failed_count == 0
    assert result.succeeded is True


def test_runtime_supports_recursive_scanning(organization_root):
    nested = organization_root / "nested"
    nested.mkdir()
    (nested / "nested_invoice.pdf").write_text("nested invoice")

    runtime = create_runtime(
        operation_manager=FakeOperationManager(approved=False),
    )

    result = runtime.run(
        organization_root,
        recursive=True,
    )

    assert result.scanned_count == 3
