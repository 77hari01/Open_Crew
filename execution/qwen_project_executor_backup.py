
import json
import re
import urllib.request
import urllib.error
from pathlib import Path


OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5-coder:7b"
GENERATED_ROOT = (
    Path(__file__).resolve().parent.parent / "generated_projects"
)


def make_project_slug(name):
    """Convert a project name into a safe directory name."""

    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.lower())
    slug = slug.strip("-_")

    if not slug:
        raise ValueError("Qwen returned an invalid project name.")

    return slug[:60]


def extract_json(content):
    """Extract a JSON object from the model response."""

    content = content.strip()

    # Remove optional Markdown code fences.
    content = re.sub(r"^```(?:json)?\s*", "", content)
    content = re.sub(r"\s*```$", "", content)

    start = content.find("{")
    end = content.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("Qwen did not return a JSON object.")

    return json.loads(content[start:end + 1])


def generate_project(task_description, context_text, user_idea):
    """Ask the existing local Qwen model to generate project files."""

    GENERATED_ROOT.mkdir(parents=True, exist_ok=True)

    system_prompt = """
You are a senior software developer.

Generate a complete working software project based on the user's
requirements and the supplied technical architecture.

Return ONLY valid JSON. Do not use Markdown or code fences.

Required JSON structure:

{
  "project_name": "smart-task-manager",
  "files": [
    {
      "path": "index.html",
      "content": "complete file source code"
    },
    {
      "path": "src/app.js",
      "content": "complete file source code"
    }
  ]
}

Rules:
1. Every file must have a relative path and complete content.
2. Generate actual implementation code, not placeholders.
3. Include all files needed to run the application.
4. Include a README.md with setup instructions.
5. Do not include explanations outside the JSON.
6. Do not generate empty files.
7. Do not use absolute paths or parent-directory paths.
8. Follow the supplied architecture.
9. Do not introduce a backend or database unless required
   by the supplied architecture and requirements.
10. For a browser-only application, use browser localStorage
    when requested.
11. Keep the project organized and maintainable.
12. Prefer a manageable number of complete files over
    many incomplete files.
"""

    user_prompt = f"""
USER IDEA:
{user_idea}

DEVELOPER TASK:
{task_description}

PREVIOUS AGENT OUTPUTS:
{context_text}

Generate the complete project now.
Return the required JSON object only.
"""

    payload = {
        "model": MODEL_NAME,
        "stream": False,
        "format": "json",
        "messages": [
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],
        "options": {
            "temperature": 0.2,
            "num_ctx": 32768,
            "num_predict": 12000,
        },
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=900) as response:
            result = json.loads(response.read().decode("utf-8"))

    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Could not connect to Ollama at {OLLAMA_URL}: {exc}"
        ) from exc

    content = result.get("message", {}).get("content", "")

    if not content.strip():
        raise RuntimeError("Qwen returned an empty response.")

    if result.get("done_reason") == "length":
        raise RuntimeError(
            "Qwen reached its output limit. "
            "Reduce the project size or generate files in smaller batches."
        )

    project_data = extract_json(content)

    project_name = make_project_slug(
        project_data.get("project_name", user_idea)
    )

    files = project_data.get("files")

    if not isinstance(files, list) or not files:
        raise ValueError("Qwen did not return a valid files array.")

    # Create a dedicated project directory.
    project_dir = GENERATED_ROOT / project_name
    project_dir.mkdir(parents=True, exist_ok=True)

    written_files = []
    seen_paths = set()

    for item in files:
        if not isinstance(item, dict):
            raise ValueError("Invalid file entry in Qwen response.")

        relative_path = item.get("path")
        file_content = item.get("content")

        if not isinstance(relative_path, str):
            raise ValueError("A generated file has no valid path.")

        if not isinstance(file_content, str) or not file_content.strip():
            raise ValueError(
                f"Generated file is empty: {relative_path}"
            )

        relative = Path(relative_path)

        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(
                f"Unsafe file path rejected: {relative_path}"
            )

        if not relative.parts or any(
            part in ("", ".", "..") for part in relative.parts
        ):
            raise ValueError(
                f"Invalid file path: {relative_path}"
            )

        target = (project_dir / relative).resolve()

        if not target.is_relative_to(project_dir.resolve()):
            raise ValueError(
                f"File outside project directory rejected: {relative_path}"
            )

        normalized = relative.as_posix().lower()

        if normalized in seen_paths:
            raise ValueError(
                f"Duplicate generated file: {relative_path}"
            )

        seen_paths.add(normalized)

        if len(file_content.encode("utf-8")) > 1_000_000:
            raise ValueError(
                f"File is too large: {relative_path}"
            )

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(file_content, encoding="utf-8")

        written_files.append(
            str(target.relative_to(GENERATED_ROOT))
        )

    if not written_files:
        raise RuntimeError("No project files were written.")

    summary = [
        "PROJECT GENERATION SUCCESSFUL",
        f"Project: {project_name}",
        f"Location: {project_dir}",
        f"Files created: {len(written_files)}",
        "",
        "GENERATED FILES:",
    ]

    summary.extend(f"- {name}" for name in written_files)

    return "\n".join(summary), written_files
