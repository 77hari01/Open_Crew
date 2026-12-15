
import argparse
import sys
from pathlib import Path

from crewai.project import load_crew
from execution.qwen_project_executor import generate_project

from execution.checkpoint import CheckpointManager
from execution.llm_manager import (
    load_environment,
    create_qwen_llm,
    create_gemini_llm,
)

from execution.resume import (
    build_context,
    replace_input_placeholders,
)

#from tools.project_file_tool import ProjectFileTool


PROJECT_ROOT = Path(__file__).resolve().parent
CREW_CONFIG = PROJECT_ROOT / "crew.jsonc"
GENERATED_ROOT = PROJECT_ROOT / "generated_projects"


# --------------------------------------------------
# ARGUMENTS
# --------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Run or resume the four-agent CrewAI workflow."
    )

    parser.add_argument(
        "--new",
        action="store_true",
        help="Start a fresh workflow.",
    )

    parser.add_argument(
        "--idea",
        type=str,
        help="Override user_idea when starting a new workflow.",
    )

    return parser.parse_args()


# --------------------------------------------------
# FILE TRACKING
# --------------------------------------------------

def get_generated_files():
    """Return files and their metadata inside generated_projects."""

    if not GENERATED_ROOT.exists():
        return {}

    return {
        str(path.relative_to(GENERATED_ROOT)): (
            path.stat().st_size,
            path.stat().st_mtime_ns,
        )
        for path in GENERATED_ROOT.rglob("*")
        if path.is_file()
    }


def get_changed_files(before):
    """Return files created or modified after a snapshot."""

    after = get_generated_files()

    return {
        name: details
        for name, details in after.items()
        if name not in before or before[name] != details
    }


def result_to_text(result):
    """Convert CrewAI result to text."""

    raw = getattr(result, "raw", None)

    return str(raw if raw is not None else result)


def validate_development_files(changed_files):
    """
    Verify that actual source files were generated.

    Directory creation alone is not enough.
    """

    if not changed_files:
        return False, []

    valid_files = []

    for filename in changed_files:
        path = GENERATED_ROOT / filename

        if path.is_file() and path.stat().st_size > 0:
            valid_files.append(filename)

    return bool(valid_files), valid_files


# --------------------------------------------------
# MODEL MANAGEMENT
# --------------------------------------------------

def set_agent_models(agent, llm):
    """
    Set the same model for normal responses and tool calling.

    This prevents Gemini from remaining configured as the
    developer's function-calling model when Qwen is selected.
    """

    agent.llm = llm
    agent.function_calling_llm = llm


# --------------------------------------------------
# TOOL REGISTRATION
# --------------------------------------------------

def register_developer_tool(crew):
    """
    Explicitly register the actual ProjectFileTool instance
    with the software developer agent.
    """

    developer_agent = None

    for agent in crew.agents:
        role = str(getattr(agent, "role", "")).lower()

        if "software developer" in role:
            developer_agent = agent
            break

    if developer_agent is None:
        raise RuntimeError(
            "Could not find the Software Developer agent."
        )

    project_tool = ProjectFileTool()

    # Explicitly attach the real tool object.
    developer_agent.tools = [project_tool]

    print("\nCUSTOM TOOL REGISTRATION")
    print(f"Agent: {developer_agent.role}")
    print(f"Tool: {project_tool.name}")
    print("Status: Registered")

    return developer_agent


# --------------------------------------------------
# TASK EXECUTION
# --------------------------------------------------

def execute_task(task, agent, context_text):
    """Execute a task with its registered tools."""

    return task.execute_sync(
        agent=agent,
        context=context_text or None,
        tools=agent.tools,
    )


def execute_with_fallback(
    task,
    agent,
    context_text,
    qwen_llm,
    gemini_llm,
):
    """
    General task execution.

    Attempt 1: Qwen
    Attempt 2: Gemini
    Attempt 3: Qwen retry
    """

    attempts = [
        ("Qwen 2.5 Coder 7B (Local)", qwen_llm),
    ]

    if gemini_llm is not None:
        attempts.append(
            ("Gemini 3.8 Flash (Cloud Fallback)", gemini_llm)
        )

    attempts.append(
        ("Qwen 2.5 Coder 7B (Local Retry)", qwen_llm)
    )

    errors = []

    for number, (model_name, llm) in enumerate(
        attempts,
        start=1,
    ):

        print("\n" + "=" * 65)
        print(f"MODEL ATTEMPT {number}/{len(attempts)}")
        print(f"MODEL: {model_name}")
        print("=" * 65)

        set_agent_models(agent, llm)

        try:
            result = execute_task(
                task,
                agent,
                context_text,
            )

            print(f"\nSUCCESS: {model_name}")

            return result, model_name

        except Exception as exc:

            message = f"{model_name}: {exc}"

            errors.append(message)

            print(f"\nATTEMPT FAILED: {message}")

    set_agent_models(agent, qwen_llm)

    raise RuntimeError(
        "All model attempts failed:\n\n"
        + "\n".join(errors)
    )


