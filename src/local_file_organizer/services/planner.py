import re
from dataclasses import dataclass
from pathlib import Path

from local_file_organizer.agent.models import FileClassification
from local_file_organizer.services.scanner import ScannedFile

class PlanningError(Exception):
    """Raised when an organization plan can not be created."""

@dataclass(frozen=True)
class PlannedMove:
    source: Path
    destination: Path
    category: str
    subcategory: str
    confidence: float
    reason: str

def _safe_folder_name(value:str) -> str:
    """
    Convert a category or subcategory into a safe folder name.
    Only letters, numbers, hyphens, and underscores are retained
    """

    normalized = value.strip().lower()

    normalized = re.sub(
        r"[^a-z0-9_-]+",
        "-",
        normalized,
    ) 

    normalized = normalized.strip("-_")

    if not normalized:
        raise PlanningError("Invalid folder name.")

    return normalized

class FilePlanner:
    def plan(
        self,
        root_directory: str | Path,
        scanned_file: ScannedFile,
        classification: FileClassification,    
    ) -> PlannedMove:
        """
        Create a propsed destination without modifying the filesystem.
        """
        try:
            root = Path(root_directory).expanduser().resolve(strict=True)
        except OSError as exc:
            raise PlanningError(
                f"Root path does not exist: {root_directory}"
            ) from exc

        if not root.is_dir():
            raise PlanningError(
                f"Root path is not a directory: {root}"
            )
        try:
            source = scanned_file.path.resolve(strict=True)
        except OSError as exc:
            raise PlanningError(
                f"Source file does not exist: {scanned_file.path}"
            ) from exc
        if not source.is_file():
            raise PlanningError(
                f"Source path is not a file: {source}"
            )
        
        # Ensure thee source belongs to the directory being organized
        try:
            source.relative_to(root)
        
        except ValueError as exc:
            raise PlanningError(
                "Source file is outside the organization root."
            ) from exc

        category = _safe_folder_name(
            classification.category.value
        )
        
        subcategory = _safe_folder_name(
            classification.subcategory
        )

        destination=(
            root
            / category
            / subcategory
            /source.name
        )

        # Ensure the proposed destination remains inside root.
        try:
            destination.relative_to(root)
        
        except ValueError as exc:
            raise PlanningError(
                "Destination is outside the organization root."
            ) from exc

        if source == destination:
            raise PlanningError(
                "Source and destination are identical"
            )

        return PlannedMove(
            source=source,
            destination=destination,
            category=category,
            subcategory=subcategory,
            confidence=classification.confidence,
            reason=classification.reason
        )