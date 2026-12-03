from pathlib import Path

def scan_directory(
    directory: str | Path,
    *,
    recursive: bool = False,
) -> list[Path]:
    """
    Return files directly inside a directory, or inside its subdirectories
    when recursive=True

    Directories are not included. The function does not modify the filesystem
    """
    root = Path(directory).expanduser()

    if not root.exists():
        raise FileNotFoundError(f"Directory does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Path is not a directory: {root}")
    entries = root.rglob("*") if recursive else root.iterdir()

    return sorted(
        (path for path in entries if path.is_file()),
        key=lambda path: str(path).casefold()
    )