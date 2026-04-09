from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ENV_PATH = PROJECT_ROOT / ".env"


@dataclass(slots=True, frozen=True)
class OpenRouterSettings:
    api_key: str | None
    model: str
    base_url: str
    app_name: str
    site_url: str | None
    timeout_seconds: float


def parse_env_file(env_path: Path) -> dict[str, str]:
    if not env_path.exists():
        return {}

    values: dict[str, str] = {}
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        cleaned_value = value.strip()
        if len(cleaned_value) >= 2 and cleaned_value[0] == cleaned_value[-1] and cleaned_value[0] in {'"', "'"}:
            cleaned_value = cleaned_value[1:-1]
        values[key.strip()] = cleaned_value

    return values


def load_openrouter_settings(env_path: Path = PROJECT_ENV_PATH) -> OpenRouterSettings:
    file_values = parse_env_file(env_path)

    def resolve(name: str, default: str | None = None) -> str | None:
        return os.environ.get(name) or file_values.get(name) or default

    timeout_raw = resolve("OPENROUTER_TIMEOUT_SECONDS", "30")
    try:
        timeout_seconds = float(timeout_raw) if timeout_raw is not None else 30.0
    except ValueError:
        timeout_seconds = 30.0

    return OpenRouterSettings(
        api_key=resolve("OPENROUTER_API_KEY"),
        model=resolve("OPENROUTER_MODEL", "openai/gpt-4o-mini") or "openai/gpt-4o-mini",
        base_url=resolve("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
        or "https://openrouter.ai/api/v1",
        app_name=resolve("OPENROUTER_APP_NAME", "Kanban Studio") or "Kanban Studio",
        site_url=resolve("OPENROUTER_SITE_URL"),
        timeout_seconds=timeout_seconds,
    )
