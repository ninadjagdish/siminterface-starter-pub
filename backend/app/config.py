"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
import json
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError

from .schemas import AIChatSettings


@dataclass(frozen=True)
class AppConfig:
    openai_api_key: str | None
    projects_dir: str
    assistant_model: str
    assistant_reasoning_effort: str
    assistant_max_tool_loops: int
    assistant_max_tool_calls_per_turn: int
    assistant_max_parallel_tool_calls_per_loop: int
    assistant_chain_responses: bool

    @property
    def has_openai_api_key(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key != "your-openai-api-key")


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def load_config() -> AppConfig:
    """Load local configuration without exposing secrets to API callers."""

    load_dotenv()
    projects_dir = os.getenv("SIM_INTERFACE_PROJECTS_DIR", "projects")
    return AppConfig(
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        projects_dir=str(Path(projects_dir)),
        assistant_model=os.getenv("OPENAI_ASSISTANT_MODEL", "gpt-5.5"),
        assistant_reasoning_effort=os.getenv("OPENAI_ASSISTANT_REASONING_EFFORT", "low"),
        assistant_max_tool_loops=_env_int("OPENAI_ASSISTANT_MAX_TOOL_LOOPS", 6, 1, 20),
        assistant_max_tool_calls_per_turn=_env_int("OPENAI_ASSISTANT_MAX_TOOL_CALLS_PER_TURN", 15, 1, 60),
        assistant_max_parallel_tool_calls_per_loop=_env_int(
            "OPENAI_ASSISTANT_MAX_PARALLEL_TOOL_CALLS_PER_LOOP", 4, 1, 10
        ),
        assistant_chain_responses=_env_bool("OPENAI_ASSISTANT_CHAIN_RESPONSES", False),
    )


def ai_settings_path() -> Path:
    return Path(os.getenv("SIM_INTERFACE_AI_SETTINGS_PATH", ".sim-interface-ai-settings.json"))


def _settings_from_env() -> AIChatSettings:
    return AIChatSettings(
        reasoning_effort=os.getenv("OPENAI_ASSISTANT_REASONING_EFFORT", "low"),
        max_agent_loops=_env_int("OPENAI_ASSISTANT_MAX_TOOL_LOOPS", 4, 1, 20),
        max_tool_calls_per_turn=_env_int("OPENAI_ASSISTANT_MAX_TOOL_CALLS_PER_TURN", 10, 1, 60),
        allow_cross_turn_response_chaining=_env_bool("OPENAI_ASSISTANT_CHAIN_RESPONSES", False),
    )


def load_ai_chat_settings() -> AIChatSettings:
    """Load local AI chat settings, falling back to cheap defaults."""

    path = ai_settings_path()
    if not path.exists():
        return _settings_from_env()
    try:
        return AIChatSettings.model_validate_json(path.read_text())
    except (OSError, ValidationError, ValueError):
        return _settings_from_env()


def save_ai_chat_settings(settings: AIChatSettings) -> AIChatSettings:
    path = ai_settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(settings.model_dump_json(indent=2) + "\n")
    return settings


def save_openai_api_key(api_key: str, env_path: Path | None = None) -> AppConfig:
    """Persist the API key in the local .env file used by python-dotenv."""

    key = api_key.strip()
    if not key:
        raise ValueError("OpenAI API key is required.")

    target = env_path or Path.cwd() / ".env"
    existing_lines = target.read_text().splitlines() if target.exists() else []
    next_lines: list[str] = []
    replaced = False

    for line in existing_lines:
        if line.startswith("OPENAI_API_KEY="):
            next_lines.append(f"OPENAI_API_KEY={key}")
            replaced = True
        else:
            next_lines.append(line)

    if not replaced:
        next_lines.append(f"OPENAI_API_KEY={key}")

    target.write_text("\n".join(next_lines).rstrip() + "\n")
    os.environ["OPENAI_API_KEY"] = key
    return load_config()
