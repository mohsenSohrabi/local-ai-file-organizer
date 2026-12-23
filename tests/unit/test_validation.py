
from pathlib import Path

import pytest

from local_file_organizer.services.planner import PlannedMove
from local_file_organizer.safety.validation import (
    OperationValidator,
    ValidationError,
)


@pytest.fixture
def validator():
    return OperationValidator()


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


def make_plan(source, destination):
    return PlannedMove(
        source=source,
        destination=destination,
        category="documents",
        subcategory="pdf",
        confidence=0.95,
        reason="PDF document",
    )


def test_valid_move_is_accepted(
    validator,
    organization_root,
    source_file,
):
    destination = (
        organization_root / "documents" / "pdf" / "invoice.pdf"
    )

    plan = make_plan(source_file, destination)

    assert validator.validate(organization_root, plan) is None


def test_missing_root_is_rejected(validator, tmp_path, source_file):
    missing_root = tmp_path / "missing"

    plan = make_plan(
        source_file,
        tmp_path / "documents" / "invoice.pdf",
    )

    with pytest.raises(ValidationError):
        validator.validate(missing_root, plan)


def test_missing_source_is_rejected(
    validator,
    organization_root,
):
    missing_source = organization_root / "missing.pdf"

    plan = make_plan(
        missing_source,
        organization_root / "documents" / "missing.pdf",
    )

    with pytest.raises(ValidationError, match="Source file"):
        validator.validate(organization_root, plan)


def test_source_outside_root_is_rejected(
    validator,
    organization_root,
    tmp_path,
):
    outside_file = tmp_path / "outside.pdf"
    outside_file.write_text("outside")

    plan = make_plan(
        outside_file,
        organization_root / "documents" / "outside.pdf",
    )

    with pytest.raises(ValidationError, match="outside"):
        validator.validate(organization_root, plan)


def test_destination_outside_root_is_rejected(
    validator,
    organization_root,
    source_file,
    tmp_path,
):
    outside_destination = tmp_path / "outside" / "invoice.pdf"

    plan = make_plan(source_file, outside_destination)

    with pytest.raises(ValidationError, match="Destination"):
        validator.validate(organization_root, plan)


def test_identical_source_and_destination_are_rejected(
    validator,
    organization_root,
    source_file,
):
    plan = make_plan(source_file, source_file)

    with pytest.raises(ValidationError, match="identical"):
        validator.validate(organization_root, plan)


def test_existing_destination_is_rejected(
    validator,
    organization_root,
    source_file,
):
    destination = organization_root / "documents" / "invoice.pdf"
    destination.parent.mkdir()
    destination.write_text("existing file")

    plan = make_plan(source_file, destination)

    with pytest.raises(ValidationError, match="already exists"):
        validator.validate(organization_root, plan)


def test_destination_parent_file_is_rejected(
    validator,
    organization_root,
    source_file,
):
    parent_file = organization_root / "documents"
    parent_file.write_text("not a directory")

    destination = parent_file / "invoice.pdf"

    plan = make_plan(source_file, destination)

    with pytest.raises(ValidationError, match="not a directory"):
        validator.validate(organization_root, plan)


def test_destination_symlink_outside_root_is_rejected(
    validator,
    organization_root,
    source_file,
    tmp_path,
):
    outside_directory = tmp_path / "outside"
    outside_directory.mkdir()

    link = organization_root / "documents"
    try:
        link.symlink_to(outside_directory, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Cannot create symlinks on this system: {exc}")

    destination = link / "invoice.pdf"
    plan = make_plan(source_file, destination)

    with pytest.raises(ValidationError, match="Destination"):
        validator.validate(organization_root, plan)
