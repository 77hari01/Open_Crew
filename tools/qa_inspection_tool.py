
from pathlib import Path

from crewai.tools import BaseTool
from pydantic import BaseModel, Field


WORKSPACE = (
    Path(__file__).resolve().parent.parent / "generated_projects"
).resolve()


class QAInspectionInput(BaseModel):
    action: str = Field(
        description="Choose list_files or read_file"
    )
    path: str = Field(
        default="",
        description="Relative path inside generated_projects"
    )


class QAInspectionTool(BaseTool):
    name: str = "QA Project Inspection Tool"

    description: str = (
        "Inspect generated project files. List project files or "
        "read source code for quality analysis. Read-only access."
    )

    args_schema: type[BaseModel] = QAInspectionInput

    def _run(self, action: str, path: str = "") -> str:
        try:
            target = (WORKSPACE / path).resolve()

            if not target.is_relative_to(WORKSPACE):
                return "Error: Access outside workspace is blocked."

            if action == "list_files":
                if not target.exists():
                    return "Project directory does not exist yet."

                files = [
                    str(item.relative_to(WORKSPACE))
                    for item in target.rglob("*")
                    if item.is_file()
                ]

                return "\n".join(files[:200]) or "No files found."

            if action == "read_file":
                if not target.is_file():
                    return "Error: File does not exist."

                if target.stat().st_size > 100_000:
                    return "Error: File exceeds the 100 KB reading limit."

                return target.read_text(encoding="utf-8")

            return "Error: Unsupported action."

        except Exception as exc:
            return f"Inspection failed: {exc}"
