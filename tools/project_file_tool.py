
from pathlib import Path

from crewai.tools import BaseTool
from pydantic import BaseModel, Field


WORKSPACE = (Path(__file__).resolve().parent.parent / "generated_projects").resolve()


class ProjectFileInput(BaseModel):
    action: str = Field(
        description="Action: create_directory, write_file, or read_file"
    )
    path: str = Field(
        description="Relative path inside the generated project workspace"
    )
    content: str = Field(
        default="",
        description="File content for write_file; ignored for other actions"
    )


class ProjectFileTool(BaseTool):
    name: str = "Project File Tool"
    description: str = (
        "Create directories, write source code files, and read files "
        "inside the dedicated generated_projects workspace."
    )
    args_schema: type[BaseModel] = ProjectFileInput

    def _run(
        self,
        action: str,
        path: str,
        content: str = ""
    ) -> str:
        try:
            target = (WORKSPACE / path).resolve()

            if not target.is_relative_to(WORKSPACE):
                return "Error: Access outside the project workspace is blocked."

            if action == "create_directory":
                target.mkdir(parents=True, exist_ok=True)
                return f"Directory created: {target}"

            if action == "write_file":
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
                return f"File created successfully: {target}"

            if action == "read_file":
                if not target.is_file():
                    return "Error: File does not exist."
                return target.read_text(encoding="utf-8")

            return "Error: Unsupported action."

        except Exception as exc:
            return f"File operation failed: {exc}"
