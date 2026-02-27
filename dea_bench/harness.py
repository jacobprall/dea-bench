"""
DEA-Bench Harness — orchestrates benchmark execution.

Lifecycle per trial:
  1. Spin up Docker environment (based on task's environment field)
  2. Run setup (environment-specific + task-specific setup.sh)
  3. Give agent the task prompt in a terminal session
  4. Run tests (generic test runner: SQL + shell assertions)
  5. Parse results
  6. Record pass/fail
"""

import asyncio
import logging
import shutil
import subprocess
import tempfile
import time
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from typing import Any

from tenacity import RetryError

from dea_bench.agents.agent_factory import AgentFactory
from dea_bench.agents.base_agent import AgentResult, BaseAgent
from dea_bench.config import config as dea_bench_config
from dea_bench.handlers.trial_handler import TrialHandler
from dea_bench.harness_models import (
    BenchmarkResults,
    FailureMode,
    PluginSet,
    RunMetadata,
    TrialResults,
)
from dea_bench.parsers.base_parser import UnitTestStatus, ParserResult
from dea_bench.setup.setup_orchestrator import SetupOrchestrator
from dea_bench.terminal.docker_compose_manager import DockerComposeManager
from dea_bench.terminal.terminal import Terminal, spin_up_terminal
from dea_bench.terminal.tmux_session import TmuxSession
from dea_bench.utils.dataset import Dataset
from dea_bench.utils.logger import logger, log_harness_info, initialize_dynamic_logging
from dea_bench.utils.timeout_manager import TimeoutManager
from dea_bench.utils.results_writer import write_results_tsv


