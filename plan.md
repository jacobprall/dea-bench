# DEA-Bench: Data Engineering Agent Benchmark

## Design Principles

- **Local/emulated first** — all environments run on Docker (DuckDB, Postgres, Airflow, MinIO). Cloud platforms added later as variants.
- **Airflow when needed** — Airflow is the orchestrator for pipeline tasks, but most tasks don't require it.
- **Deterministic** — all source data is static fixtures. No mock APIs, no random failures, no network dependencies.
- **Binary pass/fail** — every task is resolved or not. No partial credit.
- **Same skeleton as ade-bench** — task directory pattern, Docker isolation, setup/agent/test lifecycle, TrialResults, pass@k scoring all carry over.

## Architecture: What Changes from ade-bench

Four things generalize:

1. **Environments** — tasks declare an `environment` field (`duckdb`, `postgres`, `airflow-postgres`) instead of `db_type`/`project_type`. Maps to docker-compose files in `shared/environments/`.
2. **Test runner** — generic `run-tests.sh` that runs both `*.sql` (query returns rows = fail) and `*.sh` (exit code != 0 = fail) test files. Emits `[dea-bench] PASS|FAIL test_name` lines.
3. **Parser** — `GenericParser` scrapes `[dea-bench]` output format alongside the inherited `DbtParser`.
4. **Task taxonomy** — tasks span SQL transforms, pipeline/DAG work, config/infrastructure, and governance — not just dbt models.

Everything else (harness lifecycle, Docker execution, terminal/tmux, plugin system, agent interaction, results models) is reused.

---

## Phase 1: Foundation (current)

Goal: working harness that can run postgres-based tasks end-to-end.

### Build order

1. **Directory structure + pyproject.toml**
2. **Core models** — `harness_models.py`, `config.py`
3. **Parsers** — `base_parser.py`, `generic_parser.py`, `parser_factory.py`
4. **Environments** — `shared/environments/postgres/docker-compose.yaml`, Dockerfiles
5. **Test infrastructure** — `shared/scripts/run-tests.sh`, `run_sql.py`, `run_sql.sh`
6. **Setup modules** — `setup_orchestrator.py`, `postgres_setup.py`, `duckdb_setup.py`, `base_setup.py`
7. **Trial handler** — `trial_handler.py` with `environment` field
8. **Harness** — `harness.py` fork, dbt assumptions removed
9. **Terminal module** — `tmux_session.py`, `docker_compose_manager.py`, `terminal.py`
10. **Utils** — `logger.py`, `timeout_manager.py`, `results_writer.py`, `dataset.py`
11. **CLI** — `main.py` entry point
12. **Sample tasks (postgres):**
    - `merge-upsert-001` — write a MERGE/upsert statement
    - `schema-migration-001` — ALTER TABLE preserving data
    - `data-quality-check-001` — write quality assertions on a table

### Environments in Phase 1

| Environment | Services | Docker Compose |
|---|---|---|
| `duckdb` | Single container with DuckDB + Python | `shared/environments/duckdb/` |
| `postgres` | Postgres 15 + client container | `shared/environments/postgres/` |

### Task `task.yaml` schema

```yaml
task_id: string
description: string
difficulty: easy | medium | hard
tags: [string]
prompts:
  - key: base
    prompt: string
author_name: string
author_email: string
environment: duckdb | postgres | airflow-postgres   # NEW — replaces db_type/project_type
test_setup: string | null                            # optional script run before tests
variants:
  - environment: postgres
  - environment: duckdb
```

### Test assertion patterns

- **SQL tests** (`*.sql`): query returns 0 rows = PASS, any rows = FAIL
- **Shell tests** (`*.sh`): exit code 0 = PASS, non-zero = FAIL
- Both emit `[dea-bench] PASS|FAIL test_name` to stdout for the parser

---

## Phase 2: Airflow + Pipeline Tasks

Goal: add Airflow environment and pipeline-oriented tasks.

### Build order

1. **Airflow environment** — `shared/environments/airflow-postgres/docker-compose.yaml`
   - Airflow webserver + scheduler + triggerer
   - Postgres (Airflow metadata DB + task target DB)
   - Client container with Airflow CLI
