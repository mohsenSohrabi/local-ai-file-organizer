import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)

from local_file_organizer.agent.runtime import AgentRuntime
from local_file_organizer.llm.config import OllamaConfig
from local_file_organizer.llm.ollama_client import OllamaClient
from local_file_organizer.safety.approval import HumanApproval
from local_file_organizer.services.classifier import FileClassifier
from local_file_organizer.services.executor import FileExecutor
from local_file_organizer.services.operation_manager import OperationManager
from local_file_organizer.services.planner import FilePlanner
from local_file_organizer.storage.operation_log import OperationLog


console = Console()

DEFAULT_LOG_FILE = Path("data") / "operations.jsonl"


def create_operation_manager(
    log_file: Path,
    approval: HumanApproval | None = None,
) -> OperationManager:
    """Create services required for approved moves and undo operations."""

    log_file.parent.mkdir(parents=True, exist_ok=True)

    executor = FileExecutor()

    if approval is None:
        approval = HumanApproval()

    operation_log = OperationLog(log_file)

    return OperationManager(
        executor=executor,
        approval=approval,
        operation_log=operation_log,
    )


def create_agent(
    operation_manager: OperationManager,
) -> tuple[AgentRuntime, OllamaClient]:
    """Create the agent runtime with its Ollama-backed classifier."""

    config = OllamaConfig.from_env()

    ollama_client = OllamaClient(config)
    classifier = FileClassifier(ollama_client)

    agent = AgentRuntime(
        classifier=classifier,
        planner=FilePlanner(),
        operation_manager=operation_manager,
    )

    return agent, ollama_client


def command_organize(args: argparse.Namespace) -> int:
    root_directory = Path(args.directory).expanduser()

    if not root_directory.exists():
        console.print(
            f"[bold red]Error:[/bold red] "
            f"Directory does not exist: {root_directory}"
        )
        return 1

    if not root_directory.is_dir():
        console.print(
            f"[bold red]Error:[/bold red] "
            f"Path is not a directory: {root_directory}"
        )
        return 1

    ollama_client: OllamaClient | None = None

    try:
        console.print()
        console.rule("[bold cyan]Local AI File Organizer[/bold cyan]")

        console.print(
            f"[bold]Directory:[/bold] {root_directory.resolve()}"
        )
        console.print(
            f"[bold]Recursive:[/bold] "
            f"{'Yes' if args.recursive else 'No'}"
        )
        console.print(
            "[dim]Files will only be moved after your approval.[/dim]"
        )
        console.print()

        with Progress(
            SpinnerColumn(spinner_name="dots"),
            TextColumn("[bold cyan]{task.description}"),
            BarColumn(bar_width=35),
            TaskProgressColumn(),
            TextColumn("[dim]{task.completed}/{task.total}"),
            TimeElapsedColumn(),
            console=console,
            transient=False,
        ) as progress:

            task_id = progress.add_task(
                "Scanning directory...",
                total=None,
            )

            # Pause the progress display while asking for human approval.
            def pause_progress() -> None:
                progress.stop()

            def resume_progress() -> None:
                progress.start()

            approval = HumanApproval(
                before_interaction=pause_progress,
                after_interaction=resume_progress,
            )

            operation_manager = create_operation_manager(
                args.log_file,
                approval=approval,
            )

            agent, ollama_client = create_agent(operation_manager)

            def update_progress(
                current: int,
                total: int,
                scanned_file,
            ) -> None:
                if total == 0:
                    progress.update(
                        task_id,
                        total=1,
                        completed=1,
                        description="[green]No files found",
                    )
                    return

                filename = (
                    scanned_file.name
                    if scanned_file is not None
                    else "Preparing..."
                )

                progress.update(
                    task_id,
                    total=total,
                    completed=current,
                    description=(
                        f"[bold cyan]Processing: [white]{filename}"
                    ),
                )

            result = agent.run(
                root_directory,
                recursive=args.recursive,
                progress_callback=update_progress,
            )

        # The Progress context has now finished.
        # Close the Ollama client exactly once.
        ollama_client.close()
        ollama_client = None

        # Organization summary.
        console.print()
        console.rule("[bold green]Organization Summary[/bold green]")

        console.print(
            f"[bold]Files scanned:[/bold] {result.scanned_count}"
        )
        console.print(
            f"[bold green]Files moved:[/bold green] {result.moved_count}"
        )
        console.print(
            f"[bold yellow]Files rejected:[/bold yellow] "
            f"{result.rejected_count}"
        )
        console.print(
            f"[bold red]Files failed:[/bold red] {result.failed_count}"
        )

        if result.failed_count:
            console.print()
            console.rule("[bold red]Errors[/bold red]")

            for item in result.files:
                if item.error:
                    console.print(
                        f"\n[bold]File:[/bold] {item.scanned_file.path}"
                    )
                    console.print(
                        f"[bold]Status:[/bold] "
                        f"[red]{item.status.value}[/red]"
                    )
                    console.print(
                        f"[bold]Error:[/bold] {item.error}"
                    )

        console.print()

        if result.succeeded:
            console.print(
                "[bold green]Organization run completed![/bold green]"
            )
        else:
            console.print(
                "[bold yellow]Organization completed with errors."
                "[/bold yellow]"
            )

        return 0 if result.succeeded else 1

    except Exception as exc:
        console.print(
            f"\n[bold red]Error while organizing files:[/bold red] "
            f"{exc}"
        )
        return 1

    finally:
        if ollama_client is not None:
            ollama_client.close()


