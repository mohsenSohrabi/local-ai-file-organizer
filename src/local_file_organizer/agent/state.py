from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from local_file_organizer.agent.models import FileClassification
from local_file_organizer.services.executor import MoveResult
from local_file_organizer.services.planner import PlannedMove
from local_file_organizer.services.scanner import ScannedFile

class FileProcessingStatus(str, Enum):
    MOVED = "moved"
    REJECTED = "rejected"
    CLASSIFICATION_FAILED = "classification_failed"
    PLANNING_FAILED = "planning_failed"
    OPERATION_FAILED = "operation_failed"

@dataclass(frozen=True)
class FileProcessingResult:
    """Result of processing one scanned file."""
    scanned_file: ScannedFile
    status: FileProcessingStatus

    classification: FileClassification | None = None
    planned_move: PlannedMove | None = None
    move_result: MoveResult | None = None
    error: str | None = None

@dataclass(frozen=True)
class AgentRunResult:
    """Summary of a complete agent run."""

    root_directory: Path
    files: tuple[FileProcessingResult, ...]

    @property
    def scanned_count(self) -> int:
        return len(self.files)

    @property
    def moved_count(self) -> int:
        return sum(
            item.status == FileProcessingStatus.MOVED
            for item in self.files
        )

    @property
    def rejected_count(self) -> int:
        return sum(
            item.status == FileProcessingStatus.REJECTED
            for item in self.files
        )

    @property
    def failed_count(self) -> int:
        return sum(
            item.status in {
                FileProcessingStatus.CLASSIFICATION_FAILED,
                FileProcessingStatus.PLANNING_FAILED,
                FileProcessingStatus.OPERATION_FAILED,
            }
            for item in self.files
        )

    @property
    def succeeded(self) -> bool:
        return self.failed_count == 0
