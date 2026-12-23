
import json
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from local_file_organizer.services.planner import PlannedMove


EventType = Literal[
    "move_succeeded",
    "move_failed",
    "undo_succeeded",
    "undo_failed",
]


class OperationLogError(Exception):
    """Raised when operation history cannot be read or written."""


@dataclass(frozen=True)
class OperationRecord:
    operation_id: str
    timestamp: str
    event_type: EventType

    source: str
    destination: str

    size_bytes: int | None
    method: str | None

    category: str
    subcategory: str
    confidence: float
    reason: str

    error: str | None = None
    reverses_operation_id: str | None = None


class OperationLog:
    """
    Append-only JSON Lines operation history.

    Each line represents one filesystem operation event.
    Existing records are never modified or deleted.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser()
        self._lock = threading.Lock()

    def _append(self, record: OperationRecord) -> None:
        """Append one complete JSON record."""

        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)

            serialized = json.dumps(
                asdict(record),
                ensure_ascii=False,
            ) + "\n"

            # A single append-mode write keeps individual records
            # together for ordinary single-process usage.
            with self._lock:
                with self.path.open(
                    "a",
                    encoding="utf-8",
                    newline="\n",
                ) as file:
                    file.write(serialized)
                    file.flush()

        except (OSError, TypeError, ValueError) as exc:
            raise OperationLogError(
                f"Could not write operation log: {self.path}"
            ) from exc

    def _read_all(self) -> list[OperationRecord]:
        """Read and validate all records."""

        if not self.path.exists():
            return []

        records: list[OperationRecord] = []

        try:
            with self.path.open("r", encoding="utf-8") as file:
                for line_number, line in enumerate(file, start=1):
                    if not line.strip():
                        continue

                    try:
                        data = json.loads(line)
                        records.append(OperationRecord(**data))
                    except (json.JSONDecodeError, TypeError, ValueError) as exc:
                        raise OperationLogError(
                            f"Invalid operation log entry at "
                            f"line {line_number}."
                        ) from exc

        except OSError as exc:
            raise OperationLogError(
                f"Could not read operation log: {self.path}"
            ) from exc

        return records

    def record_move_success(
        self,
        planned_move: PlannedMove,
        result,
    ) -> OperationRecord:
        """Record a successfully executed move."""

        record = OperationRecord(
            operation_id=str(uuid4()),
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="move_succeeded",
            source=str(result.source),
            destination=str(result.destination),
            size_bytes=result.size_bytes,
            method=result.method,
            category=planned_move.category,
            subcategory=planned_move.subcategory,
            confidence=planned_move.confidence,
            reason=planned_move.reason,
        )

        self._append(record)
        return record

    def record_move_failure(
        self,
        planned_move: PlannedMove,
        error: Exception,
    ) -> OperationRecord:
        """Record a failed move attempt."""

        record = OperationRecord(
            operation_id=str(uuid4()),
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="move_failed",
            source=str(planned_move.source),
            destination=str(planned_move.destination),
            size_bytes=None,
            method=None,
            category=planned_move.category,
            subcategory=planned_move.subcategory,
            confidence=planned_move.confidence,
            reason=planned_move.reason,
            error=str(error),
        )

        self._append(record)
        return record

    def record_undo_success(
        self,
        original: OperationRecord,
        result,
    ) -> OperationRecord:
        """Record a successful undo of an earlier operation."""

        record = OperationRecord(
            operation_id=str(uuid4()),
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="undo_succeeded",
            source=str(result.source),
            destination=str(result.destination),
            size_bytes=result.size_bytes,
            method=result.method,
            category=original.category,
            subcategory=original.subcategory,
            confidence=original.confidence,
            reason=f"Undo of operation {original.operation_id}",
            reverses_operation_id=original.operation_id,
        )

        self._append(record)
        return record

    def record_undo_failure(
        self,
        original: OperationRecord,
        error: Exception,
    ) -> OperationRecord:
        """Record an unsuccessful undo attempt."""

        record = OperationRecord(
            operation_id=str(uuid4()),
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="undo_failed",
            source=original.destination,
            destination=original.source,
            size_bytes=None,
            method=None,
            category=original.category,
            subcategory=original.subcategory,
            confidence=original.confidence,
            reason=f"Undo of operation {original.operation_id}",
            error=str(error),
            reverses_operation_id=original.operation_id,
        )

        self._append(record)
        return record

    def get_all(self) -> list[OperationRecord]:
        """Return all operation events in chronological order."""

        return self._read_all()

    def get_operation(
        self,
        operation_id: str,
    ) -> OperationRecord | None:
        """Find an operation event by its ID."""

        for record in self._read_all():
            if record.operation_id == operation_id:
                return record

        return None

    def get_reversible_operations(self) -> list[OperationRecord]:
        """
        Return successful moves that have not been successfully undone.

        Failed undo attempts do not make an operation non-reversible.
        """

        records = self._read_all()

        successfully_undone = {
            record.reverses_operation_id
            for record in records
            if record.event_type == "undo_succeeded"
        }

        return [
            record
            for record in records
            if record.event_type == "move_succeeded"
            and record.operation_id not in successfully_undone
        ]