def command_history(args: argparse.Namespace) -> int:
    try:
        operation_log = OperationLog(args.log_file)

        records = operation_log.get_all()
        reversible = operation_log.get_reversible_operations()

        reversible_ids = {
            record.operation_id
            for record in reversible
        }

        if not records:
            console.print(
                "[yellow]No operations have been recorded yet.[/yellow]"
            )
            return 0

        console.print()
        console.rule("[bold cyan]Operation History[/bold cyan]")

        for record in reversed(records):
            console.print(
                f"\n[bold cyan]Operation ID:[/bold cyan] "
                f"{record.operation_id}"
            )
            console.print(f"[bold]Event:[/bold] {record.event_type}")
            console.print(f"[bold]Source:[/bold] {record.source}")
            console.print(
                f"[bold]Destination:[/bold] {record.destination}"
            )
            console.print(
                f"[bold]Timestamp:[/bold] {record.timestamp}"
            )

            if record.size_bytes is not None:
                console.print(
                    f"[bold]Size:[/bold] {record.size_bytes} bytes"
                )

            if record.method:
                console.print(f"[bold]Method:[/bold] {record.method}")

            if record.category:
                console.print(
                    f"[bold]Category:[/bold] "
                    f"{record.category}/{record.subcategory}"
                )

            if record.confidence is not None:
                console.print(
                    f"[bold]Confidence:[/bold] "
                    f"{record.confidence:.2f}"
                )

            if record.error:
                console.print(
                    f"[bold red]Error:[/bold red] {record.error}"
                )

            if record.event_type == "move_succeeded":
                status = (
                    "[green]Can be undone[/green]"
                    if record.operation_id in reversible_ids
                    else "[dim]Already undone[/dim]"
                )
                console.print(f"[bold]Undo status:[/bold] {status}")

            console.print("[dim]" + "-" * 55 + "[/dim]")

        return 0

    except Exception as exc:
        console.print(
            f"[bold red]Error reading operation history:[/bold red] "
            f"{exc}"
        )
        return 1


def command_undo(args: argparse.Namespace) -> int:
    try:
        operation_manager = create_operation_manager(args.log_file)

        console.print()
        console.rule("[bold cyan]Undo Operation[/bold cyan]")
        console.print(
            f"Preparing to undo: [bold]{args.operation_id}[/bold]"
        )

        result = operation_manager.undo(
            root_directory=args.directory,
            operation_id=args.operation_id,
        )

        if result is None:
            console.print(
                "[yellow]Undo was cancelled or rejected.[/yellow]"
            )
            return 0

        console.print()
        console.print(
            "[bold green]Undo completed successfully![/bold green]"
        )
        console.print(f"[bold]Source:[/bold] {result.source}")
        console.print(
            f"[bold]Destination:[/bold] {result.destination}"
        )
        console.print(f"[bold]Method:[/bold] {result.method}")

        return 0

    except Exception as exc:
        console.print(
            f"[bold red]Error undoing operation:[/bold red] {exc}"
        )
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="local-organizer",
        description="Organize files using a local AI model.",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    # Organize command.
    organize_parser = subparsers.add_parser(
        "organize",
        help="Organize files in a directory.",
    )

    organize_parser.add_argument(
        "directory",
        help="Directory to organize.",
    )

    organize_parser.add_argument(
        "--recursive",
        action="store_true",
        help="Scan subdirectories recursively.",
    )

    organize_parser.add_argument(
        "--log-file",
        type=Path,
        default=DEFAULT_LOG_FILE,
        help=f"Operation log path (default: {DEFAULT_LOG_FILE}).",
    )

    organize_parser.set_defaults(func=command_organize)

    # History command.
    history_parser = subparsers.add_parser(
        "history",
        help="Show recorded operations.",
    )

    history_parser.add_argument(
        "--log-file",
        type=Path,
        default=DEFAULT_LOG_FILE,
        help=f"Operation log path (default: {DEFAULT_LOG_FILE}).",
    )

    history_parser.set_defaults(func=command_history)

    # Undo command.
    undo_parser = subparsers.add_parser(
        "undo",
        help="Undo a previously successful move.",
    )

    undo_parser.add_argument(
        "operation_id",
        help="ID of the operation to undo.",
    )

    undo_parser.add_argument(
        "--directory",
        required=True,
        help="Root directory containing the organized files.",
    )

    undo_parser.add_argument(
        "--log-file",
        type=Path,
        default=DEFAULT_LOG_FILE,
        help=f"Operation log path (default: {DEFAULT_LOG_FILE}).",
    )

    undo_parser.set_defaults(func=command_undo)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
