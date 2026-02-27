import csv
from pathlib import Path


def write_results_tsv(results, tsv_path: Path, run_id: str) -> None:
    """Write benchmark results to a TSV file."""
    fieldnames = [
        "run_id",
        "task_id",
        "trial_name",
        "is_resolved",
        "failure_mode",
        "environment",
        "agent",
        "model_name",
        "input_tokens",
        "output_tokens",
        "num_turns",
        "runtime_ms",
        "cost_usd",
    ]

    with open(tsv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        for r in results.results:
            writer.writerow({
                "run_id": run_id,
                "task_id": r.task_id,
                "trial_name": r.trial_name,
                "is_resolved": r.is_resolved,
                "failure_mode": r.failure_mode.value if r.failure_mode else None,
                "environment": r.environment,
                "agent": r.agent,
                "model_name": r.model_name,
                "input_tokens": r.input_tokens,
                "output_tokens": r.output_tokens,
                "num_turns": r.num_turns,
                "runtime_ms": r.runtime_ms,
                "cost_usd": r.cost_usd,
            })
