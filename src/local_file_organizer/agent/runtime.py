
from collections.abc import Callable
from pathlib import Path

from local_file_organizer.agent.state import (
    AgentRunResult,
    FileProcessingResult,
    FileProcessingStatus,
)
from local_file_organizer.services.classifier import FileClassifier
from local_file_organizer.services.operation_manager import OperationManager
from local_file_organizer.services.planner import FilePlanner
from local_file_organizer.services.scanner import (
    ScannedFile,
    scan_directory,
)


class AgentRuntimeError(Exception):
    """Raised when the agent cannot start or scan a directory."""


ScannerFunction = Callable[..., list[ScannedFile]]

ProgressCallback = Callable[
    [int, int, ScannedFile | None],
    None,
]


class AgentRuntime:
    """
    Coordinates the complete local file organization workflow.

    Workflow:
        1. Scan directory.
        2. Classify each file.
        3. Create a move plan.
        4. Request human approval.
        5. Execute the approved move.
        6. Record the operation.

    OperationManager handles approval, execution, and logging.

    ProgressCallback allows external interfaces (CLI, GUI, etc.)
    to monitor processing progress without coupling the runtime
    to a particular presentation library.
    """

    def __init__(
        self,
        classifier: FileClassifier,
        planner: FilePlanner,
        operation_manager: OperationManager,
        scanner: ScannerFunction | None = None,
    ) -> None:
        self._classifier = classifier
        self._planner = planner
        self._operation_manager = operation_manager
        self._scanner = scanner or scan_directory

    def run(
        self,
        root_directory: str | Path,
        *,
        recursive: bool = False,
        progress_callback: ProgressCallback | None = None,
    ) -> AgentRunResult:
        """
        Organize files inside a directory.

        Each file is processed independently. A failure on one file
        does not stop the processing of other files.
        """

        # 1. Validate the root directory.
        try:
            root = (
                Path(root_directory)
                .expanduser()
                .resolve(strict=True)
            )
        except (OSError, RuntimeError) as exc:
            raise AgentRuntimeError(
                f"Directory does not exist: {root_directory}"
            ) from exc

        if not root.is_dir():
            raise AgentRuntimeError(
                f"Path is not a directory: {root}"
            )

        # 2. Scan the directory.
        try:
            scanned_files = self._scanner(
                root,
                recursive=recursive,
            )
        except Exception as exc:
            raise AgentRuntimeError(
                f"Could not scan directory: {root}"
            ) from exc

        total_files = len(scanned_files)
        results: list[FileProcessingResult] = []

        # Notify the interface that scanning is complete.
        if progress_callback:
            progress_callback(0, total_files, None)

        # 3. Process each file independently.
        for index, scanned_file in enumerate(
            scanned_files,
            start=1,
        ):
            # Notify the UI which file is about to be processed.
            if progress_callback:
                progress_callback(
                    index - 1,
                    total_files,
                    scanned_file,
                )

            result = self._process_file(
                root,
                scanned_file,
            )

            results.append(result)

            # Notify the UI that this file has finished processing.
            if progress_callback:
                progress_callback(
                    index,
                    total_files,
                    scanned_file,
                )

        # 4. Return after ALL files have been processed.
        # This also works when the directory is empty.
        return AgentRunResult(
            root_directory=root,
            files=tuple(results),
        )

    def _process_file(
        self,
        root_directory: Path,
        scanned_file: ScannedFile,
    ) -> FileProcessingResult:
        """Process one scanned file through the complete workflow."""

        # Step A: Classify.
        try:
            classification = self._classifier.classify(
                scanned_file
            )
        except Exception as exc:
            return FileProcessingResult(
                scanned_file=scanned_file,
                status=FileProcessingStatus.CLASSIFICATION_FAILED,
                error=str(exc),
            )

        # Step B: Create a plan.
        try:
            planned_move = self._planner.plan(
                root_directory,
                scanned_file,
                classification,
            )
        except Exception as exc:
            return FileProcessingResult(
                scanned_file=scanned_file,
                status=FileProcessingStatus.PLANNING_FAILED,
                classification=classification,
                error=str(exc),
            )

        # Step C: Request approval, execute, and log.
        #
        # OperationManager handles human approval.
        # FileExecutor validates again before moving.
        try:
            move_result = (
                self._operation_manager.execute_approved_move(
                    root_directory,
                    planned_move,
                )
            )
        except Exception as exc:
            return FileProcessingResult(
                scanned_file=scanned_file,
                status=FileProcessingStatus.OPERATION_FAILED,
                classification=classification,
                planned_move=planned_move,
                error=str(exc),
            )

        # None means that the user rejected the operation.
        if move_result is None:
            return FileProcessingResult(
                scanned_file=scanned_file,
                status=FileProcessingStatus.REJECTED,
                classification=classification,
                planned_move=planned_move,
            )

        return FileProcessingResult(
            scanned_file=scanned_file,
            status=FileProcessingStatus.MOVED,
            classification=classification,
            planned_move=planned_move,
            move_result=move_result,
        )
