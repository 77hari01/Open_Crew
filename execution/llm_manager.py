
import os
from pathlib import Path

from dotenv import load_dotenv
from crewai import LLM


GEMINI_MODEL = "gemini/gemini-3.8-flash"


def load_environment(project_root: Path | None = None) -> None:
    """Load the project's .env file."""
    root = project_root or Path(__file__).resolve().parent.parent
    env_file = root / ".env"

    if not env_file.exists():
        raise FileNotFoundError(f".env file was not found: {env_file}")

    load_dotenv(dotenv_path=env_file, override=True)

    if not os.getenv("GEMINI_API_KEY") and os.getenv("GOOGLE_API_KEY"):
        os.environ["GEMINI_API_KEY"] = os.environ["GOOGLE_API_KEY"]


def create_qwen_llm() -> LLM:
    """Create the primary local Qwen model."""
    return LLM(
        model="ollama/qwen2.5-coder:7b",
        base_url="http://localhost:11434",
        temperature=0.2,
    )


def create_gemini_llm() -> LLM:
    """Create Gemini 3.8 Flash fallback."""
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    return LLM(
        model=GEMINI_MODEL,
        api_key=api_key,
        temperature=0.2,
    )
