
import json
import re
import urllib.request
import urllib.error
from pathlib import Path, PurePosixPath


# ============================================================
# CONFIGURATION
# ============================================================

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5-coder:7b"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GENERATED_ROOT = PROJECT_ROOT / "generated_projects"

REQUIRED_FILES = {
    "index.html",
    "styles.css",
    "src/app.js",
    "readme.md",
}

MAX_FILE_SIZE = 1_000_000
MAX_REPAIR_ATTEMPTS = 2


# ============================================================
# SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = """
You are a senior full-stack software developer.

Build a complete and functional Smart Task Manager using:

- HTML5
- CSS3
- Vanilla JavaScript
- Browser localStorage

MANDATORY FEATURES:

1. Add new tasks.
2. Edit existing tasks.
3. Delete tasks.
4. Mark tasks as completed or pending.
5. Select Low, Medium and High priority.
6. All, Pending and Completed filters.
7. Dashboard statistics:
   - Total Tasks
   - Completed Tasks
   - Pending Tasks
8. Save tasks using localStorage.
9. Restore tasks after refreshing the browser.
10. Responsive modern dashboard design.
11. Correctly restore completed task styling.
12. Safely render user-provided task text.
13. Update statistics after every operation.

MANDATORY HTML IDS:

- taskInput
- prioritySelect
- taskList
- totalTasks
- completedTasks
- pendingTasks
- filterAll
- filterPending
- filterCompleted

MANDATORY JAVASCRIPT FUNCTIONS OR EQUIVALENT LOGIC:

- addTask
- editTask
- deleteTask
- renderTasks
- filterTasks
- updateStats
- saveTasks

IMPLEMENTATION RULES:

1. Generate complete working source code.
2. Do not use placeholders.
3. Do not use a backend or database.
4. Do not use frameworks.
5. Do not use unsafe innerHTML for user-provided task text.
6. Filters must never delete or modify the original tasks array.
7. Use a separate currentFilter variable.
8. Editing must actually update the selected task.
9. Priority changes must be saved.
10. Completed state must survive browser refresh.
11. Use accessible buttons and labels.
12. Include responsive CSS media queries.
13. Include a useful README.md.
14. Do not generate empty files.
15. Use relative paths only.

RETURN ONLY VALID JSON.

Required structure:

