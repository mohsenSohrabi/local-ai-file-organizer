
from pathlib import Path

from local_file_organizer.safety.approval import HumanApproval
from local_file_organizer.services.executor import (
    ExecutionError,
    FileExecutor,
    MoveResult,
)
from local_file_organizer.services.planner import PlannedMove
from local_file_organizer.storage.operation_log import (
    OperationLog,
    OperationLogError,
    OperationRecord,
)


class OperationManagerError(Exception):
    """Raised when an operation cannot be managed safely."""


class OperationManager:
    """
    Coordinates approval, execution, logging, and recovery.

    Filesystem operations are always delegated to FileExecutor.
    """

    def __init__(
        self,
        executor: FileExecutor,
        approval: HumanApproval,
        operation_log: OperationLog,
    ) -> None:
        self._executor = executor
        self._approval = approval
        self._operation_log = operation_log

    def execute_approved_move(
        self,
        root_directory: str | Path,
        planned_move: PlannedMove,
    ) -> MoveResult | None:
        """
        Request approval, execute the move, and log its result.

        Returns None when the user rejects the operation.
        """

        approved = self._approval.request_approval(planned_move)

        if not approved:
            return None

        try:
            result = self._executor.execute(
                root_directory,
                planned_move,
            )
        except Exception as exc:
            try:
                self._operation_log.record_move_failure(
                    planned_move,
                    exc,
                )
            except OperationLogError as log_exc:
                raise OperationManagerError(
                    "The move failed, and its failure could not be "
                    "recorded in the operation log."
                ) from log_exc

            raise OperationManagerError(
                f"File move failed: {exc}"
            ) from exc

        # The file has already moved at this point.
        # If logging fails, do not attempt the move again automatically.
        try:
            self._operation_log.record_move_success(
                planned_move,
                result,
            )
        except OperationLogError as exc:
            raise OperationManagerError(
                "The file was moved successfully, but its result "
                "could not be recorded. Check the destination before "
                "retrying."
            ) from exc

        return result

    def undo(
        self,
        root_directory: str | Path,
        operation_id: str,
    ) -> MoveResult | None:
        """
        Undo a previously successful move.

        The original move must not already have been undone.
        Human approval is required for the reverse operation.
        """

        original = self._operation_log.get_operation(operation_id)

        if original is None:
            raise OperationManagerError(
                f"Operation not found: {operation_id}"
            )

        if original.event_type != "move_succeeded":
            raise OperationManagerError(
                "Only successfully completed moves can be undone."
            )

        reversible_ids = {
            record.operation_id
            for record in self._operation_log.get_reversible_operations()
        }

        if operation_id not in reversible_ids:
            raise OperationManagerError(
                "This operation has already been undone."
            )

        # Reverse the original move.
        reverse_plan = PlannedMove(
            source=Path(original.destination),
            destination=Path(original.source),
            category=original.category,
            subcategory=original.subcategory,
            confidence=original.confidence,
            reason=f"Undo: {original.reason}",
        )

        approved = self._approval.request_approval(reverse_plan)

        if not approved:
            return None

        try:
            result = self._executor.execute(
                root_directory,
                reverse_plan,
            )
        except Exception as exc:
            try:
                self._operation_log.record_undo_failure(
                    original,
                    exc,
                )
            except OperationLogError as log_exc:
                raise OperationManagerError(
                    "Undo failed, and the failure could not be logged."
                ) from log_exc

            raise OperationManagerError(
                f"Undo failed: {exc}"
            ) from exc

        try:
            self._operation_log.record_undo_success(
                original,
                result,
            )
        except OperationLogError as exc:
            raise OperationManagerError(
                "The undo succeeded, but its result could not be logged. "
                "Check the filesystem before retrying."
            ) from exc

        return result
