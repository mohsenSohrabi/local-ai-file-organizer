from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

@dataclass(frozen=True)
class ScannedFile:
    """Metadata collected for a file discovered by the scanner."""
    path: Path
    name: str
    extension: str
    size_bytes: int
    modified_at: datetime

def scan_directory(
    directory: str | Path,
    *,
    recursive: bool = False,
) -> list[ScannedFile]:
    """
    Scan a directory and return metadata for discovered files

    The scanner only reads filesystem metadata.
    It does not modify, move, or delete files
    """
    root = Path(directory).expanduser()

    if not root.exists():
        raise FileNotFoundError(f"Directory does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Path is not a directory: {root}")
    
    entries = root.rglob("*") if recursive else root.iterdir()

    files: list[ScannedFile] = []

    for path in entries:
        if not path.is_file():
            continue
        stat = path.stat()
        scanned_file = ScannedFile(
            path=path,
            name=path.name,
            extension=path.suffix.lower(),
            size_bytes=stat.st_size,
            modified_at= datetime.fromtimestamp(
                stat.st_mtime,
                tz=timezone.utc
            ),
        )

        files.append(scanned_file)

    return sorted(
        files,
        key= lambda file: str(file.path).casefold()
    )