# --------------------------------------------------
# DEVELOPMENT WITH FILE VALIDATION
# --------------------------------------------------

def execute_development_with_validation(
    task,
    agent,
    context_text,
    qwen_llm,
    gemini_llm,
):
    """
    Development task with actual file validation.

    A response is not considered successful unless the
    Project File Tool generates non-empty project files.
    """

    attempts = [
        ("Qwen 2.5 Coder 7B (Local)", qwen_llm),
    ]

    if gemini_llm is not None:
        attempts.append(
            ("Gemini 3.8 Flash (Cloud Fallback)", gemini_llm)
        )

    attempts.append(
        ("Qwen 2.5 Coder 7B (Local Retry)", qwen_llm)
    )

    errors = []

    for number, (model_name, llm) in enumerate(
        attempts,
        start=1,
    ):

        print("\n" + "=" * 70)
        print(f"DEVELOPMENT ATTEMPT {number}/{len(attempts)}")
        print(f"MODEL: {model_name}")
        print("=" * 70)

        # Switch response and function-calling models together.
        set_agent_models(agent, llm)

        # Snapshot immediately before this attempt.
        files_before = get_generated_files()

        try:
            result = execute_task(
                task,
                agent,
                context_text,
            )

            # Check files created or modified by this attempt.
            changed_files = get_changed_files(files_before)

            success, valid_files = validate_development_files(
                changed_files
            )

            if not success:

                message = (
                    f"{model_name} returned a response but did not "
                    "create any non-empty project source files."
                )

                print(f"\nVALIDATION FAILED: {message}")

                errors.append(message)

                continue

            print("\nVALIDATION SUCCESS")
            print(f"Generated files: {len(valid_files)}")

            for filename in sorted(valid_files):
                print(f"  - {filename}")

            return result, model_name, valid_files

        except Exception as exc:

            message = f"{model_name} failed: {exc}"

            errors.append(message)

            print(f"\nDEVELOPMENT FAILED: {message}")

    set_agent_models(agent, qwen_llm)

    raise RuntimeError(
        "Development failed. No attempt successfully generated "
        "and validated project files.\n\n"
        + "\n".join(errors)
    )


# --------------------------------------------------
# MAIN WORKFLOW
# --------------------------------------------------

