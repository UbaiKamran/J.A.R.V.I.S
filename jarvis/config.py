"""Settings, read once from the .env file next to main.py."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
load_dotenv(ROOT / ".env")


def _get(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip().strip("\"'") or default


@dataclass(frozen=True)
class Provider:
    """An AI service that speaks the OpenAI chat-completions format."""
    name: str
    base_url: str
    key: str
    model: str
    reasoning_effort: str | None = None


ALL_PROVIDERS = [
    Provider("Gemini", "https://generativelanguage.googleapis.com/v1beta/openai",
             _get("GEMINI_API_KEY"), _get("GEMINI_MODEL", "gemini-helium"), "low"),
    Provider("Groq", "https://api.groq.com/openai/v1",
             _get("GROQ_API_KEY"), _get("GROQ_MODEL", "openai/gpt-oss-120b"), "low"),
    Provider("OpenRouter", "https://openrouter.ai/api/v1",
             _get("OPENROUTER_API_KEY"), _get("OPENROUTER_MODEL", "openrouter/free")),
]
PROVIDERS = [p for p in ALL_PROVIDERS if p.key]

GROQ_API_KEY = _get("GROQ_API_KEY")
USER_NAME = _get("USER_NAME", "Sir")
HOME_CITY = _get("HOME_CITY", "Lahore")
VOICE = _get("JARVIS_VOICE", "en-GB-RyanNeural")
SPEECH_LANGUAGE = _get("SPEECH_LANGUAGE", "en-US")
PORT = int(_get("PORT", "8765"))
CLOUD = _get("JARVIS_CLOUD") == "1"  # set by app.py when Jarvis is hosted online
