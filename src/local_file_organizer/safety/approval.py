
from collections.abc import Callable
from local_file_organizer.services.planner import PlannedMove


InteractionCallback = Callable[[], None]


class HumanApproval:
    """Requests explicit human approval before a file move."""

    def __init__(
        self,
        input_fn: Callable[[str], str] = input,
        output_fn: Callable[[str], None] = print,
        before_interaction: InteractionCallback | None = None,
        after_interaction: InteractionCallback | None = None,
    ) -> None:
        self._input_fn = input_fn
        self._output_fn = output_fn
        self._before_interaction = before_interaction
        self._after_interaction = after_interaction

    def request_approval(
        self,
        planned_move: PlannedMove,
    ) -> bool:
        """Display a move proposal and request user approval."""

        if self._before_interaction:
            self._before_interaction()

        try:
            self._output_fn("")
            self._output_fn("=" * 60)
            self._output_fn("FILE ORGANIZATION APPROVAL")
            self._output_fn("=" * 60)

            self._output_fn(
                f"Source:      {planned_move.source}"
            )
            self._output_fn(
                f"Destination: {planned_move.destination}"
            )
            self._output_fn(
                f"Category:    {planned_move.category}"
            )
            self._output_fn(
                f"Subcategory: {planned_move.subcategory}"
            )
            self._output_fn(
                f"Confidence:  {planned_move.confidence:.2%}"
            )
            self._output_fn(
                f"Reason:      {planned_move.reason}"
            )

            self._output_fn("-" * 60)

            while True:
                try:
                    response = self._input_fn(
                        "Do you approve this move? [y/n]: "
                    ).strip().lower()

                except (EOFError, KeyboardInterrupt):
                    self._output_fn("\nApproval cancelled.")
                    return False

                if response in ("y", "yes"):
                    self._output_fn("Operation approved.")
                    return True

                if response in ("n", "no"):
                    self._output_fn("Operation rejected.")
                    return False

                self._output_fn(
                    "Invalid response. Please enter 'y' or 'n'."
                )

        finally:
            if self._after_interaction:
                self._after_interaction()
