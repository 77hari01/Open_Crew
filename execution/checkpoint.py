import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class CheckpointManager:
    """Stores workflow progress in a local JSON file."""

    def __init__(self, checkpoint_dir: Path | None = None):
        project_root = Path(__file__).resolve().parent.parent
        self.directory = (checkpoint_dir or project_root / "checkpoints").resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "workflow_state.json"

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def exists(self) -> bool:
        return self.path.is_file()

    def load(self) -> dict[str, Any] | None:
        if not self.exists():
            return None
        with self.path.open("r", encoding="utf-8") as file:
            return json.load(file)

    def create(self, inputs: dict[str, Any]) -> dict[str, Any]:
        state = {
            "status": "not_started",
            "next_task_index": 0,
            "current_task": None,
            "inputs": inputs,
            "completed_tasks": [],
            "created_at": self._now(),
            "updated_at": self._now(),
            "last_error": None,
        }
        self.save(state)
        return state

    def save(self, state: dict[str, Any]) -> None:
        state["updated_at"] = self._now()
        temporary = self.path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(state, file, indent=2, ensure_ascii=False)
        temporary.replace(self.path)

    def mark_running(self, state: dict[str, Any], index: int, task_name: str) -> None:
        state["status"] = "running"
        state["next_task_index"] = index
        state["current_task"] = task_name
        state["last_error"] = None
        self.save(state)

    def mark_completed(
        self,
        state: dict[str, Any],
        index: int,
        task_name: str,
        output: str,
    ) -> None:
        # Replace an old record if this task is being retried.
        state["completed_tasks"] = [
            item for item in state["completed_tasks"] if item["index"] != index
        ]
        state["completed_tasks"].append({
            "index": index,
            "task_name": task_name,
            "output": output,
            "completed_at": self._now(),
        })
        state["completed_tasks"].sort(key=lambda item: item["index"])
        state["next_task_index"] = index + 1
        state["current_task"] = None
        state["status"] = "running"
        self.save(state)

    def mark_failed(self, state: dict[str, Any], index: int, task_name: str, error: str) -> None:
        state["status"] = "failed"
        state["next_task_index"] = index
        state["current_task"] = task_name
        state["last_error"] = error
        self.save(state)

    def mark_finished(self, state: dict[str, Any]) -> None:
        state["status"] = "completed"
        state["current_task"] = None
        state["last_error"] = None
        self.save(state)
