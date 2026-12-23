
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from local_file_organizer.services.planner import PlannedMove
from local_file_organizer.storage.operation_log import (
    OperationLog,
    OperationLogError,
)


@pytest.fixture
def log(tmp_path):
    return OperationLog(tmp_path / "operations.jsonl")


@pytest.fixture
def plan(tmp_path):
    source = tmp_path / "invoice.pdf"
    destination = tmp_path / "documents" / "invoice.pdf"

    return PlannedMove(
        source=source,
        destination=destination,
        category="documents",
        subcategory="pdf",
        confidence=0.95,
        reason="PDF document",
    )


@pytest.fixture
def result(plan):
    return SimpleNamespace(
        source=plan.source,
        destination=plan.destination,
        size_bytes=1024,
        method="hard_link",
    )


def test_successful_move_is_logged(log, plan, result):
    record = log.record_move_success(plan, result)

    assert record.event_type == "move_succeeded"
    assert record.source == str(plan.source)
    assert record.destination == str(plan.destination)
    assert record.size_bytes == 1024
    assert record.category == "documents"
    assert record.confidence == 0.95
    assert record.error is None

    assert log.get_operation(record.operation_id) == record


def test_failed_move_is_logged(log, plan):
    record = log.record_move_failure(
        plan,
        OSError("Permission denied"),
    )

    assert record.event_type == "move_failed"
    assert record.error == "Permission denied"
    assert record.method is None


def test_multiple_events_are_appended(log, plan, result):
    first = log.record_move_success(plan, result)
    second = log.record_move_failure(plan, OSError("Failed"))

    records = log.get_all()

    assert len(records) == 2
    assert records[0].operation_id == first.operation_id
    assert records[1].operation_id == second.operation_id


def test_successful_undo_is_logged(log, plan, result):
    original = log.record_move_success(plan, result)

    reverse_result = SimpleNamespace(
        source=plan.destination,
        destination=plan.source,
        size_bytes=1024,
        method="hard_link",
    )

    undo_record = log.record_undo_success(
        original,
        reverse_result,
    )

    assert undo_record.event_type == "undo_succeeded"
    assert undo_record.reverses_operation_id == original.operation_id


def test_successful_undo_removes_original_from_reversible_list(
    log,
    plan,
    result,
):
    original = log.record_move_success(plan, result)

    reverse_result = SimpleNamespace(
        source=plan.destination,
        destination=plan.source,
        size_bytes=1024,
        method="hard_link",
    )

    log.record_undo_success(original, reverse_result)

    assert log.get_reversible_operations() == []


def test_failed_undo_does_not_remove_reversible_operation(
    log,
    plan,
    result,
):
    original = log.record_move_success(plan, result)

    log.record_undo_failure(
        original,
        OSError("Permission denied"),
    )

    reversible = log.get_reversible_operations()

    assert len(reversible) == 1
    assert reversible[0].operation_id == original.operation_id


def test_get_operation_returns_none_for_unknown_id(log):
    assert log.get_operation("unknown") is None


def test_empty_log_returns_empty_list(log):
    assert log.get_all() == []


def test_corrupted_log_raises_error(tmp_path):
    log_path = tmp_path / "operations.jsonl"
    log_path.write_text(
        '{"operation_id": "valid"}\n',
        encoding="utf-8",
    )

    log = OperationLog(log_path)

    with pytest.raises(OperationLogError):
        log.get_all()


def test_log_is_valid_json_lines(log, plan, result):
    log.record_move_success(plan, result)

    lines = log.path.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 1

    parsed = json.loads(lines[0])

    assert parsed["event_type"] == "move_succeeded"
    assert parsed["operation_id"]
