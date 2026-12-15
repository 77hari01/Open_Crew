from typing import Any


def completed_output_map(state: dict[str, Any]) -> dict[int, str]:
    """Return completed task outputs indexed by their original task position."""
    return {
        int(item["index"]): str(item["output"])
        for item in state.get("completed_tasks", [])
    }


def build_context(state: dict[str, Any], before_index: int) -> str:
    """Rebuild the same sequential context from previously completed tasks."""
    outputs = completed_output_map(state)
    sections: list[str] = []

    for index in range(before_index):
        if index not in outputs:
            raise RuntimeError(
                f"Checkpoint is missing output for completed task index {index}. "
                "Start a new run with --new rather than skipping required context."
            )

        records = [
            item for item in state.get("completed_tasks", [])
            if int(item["index"]) == index
        ]
        task_name = records[0]["task_name"] if records else f"task_{index + 1}"
        sections.append(
            f"OUTPUT FROM PREVIOUS TASK: {task_name}\n{outputs[index]}"
        )

    return "\n\n---\n\n".join(sections)


def replace_input_placeholders(value: str, inputs: dict[str, Any]) -> str:
    """Replace only declared {input_name} placeholders, leaving other braces intact."""
    result = value
    for key, replacement in inputs.items():
        result = result.replace("{" + str(key) + "}", str(replacement))
    return result
