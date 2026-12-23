
import errno
import os
import shutil
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from local_file_organizer.services.planner import PlannedMove
from local_file_organizer.safety.validation import (
    OperationValidator,
    ValidationError,
)


class ExecutionError(Exception):
    """Raised when a file move cannot be completed safely."""


@dataclass(frozen=True)
class MoveResult:
    """Describes the result of a successfully executed file move."""

    source: Path
    destination: Path
    size_bytes: int
    method: Literal["hard_link", "copy_delete"]


class FileExecutor:
    """
    Executes validated file moves.

    Existing destination files are never overwritten.
    """

    # Errors for which a copy-based fallback may be appropriate.
    _LINK_FALLBACK_ERRORS = {
        errno.EXDEV,
        errno.EPERM,
        errno.EACCES,
        errno.ENOSYS,
        errno.EINVAL,
        getattr(errno, "ENOTSUP", errno.EINVAL),
        getattr(errno, "EOPNOTSUPP", errno.EINVAL),
    }

    def __init__(
        self,
        validator: OperationValidator | None = None,
    ) -> None:
        self._validator = validator or OperationValidator()

    def execute(
        self,
        root_directory: str | Path,
        planned_move: PlannedMove,
    ) -> MoveResult:
        """
        Execute a previously approved file move.

        This method does not request human approval.
        The caller must obtain approval before calling it.
        """

        try:
            # First validation: reject an unsafe plan before changing
            # the filesystem.
            self._validator.validate(root_directory, planned_move)

            root = Path(root_directory).expanduser().resolve(strict=True)
            source = Path(planned_move.source).expanduser().resolve(
                strict=True
            )
            destination = (
                Path(planned_move.destination)
                .expanduser()
                .resolve(strict=False)
            )

            size_bytes = source.stat().st_size

            # Create missing destination directories.
            destination.parent.mkdir(parents=True, exist_ok=True)

            # Second validation: the filesystem may have changed
            # while directories were being created.
            self._validator.validate(root, planned_move)

            # Re-resolve paths after the second validation.
            source = Path(planned_move.source).expanduser().resolve(
                strict=True
            )
            destination = (
                Path(planned_move.destination)
                .expanduser()
                .resolve(strict=False)
            )

            # First try a hard-link-based move.
            try:
                self._link_then_remove(source, destination)

                return MoveResult(
                    source=source,
                    destination=destination,
                    size_bytes=size_bytes,
                    method="hard_link",
                )

            except OSError as exc:
                # Never fall back if the destination already exists.
                if isinstance(exc, FileExistsError):
                    raise ExecutionError(
                        f"Destination already exists: {destination}"
                    ) from exc

                # Some filesystems do not support hard links.
                # Cross-device moves also require another strategy.
                if exc.errno not in self._LINK_FALLBACK_ERRORS:
                    raise

            # Fallback: exclusive copy followed by source deletion.
            self._copy_then_remove(source, destination)

            return MoveResult(
                source=source,
                destination=destination,
                size_bytes=size_bytes,
                method="copy_delete",
            )

        except ValidationError as exc:
            raise ExecutionError(
                f"File move validation failed: {exc}"
            ) from exc

        except ExecutionError:
            raise

        except (OSError, RuntimeError) as exc:
            raise ExecutionError(
                f"Could not move file: {exc}"
            ) from exc

    @staticmethod
    def _link_then_remove(
        source: Path,
        destination: Path,
    ) -> None:
        """
        Create a hard link at the destination, then remove the source.

        os.link fails if the destination already exists.
        """

        os.link(source, destination)

        try:
            source.unlink()
        except OSError as exc:
            # The destination link was created by this operation.
            # Remove it if the original source could not be removed.
            try:
                destination.unlink()
            except OSError as cleanup_exc:
                raise ExecutionError(
                    "Source could not be removed and destination "
                    "cleanup also failed. Both paths may exist: "
                    f"{source} and {destination}"
                ) from cleanup_exc

            raise ExecutionError(
                f"Destination was created, but source could not "
                f"be removed: {source}"
            ) from exc

    @staticmethod
    def _copy_then_remove(
        source: Path,
        destination: Path,
    ) -> None:
        """
        Copy a file without overwriting the destination.

        The destination is created with O_EXCL, which fails if
        another file or symbolic link already occupies that path.
        The source is deleted only after the copy and metadata
        preservation succeed.
        """

        source_stat = source.stat()

        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL

        # Preserve ordinary permission bits where possible.
        mode = stat.S_IMODE(source_stat.st_mode)

        destination_fd = os.open(
            destination,
            flags,
            mode,
        )

        try:
            with source.open("rb") as source_file:
                with os.fdopen(destination_fd, "wb") as destination_file:
                    shutil.copyfileobj(
                        source_file,
                        destination_file,
                    )
                    destination_file.flush()
                    os.fsync(destination_file.fileno())

            # Preserve timestamps and other file metadata.
            shutil.copystat(source, destination)

            # Delete the source only after the destination is complete.
            source.unlink()

        except BaseException:
            # If the copy or source deletion fails, remove the
            # destination created by this operation.
            try:
                destination.unlink(missing_ok=True)
            except OSError as cleanup_exc:
                raise ExecutionError(
                    "File operation failed and incomplete destination "
                    f"could not be cleaned up: {destination}"
                ) from cleanup_exc

            raise