2. **`airflow_setup.py`** — wait for Airflow healthy, copy DAG files, trigger DAG parsing
3. **Pipeline tasks (5):**
   - `fix-broken-dag-001` — fix import error in Airflow DAG
   - `fix-dag-cycle-001` — resolve circular dependency
   - `add-dag-task-001` — add new task to existing DAG with correct deps
   - `elt-pipeline-001` — CSV → Postgres → transform pipeline
   - `idempotent-pipeline-001` — make a pipeline re-runnable without duplicating data

### Test patterns for Airflow tasks

- `dag_loads.sh` — verify DAG parses via `DagBag` API
- `dag_runs.sh` — verify DAG executes via `airflow dags test`
- SQL assertions on target tables post-execution

---

## Phase 3: Object Storage + Advanced Transforms

Goal: add MinIO (S3-compatible) and more complex data engineering tasks.

### Build order

1. **MinIO environment** — `shared/environments/minio-postgres/docker-compose.yaml`
2. **`minio_setup.py`** — create buckets, seed fixture files
3. **Tasks (5):**
   - `s3-ingest-001` — read from S3 bucket, load to Postgres
   - `scd-type2-001` — implement slowly-changing dimension logic
   - `partitioning-001` — set up table partitioning for performance
   - `backup-restore-001` — create backup/restore scripts
   - `data-lake-organize-001` — organize raw files into partitioned structure

---

## Phase 4: Governance + Multi-System

Goal: governance tasks and tasks spanning multiple systems.

### Build order

1. **Tasks (5):**
   - `column-masking-001` — implement PII masking on sensitive columns
   - `row-level-security-001` — set up RLS policies
   - `data-retention-001` — implement retention/purge logic
   - `access-control-001` — configure role-based access
   - `cross-db-replicate-001` — replicate data between two Postgres instances

### Evaluation additions

- Multi-table assertions (changes across fact + dimension + audit)
- State assertions (before/after snapshots)

---

## Phase 5: Multi-Platform Variants

Goal: same tasks, different platforms.

### Build order

1. **Dagster environment** — `shared/environments/dagster-postgres/docker-compose.yaml`
2. **Prefect environment** — `shared/environments/prefect-postgres/docker-compose.yaml`
3. **Variant expansion** — pipeline tasks get orchestrator variants:
   ```yaml
   variants:
     - environment: airflow-postgres
     - environment: dagster-postgres
   ```
4. **Leaderboard support** — compare agent performance across platforms

---

## Directory Layout

```
dea-bench/
├── plan.md
├── pyproject.toml
├── README.md
├── docker/
│   └── base/
│       ├── Dockerfile.postgres-client
│       └── Dockerfile.airflow
├── dea_bench/
│   ├── __init__.py
│   ├── harness.py
│   ├── harness_models.py
│   ├── config.py
│   ├── cli/
│   │   ├── __init__.py
│   │   └── main.py
│   ├── handlers/
│   │   ├── __init__.py
│   │   ├── trial_handler.py
│   │   ├── file_diff_handler.py
│   │   └── asciinema_handler.py
│   ├── parsers/
│   │   ├── __init__.py
│   │   ├── base_parser.py
│   │   ├── generic_parser.py
│   │   └── parser_factory.py
│   ├── setup/
│   │   ├── __init__.py
│   │   ├── setup_orchestrator.py
│   │   ├── base_setup.py
│   │   ├── duckdb_setup.py
│   │   └── postgres_setup.py
│   ├── terminal/
│   │   ├── __init__.py
│   │   ├── terminal.py
│   │   ├── tmux_session.py
│   │   └── docker_compose_manager.py
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── base_agent.py
│   │   └── agent_factory.py
│   └── utils/
│       ├── __init__.py
│       ├── logger.py
│       ├── timeout_manager.py
│       ├── results_writer.py
│       └── dataset.py
├── shared/
│   ├── environments/
│   │   ├── duckdb/
│   │   │   └── docker-compose.yaml
│   │   └── postgres/
│   │       ├── docker-compose.yaml
│   │       └── init.sql
│   ├── scripts/
│   │   ├── run-tests.sh
│   │   ├── run_sql.py
│   │   └── run_sql.sh
│   └── defaults/
│       └── run-tests.sh
└── tasks/
    ├── merge-upsert-001/
    ├── schema-migration-001/
    └── data-quality-check-001/
```