class Harness:
    def __init__(
        self,
        dataset_path: Path,
        output_path: Path,
        run_id: str,
        agent_factory: AgentFactory,
        model_name: str | None = None,
        agent_kwargs: dict[str, Any] | None = None,
        no_rebuild: bool = False,
        cleanup: bool = False,
        log_level: int = logging.INFO,
        task_ids: list[str] | None = None,
        max_episodes: int = 50,
        n_concurrent_trials: int = 4,
        exclude_task_ids: set[str] | None = None,
        n_attempts: int = 1,
        environment_filter: str | None = None,
        keep_alive: bool = False,
        plugin_set_names: list[str] | None = None,
    ):
        self._start_time = datetime.now(timezone.utc).isoformat()

        self._dataset_path = dataset_path
        self._task_ids = task_ids
        self._exclude_task_ids = exclude_task_ids
        self._environment_filter = environment_filter
        self._keep_alive = keep_alive
        self._plugin_set_names = plugin_set_names
        self._plugin_sets: list[PluginSet] = []
        self._current_plugin_set: PluginSet | None = None

        self._output_path = output_path
        self._agent_factory = agent_factory
        self._agent_name = agent_factory.agent_name
        self._model_name = model_name
        self._agent_kwargs = agent_kwargs or {}
        self._run_id = run_id
        self._no_rebuild = no_rebuild
        self._cleanup = cleanup
        self._log_level = log_level
        self._max_episodes = max_episodes
        self._n_concurrent_trials = n_concurrent_trials
        self._n_attempts = n_attempts

        self._init_dataset()
        self._init_plugin_sets()
        self._init_logger()

    # --- Path properties ---

    @property
    def _run_path(self) -> Path:
        return self._output_path / self._run_id

    @property
    def _results_output_path(self) -> Path:
        return self._run_path / "results.json"

    @property
    def _run_metadata_output_path(self) -> Path:
        return self._run_path / "run_metadata.json"

    @property
    def _log_output_path(self) -> Path:
        return self._run_path / "run.log"

    # --- Init ---

    def _init_dataset(self) -> None:
        self._dataset = Dataset(
            dataset_path=self._dataset_path,
            task_ids=self._task_ids,
            excluded_task_ids=self._exclude_task_ids,
        )

    def _init_plugin_sets(self) -> None:
        # Default: no plugins, standard tool set
        self._plugin_sets = [
            PluginSet(
                name="no-plugins",
                allowed_tools=["Bash", "Edit", "Write", "Read", "Glob", "Grep"],
            )
        ]

    def _init_logger(self) -> None:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(self._log_level)
        logger.addHandler(console_handler)
        self._logger = logger.getChild(__name__)
        self._file_handler: logging.FileHandler | None = None

    def _init_file_logger(self) -> None:
        if self._file_handler is not None:
            logger.removeHandler(self._file_handler)
            self._file_handler.close()
        self._file_handler = logging.FileHandler(self._log_output_path)
        self._file_handler.setLevel(logging.DEBUG)
        logger.addHandler(self._file_handler)

    # --- Agent ---

    def _create_agent_for_task(self, task_id: str) -> BaseAgent:
        agent_kwargs = self._agent_kwargs.copy()
        if self._model_name:
            agent_kwargs["model_name"] = self._model_name
        if self._current_plugin_set and self._current_plugin_set.allowed_tools:
            agent_kwargs["allowed_tools"] = self._current_plugin_set.allowed_tools
        return self._agent_factory.get_agent(**agent_kwargs)

    # --- Resolution logic ---

    def _is_resolved(self, parser_result: ParserResult | None) -> bool:
        if parser_result is None:
            return False

        test_results = parser_result.test_results
        if not test_results:
            return False

        passing = sum(1 for r in test_results.values() if r == UnitTestStatus.PASSED)
        total = len(test_results)

        if parser_result.expected_test_count is not None:
            if total < parser_result.expected_test_count:
                return False

        return passing == total

    # --- Test execution ---

    def _setup_test_env(self, terminal: Terminal, trial_handler: TrialHandler) -> None:
        """Copy test files and scripts into the container."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_test_path = Path(temp_dir) / "tests"
            temp_test_path.mkdir()

            # Copy test files from the task
            if trial_handler.test_dir.exists():
                for test_file in trial_handler.test_dir.iterdir():
                    if test_file.is_file():
                        shutil.copy2(test_file, temp_test_path / test_file.name)

            # Copy test directory to container
            terminal.copy_to_container(
                paths=[temp_test_path],
                container_dir=str(DockerComposeManager.CONTAINER_TEST_DIR),
            )

            # Copy shared scripts
            terminal.copy_to_container(
                paths=[trial_handler.shared_scripts_path],
                container_dir="/scripts_src",
            )
            # Flatten scripts into /scripts/
            terminal.container.exec_run("mkdir -p /scripts")
            terminal.container.exec_run("bash -c 'cp /scripts_src/scripts/* /scripts/ 2>/dev/null; cp /scripts_src/* /scripts/ 2>/dev/null; true'")
            terminal.container.exec_run("chmod +x /scripts/*.sh")

            # Copy run-tests.sh
            terminal.copy_to_container(
                paths=[trial_handler.run_tests_path],
                container_dir=str(DockerComposeManager.CONTAINER_TEST_DIR),
                container_filename="run-tests.sh",
            )

            # Copy seeds if they exist
            if trial_handler.seeds_dir.exists():
                terminal.copy_to_container(
                    paths=[trial_handler.seeds_dir],
                    container_dir=str(DockerComposeManager.CONTAINER_SEEDS_DIR),
                )

            # Handle test_setup script
            if trial_handler.task.test_setup:
                test_setup_path = Path(temp_dir) / "test-setup.sh"
                with open(test_setup_path, "w") as f:
                    f.write("#!/bin/bash\n")
                    f.write(trial_handler.task.test_setup)
                    f.write("\n")

                terminal.copy_to_container(
                    paths=[test_setup_path],
                    container_dir="/scripts",
                    container_filename="test-setup.sh",
                )
                terminal.container.exec_run("chmod +x /scripts/test-setup.sh")

    def _run_tests(
        self,
        terminal: Terminal,
        session: TmuxSession,
        trial_handler: TrialHandler,
    ) -> FailureMode:
        self._setup_test_env(terminal, trial_handler)

        timeouts = TimeoutManager.get_timeouts_for_task(trial_handler.task)

        try:
            time.sleep(2)
            log_harness_info(self._logger, trial_handler.task_id, "eval", "Executing tests...")

            environment = trial_handler.variant_config.get("environment", "duckdb")
            command = f"bash {DockerComposeManager.CONTAINER_TEST_DIR}/run-tests.sh --environment={environment}"

            session.send_keys(
                [command, "Enter"],
                block=True,
                max_timeout_sec=timeouts.test_execution,
            )

        except TimeoutError:
            self._logger.warning(
                f"Test timed out after {timeouts.test_execution}s for {trial_handler.task_id}"
            )
            log_harness_info(
                self._logger, trial_handler.task_id, "done",
                f"TIMEOUT - test execution timed out after {timeouts.test_execution}s",
            )
            try:
                session.kill_session()
            except Exception:
                pass
            return FailureMode.TEST_TIMEOUT

        return FailureMode.NONE

    # --- Result parsing ---

    def _parse_results(
        self,
        trial_handler: TrialHandler,
        post_agent_pane: str,
    ) -> tuple[ParserResult | None, FailureMode]:
        try:
            parser_result = trial_handler.parser.parse(post_agent_pane)
            if parser_result.status_message:
                log_harness_info(
                    self._logger, trial_handler.task_id, "done", parser_result.status_message
                )
            return parser_result, FailureMode.NONE
        except Exception as e:
            self._logger.error(f"Parse error for {trial_handler.task_id}: {e}")
            return None, FailureMode.PARSE_ERROR

    # --- Agent execution ---

    async def _run_agent_with_timeout(
        self,
        trial_handler: TrialHandler,
        session: TmuxSession,
        logging_dir: Path,
        agent: BaseAgent,
        task_name: str | None = None,
        prompt_suffix: str = "",
    ) -> AgentResult | None:
        timeouts = TimeoutManager.get_timeouts_for_task(trial_handler.task)

        full_prompt = trial_handler.task_prompt
        if prompt_suffix:
            full_prompt = f"{full_prompt}\n\n{prompt_suffix}"

        loop = asyncio.get_event_loop()
        task = loop.run_in_executor(
            None,
            partial(
                agent.perform_task,
                task_prompt=full_prompt,
                session=session,
                logging_dir=logging_dir,
                task_name=task_name,
            ),
        )
        return await asyncio.wait_for(task, timeout=timeouts.total_agent_operation)

    def _run_agent(
        self,
        session: TmuxSession,
        trial_handler: TrialHandler,
        agent: BaseAgent,
        task_name: str | None = None,
    ) -> tuple[AgentResult | None, FailureMode]:
        try:
            prompt_suffix = ""
            if self._current_plugin_set and self._current_plugin_set.prompt_suffix:
                prompt_suffix = self._current_plugin_set.prompt_suffix

            result = asyncio.run(
                self._run_agent_with_timeout(
                    trial_handler=trial_handler,
                    session=session,
                    logging_dir=trial_handler.agent_logging_dir,
                    agent=agent,
                    task_name=task_name,
                    prompt_suffix=prompt_suffix,
                )
            )

            if result is None:
                return None, FailureMode.UNKNOWN_AGENT_ERROR
            return result, result.failure_mode

        except asyncio.TimeoutError:
            timeouts = TimeoutManager.get_timeouts_for_task(trial_handler.task)
            self._logger.warning(
                f"Agent timed out after {timeouts.total_agent_operation}s "
                f"for {trial_handler.task_id}"
            )
            log_harness_info(
                self._logger, trial_handler.task_id, "done",
                f"TIMEOUT - agent timed out after {timeouts.total_agent_operation}s",
            )
            try:
                session.kill_session()
            except Exception:
                pass
            return None, FailureMode.AGENT_TIMEOUT

        except Exception as e:
            self._logger.error(f"Agent error for {trial_handler.task_id}: {e}")
            return None, FailureMode.UNKNOWN_AGENT_ERROR

    # --- Setup ---

    def _run_setup(
        self,
        terminal: Terminal,
        session: TmuxSession,
        trial_handler: TrialHandler,
        config_variant: dict,
        file_diff_handler=None,
    ) -> FailureMode:
        timeouts = TimeoutManager.get_timeouts_for_task(trial_handler.task)

        try:
            setup_orchestrator = SetupOrchestrator(
                logger=self._logger,
                terminal=terminal,
                session=session,
                file_diff_handler=file_diff_handler,
                trial_handler=trial_handler,
                plugin_set=self._current_plugin_set,
            )

            async def run_setup():
                loop = asyncio.get_event_loop()
                task = loop.run_in_executor(
                    None, setup_orchestrator.setup_task, trial_handler.task_id, config_variant
                )
                return await asyncio.wait_for(task, timeout=timeouts.setup)

            setup_succeeded = asyncio.run(run_setup())
            if not setup_succeeded:
                return FailureMode.SETUP_FAILED
            return FailureMode.NONE

        except asyncio.TimeoutError:
            self._logger.warning(
                f"Setup timed out after {timeouts.setup}s for {trial_handler.task_id}"
            )
            return FailureMode.SETUP_TIMEOUT
        except Exception as e:
            self._logger.error(f"Setup failed for {trial_handler.task_id}: {e}")
            return FailureMode.SETUP_FAILED

    # --- Trial execution ---

    def _run_trial(
        self,
        trial_handler: TrialHandler,
        config_variant: dict,
    ) -> TrialResults:
        self._logger.debug(f"Running task: {trial_handler.task_id}")

        results = TrialResults(
            trial_name=trial_handler.trial_name,
            task_id=trial_handler.task_id,
            task_prompt=trial_handler.task_prompt,
            agent=str(self._agent_name),
            model_name=self._model_name,
            environment=config_variant.get("environment"),
            plugin_set_name=self._current_plugin_set.name if self._current_plugin_set else None,
        )

        with spin_up_terminal(
            client_container_name=trial_handler.client_container_name,
            client_image_name=trial_handler.client_image_name,
            docker_name_prefix=trial_handler.docker_image_prefix,
            docker_compose_path=trial_handler.docker_compose_path,
            sessions_path=trial_handler.sessions_path,
            commands_path=trial_handler.commands_path,
            no_rebuild=self._no_rebuild,
            cleanup=self._cleanup,
            build_context_dir=trial_handler.input_path,
            keep_alive=self._keep_alive,
        ) as terminal:

            session = terminal.create_session("agent")

            # --- Setup ---
            setup_failure = self._run_setup(
                terminal, session, trial_handler, config_variant
            )
            if setup_failure != FailureMode.NONE:
                results.failure_mode = setup_failure
                return results

            pre_agent_pane = session.capture_pane(capture_entire=True)
            trial_handler.pre_agent_pane_path.write_text(pre_agent_pane)

            session.send_keys(
                ["echo '=== DEA_BENCH_PHASE_DELIMITER_AGENT_START ==='", "Enter"]
            )

            # --- Agent ---
            task_agent = self._create_agent_for_task(trial_handler.task_id)
            log_harness_info(self._logger, trial_handler.task_id, "agent", "Starting agent...")

            agent_result, agent_failure = self._run_agent(
                session=session,
                agent=task_agent,
                trial_handler=trial_handler,
                task_name=trial_handler.task_id,
            )

            if agent_failure not in (FailureMode.NONE, FailureMode.UNSET):
                results.failure_mode = agent_failure
                try:
                    session.kill_session()
                except Exception:
                    pass
                return results

            if agent_result is not None:
                results.input_tokens = agent_result.input_tokens
                results.output_tokens = agent_result.output_tokens
                results.cache_tokens = agent_result.cache_tokens
                results.num_turns = agent_result.num_turns
                results.runtime_ms = agent_result.runtime_ms
                results.cost_usd = agent_result.cost_usd
                if not results.model_name and agent_result.model_name:
                    results.model_name = agent_result.model_name

            # Kill agent session before tests
            try:
                session.kill_session()
            except Exception:
                pass

            # --- Tests ---
            if not trial_handler.task.run_tests_in_same_shell:
                session = terminal.create_session("tests")

            test_failure = self._run_tests(
                terminal=terminal,
                session=session,
                trial_handler=trial_handler,
            )

            post_agent_pane = session.capture_pane(capture_entire=True)
            trial_handler.post_agent_pane_path.write_text(post_agent_pane)

            if test_failure != FailureMode.NONE and results.failure_mode == FailureMode.UNSET:
                results.failure_mode = test_failure
                return results

        # --- Parse ---
        parser_result, parse_failure = self._parse_results(trial_handler, post_agent_pane)

        if parse_failure != FailureMode.NONE:
            results.failure_mode = parse_failure
            return results

        results.parser_results = parser_result.test_results
        results.expected_test_count = parser_result.expected_test_count
        results.is_resolved = self._is_resolved(parser_result)

        return results

    # --- Task execution ---

    def _execute_single_trial(
        self,
        trial_name: str,
        task_path: Path,
        task_key: str,
        config_variant: dict,
    ) -> TrialResults:
        trial_handler = TrialHandler(
            trial_name=trial_name,
            input_path=task_path,
            output_path=self._run_path,
            task_key=task_key,
            variant_config=config_variant,
            agent_name=self._agent_name,
        )

        try:
            trial_results = self._run_trial(trial_handler, config_variant)
            trial_handler.results_path.write_text(trial_results.model_dump_json(indent=4))
            return trial_results

        except Exception as e:
            logger.error(f"Harness failed for {task_path}: {e}")
            log_harness_info(logger, trial_handler.task_id, "done", f"ERROR - {e}")

            return TrialResults(
                trial_name=trial_name,
                task_id=trial_handler.task_id,
                task_prompt=trial_handler.task_prompt,
                failure_mode=FailureMode.UNKNOWN_HARNESS_ERROR,
                agent=str(self._agent_name),
                model_name=self._model_name,
                environment=config_variant.get("environment"),
            )

    def _get_trial_name(self, task_path: Path, task_key: str | None, attempt: int) -> str:
        if task_key is None:
            return f"{task_path.name}.{attempt}-of-{self._n_attempts}"
        return f"{task_path.name}.{task_key}.{attempt}-of-{self._n_attempts}"

    def _execute_tasks(self) -> BenchmarkResults:
        results = BenchmarkResults()

        all_tasks = self._dataset
        matching_tasks = []
        task_ids = []

        for task_path, task_key in all_tasks:
            trial_handler = TrialHandler(trial_name="temp", input_path=task_path, task_key=task_key)
            variants = [cfg.model_dump() for cfg in trial_handler.task.variants]

            for variant in variants:
                if self._environment_filter and variant.get("environment") != self._environment_filter:
                    continue
                matching_tasks.append((task_path, task_key, variant))
                task_ids.append(trial_handler.task_id)
                break  # one variant per task for now

            # If no variants defined, use a default
            if not variants:
                default_variant = {"environment": "duckdb"}
                if not self._environment_filter or self._environment_filter == "duckdb":
                    matching_tasks.append((task_path, task_key, default_variant))
                    task_ids.append(trial_handler.task_id)

        log_harness_info(
            self._logger, "system", "start",
            f"Found {len(matching_tasks)} matching tasks of {len(self._dataset)} total.",
        )

        if not matching_tasks:
            return results

        if dea_bench_config.use_dynamic_logging:
            initialize_dynamic_logging(task_ids)

        total_trials = len(matching_tasks) * self._n_attempts
        max_workers = min(total_trials, self._n_concurrent_trials)

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_task = {}
            for task_path, task_key, variant in matching_tasks:
                for attempt in range(1, self._n_attempts + 1):
                    trial_name = self._get_trial_name(task_path, task_key, attempt)
                    future = executor.submit(
                        self._execute_single_trial,
                        trial_name=trial_name,
                        task_path=task_path,
                        task_key=task_key,
                        config_variant=variant,
                    )
                    future_to_task[future] = (trial_name, attempt, variant)

            completed = 0
            for future in as_completed(future_to_task):
                trial_results = future.result()
                results.results.append(trial_results)
                completed += 1
                self._write_results(results)

                successful = sum(1 for r in results.results if r.is_resolved)
                pct = (successful / completed * 100) if completed > 0 else 0
                log_harness_info(
                    self._logger, "SUMMARY", "",
                    f"Completed {completed}/{total_trials}, {successful} passed ({pct:.1f}%)",
                )

        return results

    # --- Results ---

    def _write_results(self, results: BenchmarkResults) -> None:
        self._results_output_path.write_text(results.model_dump_json(indent=4))
        tsv_path = self._run_path / "results.tsv"
        write_results_tsv(results, tsv_path, self._run_id)

    def _write_run_metadata(self) -> None:
        metadata = RunMetadata(
            run_id=self._run_id,
            dataset_path=str(self._dataset_path.absolute()),
            output_path=str(self._output_path.absolute()),
            agent_name=self._agent_name,
            no_rebuild=self._no_rebuild,
            cleanup=self._cleanup,
            log_level=self._log_level,
            task_ids=self._dataset.task_ids,
            exclude_task_ids=self._exclude_task_ids,
            n_concurrent_trials=self._n_concurrent_trials,
            n_attempts=self._n_attempts,
            max_episodes=self._max_episodes,
            dataset_size=len(self._dataset),
            model_name=self._model_name,
            start_time=self._start_time,
        )
        self._run_metadata_output_path.write_text(metadata.model_dump_json(indent=4))

    def _update_metadata_on_end(self, results: BenchmarkResults) -> None:
        metadata = RunMetadata.model_validate_json(self._run_metadata_output_path.read_text())
        metadata.end_time = datetime.now(timezone.utc).isoformat()
        metadata.accuracy = results.accuracy
        metadata.pass_at_k = results.pass_at_k
        self._run_metadata_output_path.write_text(metadata.model_dump_json(indent=4))

    # --- Main entry ---

    def run(self) -> BenchmarkResults:
        all_results = BenchmarkResults()
        original_run_id = self._run_id

        for plugin_set in self._plugin_sets:
            self._run_id = f"{original_run_id}__{plugin_set.name}"
            self._current_plugin_set = plugin_set

            self._run_path.mkdir(parents=True, exist_ok=True)
            self._init_file_logger()

            self._logger.info(f"Starting run for plugin set: {plugin_set.name}")

            self._write_run_metadata()
            results = self._execute_tasks()
            self._update_metadata_on_end(results)
            all_results.results.extend(results.results)

            successful = sum(1 for r in results.results if r.is_resolved)
            total = len(results.results)
            log_harness_info(
                self._logger, "system", "finish",
                f"Run complete: {successful}/{total} tasks passed",
            )

        self._run_id = original_run_id
        return all_results
