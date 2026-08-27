from __future__ import annotations

import time
from contextlib import ExitStack
from pathlib import Path

import httpx
import typer
from rich.console import Console
from rich.table import Table

from ragbench.core.configuration import ExperimentConfig

app = typer.Typer(help="RAGBench experiment CLI", no_args_is_help=True)
console = Console()
_SUPPORTED_SUFFIXES = {".pdf", ".docx", ".txt", ".md"}


def client(api_url: str) -> httpx.Client:
    return httpx.Client(base_url=api_url.rstrip("/"), timeout=120.0, trust_env=False)


@app.command()
def ingest(
    path: Path,
    dataset: str = typer.Option("CLI dataset", help="Name for the created dataset."),
    api_url: str = typer.Option("http://localhost:8000/api", envvar="RAGBENCH_API_URL"),
) -> None:
    """Create a dataset and ingest supported documents from a directory."""
    if not path.is_dir():
        raise typer.BadParameter("path must be a directory")
    files = sorted(
        file for file in path.rglob("*") if file.is_file() and file.suffix.lower() in _SUPPORTED_SUFFIXES
    )
    if not files:
        raise typer.BadParameter("no supported documents found")

    with client(api_url) as http:
        response = http.post(
            "/datasets",
            json={"name": dataset, "description": f"Imported from {path.name}"},
        )
        response.raise_for_status()
        dataset_id = response.json()["id"]
        try:
            for start in range(0, len(files), 50):
                batch = files[start : start + 50]
                with ExitStack() as stack:
                    multipart = [
                        (
                            "files",
                            (file.name, stack.enter_context(file.open("rb")), "application/octet-stream"),
                        )
                        for file in batch
                    ]
                    upload = http.post(f"/datasets/{dataset_id}/documents", files=multipart)
                    upload.raise_for_status()
        except Exception:
            # Avoid leaving a half-imported dataset if a later batch fails.
            http.delete(f"/datasets/{dataset_id}")
            raise
    console.print(f"[green]Ingested {len(files)} documents[/green] into dataset {dataset_id}")


@app.command("validate-config")
def validate_config(path: Path) -> None:
    """Validate and normalize an experiment YAML file."""
    config = ExperimentConfig.from_yaml(path.read_text(encoding="utf-8"))
    console.print(config.to_yaml())


@app.command()
def run(
    config: Path,
    dataset_id: str | None = typer.Option(None),
    api_url: str = typer.Option("http://localhost:8000/api", envvar="RAGBENCH_API_URL"),
    wait: bool = typer.Option(True, "--wait/--no-wait", help="Wait for completion and print metrics."),
    poll_seconds: float = typer.Option(1.0, min=0.2, max=30.0),
    wait_timeout_seconds: float = typer.Option(3600.0, min=1.0, help="Maximum CLI wait time."),
) -> None:
    """Start an experiment from YAML and, by default, wait for the persisted result."""
    raw = config.read_text(encoding="utf-8")
    parsed = ExperimentConfig.from_yaml(raw)
    if dataset_id is None:
        import yaml

        dataset_id = (yaml.safe_load(raw) or {}).get("dataset_id")
    if not dataset_id:
        raise typer.BadParameter("provide --dataset-id or set dataset_id in the YAML file")

    with client(api_url) as http:
        response = http.post(
            "/experiments",
            json={"dataset_id": dataset_id, "config": parsed.model_dump()},
        )
        response.raise_for_status()
        run_id = response.json()["id"]
        console.print(f"Started run [bold]{run_id}[/bold]")
        if not wait:
            return
        wait_started = time.monotonic()
        while True:
            if time.monotonic() - wait_started > wait_timeout_seconds:
                console.print(f"[yellow]Timed out waiting for run {run_id}.[/yellow]")
                raise typer.Exit(code=2)
            current = http.get(f"/experiments/{run_id}")
            current.raise_for_status()
            payload = current.json()
            if payload["status"] in {"completed", "failed"}:
                break
            time.sleep(poll_seconds)

    if payload["status"] == "failed":
        console.print(f"[red]Experiment failed:[/red] {payload.get('error') or 'unknown error'}")
        raise typer.Exit(code=1)
    metrics = payload.get("aggregate_metrics") or {}
    console.print(
        f"[green]Completed[/green] hit_rate={_fmt(metrics.get('hit_rate'))} "
        f"mrr={_fmt(metrics.get('mrr'))} latency_ms={_fmt(metrics.get('latency_ms'))}"
    )


@app.command()
def compare(
    run_ids: list[str],
    api_url: str = typer.Option("http://localhost:8000/api", envvar="RAGBENCH_API_URL"),
) -> None:
    """Compare two or more completed runs from the same dataset."""
    if len(run_ids) < 2:
        raise typer.BadParameter("provide at least two run IDs")
    with client(api_url) as http:
        response = http.post("/experiments/compare", json={"run_ids": run_ids})
        response.raise_for_status()
    table = Table("Run", "Strategy", "Top K", "Hit rate", "MRR", "Answer score", "Latency ms", "Index ms")
    for item in response.json():
        config, metrics = item["config"], item.get("aggregate_metrics") or {}
        table.add_row(
            item["id"][:8],
            config["retrieval"]["strategy"],
            str(config["retrieval"]["top_k"]),
            _fmt(metrics.get("hit_rate")),
            _fmt(metrics.get("mrr")),
            _fmt(metrics.get("answer_similarity")),
            _fmt(metrics.get("latency_ms")),
            _fmt(metrics.get("indexing_time_ms")),
        )
    console.print(table)


def _fmt(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)