def main():

    args = parse_args()

    if not CREW_CONFIG.is_file():
        raise FileNotFoundError(
            f"Crew configuration not found: {CREW_CONFIG}"
        )

    # Load environment variables.
    load_environment(PROJECT_ROOT)

    # Initialize local Qwen.
    qwen_llm = create_qwen_llm()

    # Initialize Gemini safely.
    try:
        gemini_llm = create_gemini_llm()

    except Exception as exc:
        gemini_llm = None

        print("\nWARNING: Gemini fallback unavailable.")
        print(exc)

    print("\n" + "=" * 65)
    print("MODEL CONFIGURATION")
    print("=" * 65)

    print("Primary model: Qwen 2.5 Coder 7B")
    print("Provider: Ollama (Local)")

    if gemini_llm is not None:
        print("Fallback model: Gemini 3.8 Flash")
    else:
        print("Fallback model: Unavailable")

    # Load CrewAI configuration.
    crew, default_inputs = load_crew(CREW_CONFIG)

    # Explicitly register the developer's custom tool.
    #developer_agent = register_developer_tool(crew)

    inputs = dict(default_inputs or {})

    # Load checkpoint.
    manager = CheckpointManager()

    state = None if args.new else manager.load()

    if state is None:

        if args.idea:
            inputs["user_idea"] = args.idea

        state = manager.create(inputs)

        print("\nStarting a new workflow.")

    else:

        if args.idea:
            print(
                "WARNING: --idea is ignored when resuming."
            )

        inputs = dict(state.get("inputs", {}))

        print("\nResuming saved workflow.")

        print(
            f"Previous status: {state.get('status')}"
        )

        print(
            f"Next task index: {state.get('next_task_index')}"
        )

    tasks = list(crew.tasks)

    start_index = int(
        state.get("next_task_index", 0)
    )

    if start_index < 0 or start_index > len(tasks):
        raise RuntimeError(
            "Checkpoint task index does not match crew.jsonc."
        )

    if start_index == len(tasks):

        manager.mark_finished(state)

        print(
            "Workflow already completed. "
            "Use --new to start another workflow."
        )

        return

    # --------------------------------------------------
    # SEQUENTIAL EXECUTION
    # --------------------------------------------------

    try:

        for index in range(start_index, len(tasks)):

            task = tasks[index]

            task_name = (
                getattr(task, "name", None)
                or f"task_{index + 1}"
            )

            agent = getattr(task, "agent", None)

            if agent is None:
                raise RuntimeError(
                    f"Task '{task_name}' has no assigned agent."
                )

            # Replace input placeholders.
            task.description = replace_input_placeholders(
                task.description,
                inputs,
            )

            if isinstance(
                getattr(task, "expected_output", None),
                str,
            ):

                task.expected_output = replace_input_placeholders(
                    task.expected_output,
                    inputs,
                )

            # Build previous-agent context.
            context_text = build_context(
                state,
                index,
            )

            print("\n" + "=" * 72)

            print(
                f"RUNNING TASK {index + 1}/{len(tasks)}: "
                f"{task_name}"
            )

            print(
                f"AGENT: {getattr(agent, 'role', 'Unknown')}"
            )

            print("=" * 72)

            # QA cannot start without actual project files.
            if task_name == "test_generated_application":

                existing_files = get_generated_files()

                if not existing_files:
                    raise RuntimeError(
                        "QA blocked: no generated project files exist."
                    )

            manager.mark_running(
                state,
                index,
                task_name,
            )

            # ------------------------------------------
            # DEVELOPER TASK
            # ------------------------------------------

            if task_name == "develop_software_application":

                print("\nStarting custom Qwen project generation...")

                result, generated_files = generate_project(
                    task_description=task.description,
                    context_text=context_text,
                    user_idea=inputs.get("user_idea", ""),
                )

                model_used = "Qwen 2.5 Coder 7B (Local JSON Executor)"

                print("\nDEVELOPMENT FILE GENERATION COMPLETE.")
                print(f"Generated files: {len(generated_files)}")

                for filename in generated_files:
                    print(f"  - {filename}")

            # ------------------------------------------
            # OTHER TASKS
            # ------------------------------------------

            else:

                result, model_used = execute_with_fallback(
                    task,
                    agent,
                    context_text,
                    qwen_llm,
                    gemini_llm,
                )

            # Save completed task output.
            output_text = result_to_text(result)

            manager.mark_completed(
                state,
                index,
                task_name,
                output_text,
            )

            print(
                f"\nTask saved successfully: {task_name}"
            )

            print(
                f"Model used: {model_used}"
            )

        # All tasks completed.
        manager.mark_finished(state)

        print("\n" + "=" * 65)
        print("ALL WORKFLOW TASKS COMPLETED.")
        print("=" * 65)

        print(f"Generated project: {GENERATED_ROOT}")
        print(f"Checkpoint: {manager.path}")

    # --------------------------------------------------
    # INTERRUPT HANDLING
    # --------------------------------------------------

    except KeyboardInterrupt:

        state["status"] = "interrupted"

        manager.save(state)

        print("\nWorkflow interrupted.")

        print(
            "Resume using: uv run python main.py"
        )

        sys.exit(130)

    # --------------------------------------------------
    # ERROR HANDLING
    # --------------------------------------------------

    except Exception as exc:

        failed_index = int(
            state.get("next_task_index", start_index)
        )

        failed_task = (
            getattr(tasks[failed_index], "name", None)
            if failed_index < len(tasks)
            else "unknown_task"
        ) or f"task_{failed_index + 1}"

        manager.mark_failed(
            state,
            failed_index,
            failed_task,
            repr(exc),
        )

        print("\nWORKFLOW PAUSED.")
        print(f"Failed task: {failed_task}")
        print(f"Reason: {exc}")

        print("\nAfter fixing the issue, resume with:")
        print("    uv run python main.py")

        raise


if __name__ == "__main__":
    main()
