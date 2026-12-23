
from pathlib import Path

from local_file_organizer.services.planner import PlannedMove
from local_file_organizer.safety.approval import HumanApproval


def make_plan():
    return PlannedMove(
        source=Path("/files/invoice.pdf"),
        destination=Path("/files/documents/pdf/invoice.pdf"),
        category="documents",
        subcategory="pdf",
        confidence=0.95,
        reason="The file has a PDF extension.",
    )


def test_user_approves_move():
    approval = HumanApproval(
        input_fn=lambda _: "yes",
        output_fn=lambda _: None,
    )

    assert approval.request_approval(make_plan()) is True


def test_user_approves_with_short_answer():
    approval = HumanApproval(
        input_fn=lambda _: "y",
        output_fn=lambda _: None,
    )

    assert approval.request_approval(make_plan()) is True


def test_user_rejects_move():
    approval = HumanApproval(
        input_fn=lambda _: "no",
        output_fn=lambda _: None,
    )

    assert approval.request_approval(make_plan()) is False


def test_invalid_answer_then_approval():
    answers = iter(["maybe", "yes"])

    approval = HumanApproval(
        input_fn=lambda _: next(answers),
        output_fn=lambda _: None,
    )

    assert approval.request_approval(make_plan()) is True


def test_end_of_input_rejects_operation():
    def simulate_eof(_):
        raise EOFError

    approval = HumanApproval(
        input_fn=simulate_eof,
        output_fn=lambda _: None,
    )

    assert approval.request_approval(make_plan()) is False


def test_keyboard_interrupt_rejects_operation():
    def simulate_interrupt(_):
        raise KeyboardInterrupt

    approval = HumanApproval(
        input_fn=simulate_interrupt,
        output_fn=lambda _: None,
    )

    assert approval.request_approval(make_plan()) is False
