from pathlib import Path
from local_file_organizer.services.planner import PlannedMove

class ValidationError(Exception):
    """ Raised when a proposed file operation is unsafe"""

class OperationValidator:
    """
    Independently validate a planned file move.
    This class does not modify the filesystem.
    """
    def validate(
            self,
            root_directory: str | Path,
            planned_move: PlannedMove
    ) -> None:
        """
        Validate a proposed move.
        Raises:
            ValidationError: if the operation is unsafe.
        """
        # 1. Validate and resolve the organization root.
        try:
            root = Path(root_directory).expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ValidationError(
                f"Organization root does not exist or cannot be resolved: "
                f"{root_directory}"
            ) from exc

        if not root.is_dir():
            raise ValidationError(
                f"Organization root is not a directory: {root}"
            )

        # 2. Validate and resolve the source.
        try:
            source = Path(planned_move.source).expanduser().resolve(
                strict=True
            )
        except (OSError, RuntimeError) as exc:
            raise ValidationError(
                f"Source file does not exist or cannot be resolved: "
                f"{planned_move.source}"
            ) from exc

        if not source.is_file():
            raise ValidationError(
                f"Source is not a regular file: {source}"
            )

        # 3. Ensure source is inside the organization root.
        try:
            source.relative_to(root)
        except ValueError as exc:
            raise ValidationError(
                "Source file is outside the organization root."
            ) from exc

        # 4. Resolve the destination without requiring it to exist.
        #
        # resolve(strict=False) resolves existing parent directories
        # and symbolic links, even when the final directories do not
        # exist yet.
        try:
            destination = (
                Path(planned_move.destination)
                .expanduser()
                .resolve(strict=False)
            )
        except (OSError, RuntimeError) as exc:
            raise ValidationError(
                f"Destination cannot be resolved: "
                f"{planned_move.destination}"
            ) from exc

        # 5. Ensure destination is inside the organization root.
        try:
            destination.relative_to(root)
        except ValueError as exc:
            raise ValidationError(
                "Destination is outside the organization root."
            ) from exc

        # 6. Source and destination must be different.
        if source == destination:
            raise ValidationError(
                "Source and destination are identical."
            )
        # 7. Reject an existing destination.
        #
        # is_symlink() also catches dangling symbolic links,
        # for which exists() can return False.
        if destination.exists() or destination.is_symlink():
            raise ValidationError(
                f"Destination already exists: {destination}"
            )

        # 8. Validate the destination parent.
        parent = destination.parent

        if parent.exists() and not parent.is_dir():
            raise ValidationError(
                f"Destination parent is not a directory: {parent}"
            )