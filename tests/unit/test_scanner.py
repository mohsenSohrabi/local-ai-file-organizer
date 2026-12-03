from pathlib import Path
import pytest
from local_file_organizer.services.scanner import scan_directory

def test_scans_files_in_directory_only(tmp_path: Path) -> None:
    (tmp_path / "report.pdf").write_text("report", encoding="utf-8")
    (tmp_path / "photo.jpg").write_text("photo", encoding="utf-8")

    subdirectory = tmp_path / "nested"
    subdirectory.mkdir()
    (subdirectory / "notes.txt").write_text("notes", encoding="utf-8")

    result = scan_directory(tmp_path)

    assert result == [
        tmp_path / "photo.jpg",
        tmp_path / "report.pdf",
    ]

def test_scans_recursively_when_enabled(tmp_path: Path) -> None:
    (tmp_path / "report.pdf").write_text("report", encoding="utf-8")

    subdirectory = tmp_path / "nested"
    subdirectory.mkdir()
    (subdirectory / "notes.txt").write_text("notes", encoding="utf-8")

    result = scan_directory(tmp_path, recursive=True)

    assert result == [
        tmp_path / "nested" / "notes.txt",
        tmp_path / "report.pdf",
    ]

def test_returns_empty_list_for_empty_directory(tmp_path: Path) -> None:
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