{
  "project_name": "smart-task-manager",
  "files": [
    {
      "path": "index.html",
      "content": "complete HTML"
    },
    {
      "path": "styles.css",
      "content": "complete CSS"
    },
    {
      "path": "src/app.js",
      "content": "complete JavaScript"
    },
    {
      "path": "README.md",
      "content": "complete documentation"
    }
  ]
}
"""


# ============================================================
# OLLAMA API
# ============================================================

def call_qwen(messages):

    payload = {
        "model": MODEL_NAME,
        "stream": False,
        "format": "json",
        "messages": messages,
        "options": {
            "temperature": 0.2,
            "num_ctx": 32768,
            "num_predict": 12000,
        },
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
        method="POST",
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=900
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

    except urllib.error.URLError as exc:

        raise RuntimeError(
            f"Could not connect to Ollama: {exc}"
        ) from exc

    content = result.get(
        "message", {}
    ).get("content", "")

    if not content.strip():

        raise RuntimeError(
            "Qwen returned an empty response."
        )

    if result.get("done_reason") == "length":

        raise RuntimeError(
            "Qwen reached its output token limit. "
            "Reduce project complexity and retry."
        )

    return extract_json(content)


# ============================================================
# JSON EXTRACTION
# ============================================================

def extract_json(content):

    content = content.strip()

    content = re.sub(
        r"^```(?:json)?\s*",
        "",
        content,
    )

    content = re.sub(
        r"\s*```$",
        "",
        content,
    )

    start = content.find("{")
    end = content.rfind("}")

    if start == -1 or end == -1:

        raise ValueError(
            "Qwen did not return a JSON object."
        )

    return json.loads(
        content[start:end + 1]
    )


# ============================================================
# PROJECT NAME
# ============================================================

def make_project_slug(name):

    slug = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "-",
        str(name).lower(),
    )

    slug = slug.strip("-_")

    if not slug:

        raise ValueError(
            "Invalid project name."
        )

    return slug[:60]


# ============================================================
# NORMALIZE GENERATED FILES
# ============================================================

def normalize_files(project_data):

    if not isinstance(project_data, dict):

        raise ValueError(
            "Qwen response must be a JSON object."
        )

    files = project_data.get("files")

    if not isinstance(files, list):

        raise ValueError(
            "Qwen response must contain a files array."
        )

    file_map = {}

    for item in files:

        if not isinstance(item, dict):

            raise ValueError(
                "Invalid file entry."
            )

        path = item.get("path")
        content = item.get("content")

        if not isinstance(path, str):

            raise ValueError(
                "Generated file has an invalid path."
            )

        if not isinstance(content, str):

            raise ValueError(
                f"Generated file has invalid content: {path}"
            )

        normalized = path.replace("\\", "/").lower()

        if normalized in file_map:

            raise ValueError(
                f"Duplicate generated file: {path}"
            )

        file_map[normalized] = {
            "path": path,
            "content": content,
        }

    return file_map


# ============================================================
# PROJECT VALIDATION
# ============================================================

def validate_project(project_data):

    errors = []

    try:

        file_map = normalize_files(project_data)

    except ValueError as exc:

        return [str(exc)]

    # Check required files.

    for required in REQUIRED_FILES:

        if required not in file_map:

            errors.append(
                f"Missing required file: {required}"
            )

    html = file_map.get(
        "index.html", {}
    ).get("content", "")

    js = file_map.get(
        "src/app.js", {}
    ).get("content", "")

    css = file_map.get(
        "styles.css", {}
    ).get("content", "")

    readme = file_map.get(
        "readme.md", {}
    ).get("content", "")

    # HTML validation.

    html_checks = {
        "Task input": 'id="taskInput"',
        "Priority selector": 'id="prioritySelect"',
        "Task list": 'id="taskList"',
        "Total statistics": 'id="totalTasks"',
        "Completed statistics": 'id="completedTasks"',
        "Pending statistics": 'id="pendingTasks"',
        "All filter": 'id="filterAll"',
        "Pending filter": 'id="filterPending"',
        "Completed filter": 'id="filterCompleted"',
    }

    for label, token in html_checks.items():

        if token not in html:

            errors.append(
                f"HTML missing: {label}"
            )

    # JavaScript structural checks.

    js_checks = {
        "Add task": r"\baddTask\b",
        "Edit task": r"\beditTask\b",
        "Delete task": r"\bdeleteTask\b",
        "Render tasks": r"\brenderTasks\b",
        "Filter tasks": r"\bfilterTasks\b",
        "Update statistics": r"\bupdateStats\b",
        "Save tasks": r"\bsaveTasks\b",
        "LocalStorage": r"localStorage",
        "Completed state": r"completed",
        "Priority": r"priority",
    }

    for label, pattern in js_checks.items():

        if not re.search(
            pattern,
            js,
            re.IGNORECASE,
        ):

            errors.append(
                f"JavaScript may be missing: {label}"
            )

    # CSS validation.

    if not re.search(
        r"@media\s*\(",
        css,
        re.IGNORECASE,
    ):

        errors.append(
            "Responsive CSS media query missing."
        )

    # README validation.

    if len(readme.strip()) < 50:

        errors.append(
            "README is missing or too short."
        )

    # Check for obvious unsafe task rendering.

    if re.search(
        r"innerHTML\s*=\s*.*task\.text",
        js,
        re.IGNORECASE,
    ):

        errors.append(
            "Unsafe task rendering detected. "
            "Use textContent and DOM elements."
        )

    return errors


# ============================================================
# DEBUG RESPONSE
# ============================================================

def save_debug_response(project_data, attempt):

    GENERATED_ROOT.mkdir(
        parents=True,
        exist_ok=True,
    )

    debug_file = (
        GENERATED_ROOT /
        f"qwen_debug_response_attempt_{attempt}.json"
    )

    debug_file.write_text(
        json.dumps(
            project_data,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(
        f"\nDebug response saved: {debug_file}"
    )

    print("\nQWEN GENERATED FILES:")

    for item in project_data.get("files", []):

        if isinstance(item, dict):

            print(
                f"- {item.get('path', 'Unknown')}"
            )


# ============================================================
# REPAIR PROMPT
# ============================================================

def create_repair_prompt(project_data, errors):

    return f"""
The generated Smart Task Manager failed validation.

VALIDATION ERRORS:

{chr(10).join(errors)}

EXISTING GENERATED PROJECT:

{json.dumps(project_data, ensure_ascii=False)}

FIX ALL VALIDATION ERRORS.

IMPORTANT FUNCTIONAL REQUIREMENTS:

1. Implement actual edit functionality.
2. Implement actual delete functionality.
3. Filters must not modify the original tasks array.
4. Use currentFilter to control displayed tasks.
5. Use textContent for user-provided task text.
6. Completed state must persist after refresh.
7. Priority changes must persist.
8. Statistics must update after every operation.
9. Include all mandatory HTML IDs.
10. Include all mandatory JavaScript functions.
11. Include responsive CSS.
12. Include README.md.

