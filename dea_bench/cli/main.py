"""DEA-Bench CLI entry point."""

import logging
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

app = typer.Typer(
    name="dea-bench",
    help="Data Engineering Agent Benchmark",
    no_args_is_help=True,
)
console = Console()


@app.command()
def run(
    dataset: Path = typer.Option(
        Path("tasks"),
        "--dataset", "-d",
        help="Path to the tasks directory",
    ),
    output: Path = typer.Option(
        Path("output"),
        "--output", "-o",
        help="Path to write results",
    ),
    run_id: str = typer.Option(
        ...,
        "--run-id", "-r",
        help="Unique identifier for this run",
    ),
    agent: str = typer.Option(
        ...,
        "--agent", "-a",
        help="Agent name to use",
    ),
    model: Optional[str] = typer.Option(
        None,
        "--model", "-m",
        help="Model name (passed to agent)",
    ),
    task_ids: Optional[str] = typer.Option(
        None,
        "--tasks", "-t",
        help="Comma-separated list of task IDs to run",
    ),
    environment: Optional[str] = typer.Option(
        None,
        "--environment", "-e",
        help="Filter tasks by environment (duckdb, postgres, airflow-postgres)",
    ),
    concurrency: int = typer.Option(
        4,
        "--concurrency", "-c",
        help="Number of concurrent trials",
    ),
    attempts: int = typer.Option(
        1,
        "--attempts", "-n",
        help="Number of attempts per task",
    ),
    no_rebuild: bool = typer.Option(
        False,
        "--no-rebuild",
        help="Skip Docker image rebuild",
    ),
    cleanup: bool = typer.Option(
        False,
        "--cleanup",
        help="Remove containers after run",
    ),
    keep_alive: bool = typer.Option(
        False,
        "--keep-alive",
        help="Keep containers alive on failure for debugging",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Enable debug logging",
    ),
):
    """Run the DEA-Bench benchmark."""
    from dea_bench.agents.agent_factory import AgentFactory
    from dea_bench.harness import Harness

    parsed_task_ids = None
    if task_ids:
        parsed_task_ids = [t.strip() for t in task_ids.split(",")]

    agent_factory = AgentFactory(agent_name=agent)

    harness = Harness(
        dataset_path=dataset.resolve(),
        output_path=output.resolve(),
        run_id=run_id,
        agent_factory=agent_factory,
        model_name=model,
        no_rebuild=no_rebuild,
        cleanup=cleanup,
        log_level=logging.DEBUG if verbose else logging.INFO,
        task_ids=parsed_task_ids,
        n_concurrent_trials=concurrency,
        n_attempts=attempts,
        environment_filter=environment,
        keep_alive=keep_alive,
    )

    results = harness.run()

    console.print(f"\n[bold]Results:[/bold] {results.n_resolved}/{len(results.results)} passed")
    console.print(f"[bold]Accuracy:[/bold] {results.accuracy:.1%}")
    if results.pass_at_k:
        for k, v in results.pass_at_k.items():
            console.print(f"[bold]Pass@{k}:[/bold] {v:.1%}")


@app.command()
def list_tasks(
    dataset: Path = typer.Option(
        Path("tasks"),
        "--dataset", "-d",
        help="Path to the tasks directory",
    ),
):
    """List all available tasks."""
    import yaml

    if not dataset.exists():
        console.print(f"[red]Dataset path not found:[/red] {dataset}")
        raise typer.Exit(1)

    for task_dir in sorted(dataset.iterdir()):
        task_yaml = task_dir / "task.yaml"
        if not task_yaml.exists():
            continue

        data = yaml.safe_load(task_yaml.read_text())
        task_id = data.get("task_id", task_dir.name)
        difficulty = data.get("difficulty", "?")
        description = data.get("description", "")
        variants = data.get("variants", [])
        envs = [v.get("environment", "duckdb") for v in variants] or ["duckdb"]

        console.print(
            f"  [bold]{task_id:30s}[/bold]  "
            f"[dim]{difficulty:6s}[/dim]  "
            f"[cyan]{','.join(envs):20s}[/cyan]  "
            f"{description}"
        )


def main():
    app()


if __name__ == "__main__":
    main()
