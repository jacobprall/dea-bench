"""Dataset loader — discovers tasks from the tasks directory."""

from pathlib import Path


class Dataset:
    def __init__(
        self,
        dataset_path: Path,
        task_ids: list[str] | None = None,
        excluded_task_ids: set[str] | None = None,
    ):
        self._dataset_path = dataset_path
        self._task_ids = task_ids
        self._excluded_task_ids = excluded_task_ids or set()
        self._tasks = self._discover_tasks()

    def _discover_tasks(self) -> list[tuple[Path, str]]:
        tasks = []
        if not self._dataset_path.exists():
            return tasks

        for task_dir in sorted(self._dataset_path.iterdir()):
            if not task_dir.is_dir():
                continue
            task_yaml = task_dir / "task.yaml"
            if not task_yaml.exists():
                continue

            task_id = task_dir.name
            if self._task_ids is not None and task_id not in self._task_ids:
                continue
            if task_id in self._excluded_task_ids:
                continue

            tasks.append((task_dir, "base"))

        return tasks

    @property
    def task_ids(self) -> list[str]:
        return [path.name for path, _ in self._tasks]

    def __len__(self) -> int:
        return len(self._tasks)

    def __iter__(self):
        return iter(self._tasks)