RETURN ALL FOUR COMPLETE FILES:

- index.html
- styles.css
- src/app.js
- README.md

Do not return only changed files.

Return valid JSON only.
"""


# ============================================================
# SAFE PROJECT WRITING
# ============================================================

def write_project(project_data, project_dir):

    file_map = normalize_files(project_data)

    project_root = project_dir.resolve()

    prepared_files = []
    seen_paths = set()

    # Validate all paths before writing anything.

    for normalized, item in file_map.items():

        relative_path = item["path"].replace("\\", "/")
        content = item["content"]

        relative = PurePosixPath(relative_path)

        if relative.is_absolute():

            raise ValueError(
                f"Absolute path rejected: {relative_path}"
            )

        if any(
            part in ("", ".", "..")
            for part in relative.parts
        ):

            raise ValueError(
                f"Unsafe relative path: {relative_path}"
            )

        if ":" in relative.parts[0]:

            raise ValueError(
                f"Invalid drive path: {relative_path}"
            )

        if normalized in seen_paths:

            raise ValueError(
                f"Duplicate path: {relative_path}"
            )

        seen_paths.add(normalized)

        if not content.strip():

            raise ValueError(
                f"Empty file rejected: {relative_path}"
            )

        if len(content.encode("utf-8")) > MAX_FILE_SIZE:

            raise ValueError(
                f"File exceeds size limit: {relative_path}"
            )

        target = (
            project_dir /
            Path(*relative.parts)
        ).resolve()

        if not target.is_relative_to(project_root):

            raise ValueError(
                f"File outside project directory: {relative_path}"
            )

        prepared_files.append(
            (target, content)
        )

    # Write only after all paths have passed validation.

    written_files = []

    for target, content in prepared_files:

        target.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        target.write_text(
            content,
            encoding="utf-8",
        )

        written_files.append(
            str(
                target.relative_to(GENERATED_ROOT)
            )
        )

    return written_files


# ============================================================
# MAIN PROJECT GENERATOR
# ============================================================

def generate_project(
    task_description,
    context_text,
    user_idea,
):

    GENERATED_ROOT.mkdir(
        parents=True,
        exist_ok=True,
    )

    user_prompt = f"""
USER IDEA:

{user_idea}

DEVELOPER TASK:

{task_description}

PREVIOUS AGENT OUTPUTS AND ARCHITECTURE:

{context_text}

Generate the complete Smart Task Manager.

Follow every requirement in the system prompt.

Return the complete JSON project.
"""

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT,
        },
        {
            "role": "user",
            "content": user_prompt,
        },
    ]

    project_data = None
    errors = []

    # Initial generation + repair attempts.

    for attempt in range(
        1,
        MAX_REPAIR_ATTEMPTS + 2,
    ):

        print(
            f"\nQWEN GENERATION ATTEMPT {attempt}"
        )

        if attempt == 1:

            project_data = call_qwen(messages)

        else:

            repair_prompt = create_repair_prompt(
                project_data,
                errors,
            )

            repair_messages = [
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": repair_prompt,
                },
            ]

            project_data = call_qwen(
                repair_messages
            )

        save_debug_response(
            project_data,
            attempt,
        )

        errors = validate_project(
            project_data
        )

        if not errors:

            print(
                "\nSTRUCTURAL VALIDATION PASSED."
            )

            break

        print(
            "\nVALIDATION ERRORS:"
        )

        for error in errors:

            print(
                f"- {error}"
            )

    else:

        raise RuntimeError(
            "Project validation failed after all repair attempts:\n- "
            + "\n- ".join(errors)
        )

    # Create project directory.

    project_name = make_project_slug(
        project_data.get(
            "project_name",
            user_idea,
        )
    )

    project_dir = (
        GENERATED_ROOT /
        project_name
    )

    project_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Write validated files.

    written_files = write_project(
        project_data,
        project_dir,
    )

    # Generation summary.

    summary = [
        "PROJECT GENERATION SUCCESSFUL",
        "STRUCTURAL VALIDATION PASSED",
        "",
        f"Project: {project_name}",
        f"Location: {project_dir}",
        f"Files created: {len(written_files)}",
        "",
        "GENERATED FILES:",
    ]

    summary.extend(
        f"- {filename}"
        for filename in written_files
    )

    summary.extend([
        "",
        "NOTE:",
        "Structural validation passed. "
        "Browser functionality still needs testing.",
    ])

    return (
        "\n".join(summary),
        written_files,
    )
