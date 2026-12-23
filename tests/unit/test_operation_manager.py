
from pathlib import Path

import pytest

from local_file_organizer.safety.approval import HumanApproval
from local_file_organizer.services.executor import FileExecutor
from local_file_organizer.services.operation_manager import (
    OperationManager,
    OperationManagerError,
)
from local_file_organizer.services.planner import PlannedMove
from local_file_organizer.storage.operation_log import OperationLog


class FakeApproval:
    def __init__(self, approved=True):
        self.approved = approved

    def request_approval(self, planned_move):
        return self.approved


@pytest.fixture
def organization_root(tmp_path):
    root = tmp_path / "organized"
    root.mkdir()
    return root


@pytest.fixture
def source_file(organization_root):
    source = organization_root / "invoice.pdf"
    source.write_text("sample invoice")
    return source


@pytest.fixture
def manager(tmp_path):
    return OperationManager(
        executor=FileExecutor(),
        approval=FakeApproval(),
        operation_log=OperationLog(tmp_path / "operations.jsonl"),
    )


def make_plan(source, destination):
    return PlannedMove(
        source=source,
        destination=destination,
        category="documents",
        subcategory="pdf",
        confidence=0.95,
        reason="PDF document",
    )


def test_approved_move_is_executed_and_logged(
    manager,
    organization_root,
    source_file,
):
    destination = organization_root / "documents" / "invoice.pdf"
    plan = make_plan(source_file, destination)

    result = manager.execute_approved_move(
        organization_root,
        plan,
    )

    assert result is not None
    assert destination.exists()
    assert not source_file.exists()

    records = manager._operation_log.get_all()

    assert len(records) == 1
    assert records[0].event_type == "move_succeeded"


def test_rejected_move_is_not_executed(
    tmp_path,
    organization_root,
    source_file,
):
    operation_log = OperationLog(tmp_path / "operations.jsonl")

    manager = OperationManager(
        executor=FileExecutor(),
        approval=FakeApproval(approved=False),
        operation_log=operation_log,
    )

    destination = organization_root / "documents" / "invoice.pdf"
    plan = make_plan(source_file, destination)

    result = manager.execute_approved_move(
        organization_root,
        plan,
    )

    assert result is None
    assert source_file.exists()
    assert not destination.exists()
    assert operation_log.get_all() == []


def test_failed_move_is_logged(
    manager,
    organization_root,
):
    missing_source = organization_root / "missing.pdf"
    destination = organization_root / "documents" / "missing.pdf"

    plan = make_plan(missing_source, destination)

    with pytest.raises(OperationManagerError):
        manager.execute_approved_move(
            organization_root,
            plan,
        )

    records = manager._operation_log.get_all()

    assert len(records) == 1
    assert records[0].event_type == "move_failed"


def test_successful_move_can_be_undone(
    manager,
    organization_root,
    source_file,
):
    destination = organization_root / "documents" / "invoice.pdf"
    plan = make_plan(source_file, destination)

    manager.execute_approved_move(organization_root, plan)

    original_record = manager._operation_log.get_all()[0]

    assert destination.exists()
    assert not source_file.exists()

    undo_result = manager.undo(
        organization_root,
        original_record.operation_id,
    )

    assert undo_result is not None
    assert source_file.exists()
    assert not destination.exists()

    records = manager._operation_log.get_all()

    assert len(records) == 2
    assert records[1].event_type == "undo_succeeded"
    assert (
        records[1].reverses_operation_id
        == original_record.operation_id
    )


def test_undo_requires_approval(
    tmp_path,
    organization_root,
    source_file,
):
    log = OperationLog(tmp_path / "operations.jsonl")

    manager = OperationManager(
        executor=FileExecutor(),
        approval=FakeApproval(approved=True),
        operation_log=log,
    )

    destination = organization_root / "documents" / "invoice.pdf"
    plan = make_plan(source_file, destination)

    manager.execute_approved_move(organization_root, plan)

    original = log.get_all()[0]

    manager._approval = FakeApproval(approved=False)

    result = manager.undo(
        organization_root,
        original.operation_id,
    )

    assert result is None
    assert destination.exists()
    assert not source_file.exists()

    assert len(log.get_all()) == 1


def test_already_undone_operation_cannot_be_undone_again(
    manager,
    organization_root,
    source_file,
):
    destination = organization_root / "documents" / "invoice.pdf"
    plan = make_plan(source_file, destination)

    manager.execute_approved_move(organization_root, plan)

    original = manager._operation_log.get_all()[0]

    manager.undo(organization_root, original.operation_id)

    with pytest.raises(
        OperationManagerError,
        match="already been undone",
    ):
        manager.undo(organization_root, original.operation_id)


def test_unknown_operation_cannot_be_undone(manager, organization_root):
    with pytest.raises(OperationManagerError, match="not found"):
        manager.undo(organization_root, "unknown-id")
