from datetime import datetime,timezone
from pathlib import Path
import pytest
from local_file_organizer.services.scanner import (
    scan_directory,
    ScannedFile)

def test_scans_files_and_returns_metadata(tmp_path: Path) -> None:
    report = tmp_path / "report.PDF"
    report.write_text("sample report", encoding="utf-8")

    result = scan_directory(tmp_path)

    assert len(result) == 1

    scanned_file = result[0]

    assert isinstance(scanned_file, ScannedFile)
    assert scanned_file.path == report
    assert scanned_file.name == "report.PDF"
    assert scanned_file.extension == ".pdf"
    assert scanned_file.size_bytes == len("sample report".encode("utf-8"))

    assert isinstance(scanned_file.modified_at, datetime)
    assert scanned_file.modified_at.tzinfo == timezone.utc


def test_scans_recursively_when_enabled(tmp_path: Path) -> None:
    report = tmp_path / "report.pdf"
    report.write_text("report", encoding="utf-8")

    nested = tmp_path / "nested"
    nested.mkdir()

    notes = nested / "notes.txt"
    notes.write_text("notes", encoding="utf-8")

    result = scan_directory(tmp_path, recursive=True)

    assert [file.path for file in result] == [
        nested / "notes.txt",
        report,
    ]


def test_does_not_scan_subdirectories_by_default(
    tmp_path: Path,
) -> None:
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "notes.txt").write_text("notes", encoding="utf-8")

    assert scan_directory(tmp_path) == []


def test_returns_empty_list_for_empty_directory(
    tmp_path: Path,
) -> None:
    assert scan_directory(tmp_path) == []


def test_raises_for_missing_directory(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"

    with pytest.raises(FileNotFoundError):
        scan_directory(missing)


def test_raises_when_path_is_a_file(tmp_path: Path) -> None:
    file_path = tmp_path / "file.txt"
    file_path.write_text("content", encoding="utf-8")

    with pytest.raises(NotADirectoryError):
        scan_directory(file_path)


def test_results_are_sorted_case_insensitively(
    tmp_path: Path,
) -> None:
    names = ["zebra.txt", "Apple.txt", "banana.txt"]

    for name in names:
        (tmp_path / name).write_text("content", encoding="utf-8")

    result = scan_directory(tmp_path)

    assert [file.name for file in result] == [
        "Apple.txt",
        "banana.txt",
        "zebra.txt",
    ]
