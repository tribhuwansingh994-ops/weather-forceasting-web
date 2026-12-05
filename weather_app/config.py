"""Configuration and persistence helpers for API key, units, and city history."""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

DEFAULT_POPULAR_CITIES: List[str] = [
    "New Delhi, IN",
    "Mumbai, IN",
    "Bengaluru, IN",
    "London, GB",
    "New York, US",
    "Tokyo, JP",
    "Paris, FR",
    "Sydney, AU",
    "Singapore, SG",
    "Dubai, AE",
    "Toronto, CA",
    "Berlin, DE",
]

MAX_RECENT_CITIES = 10


@dataclass
class AppConfig:
    """Persistent application configuration."""

    api_key: str = ""
    units: str = "metric"
    recent_cities: List[str] = field(default_factory=list)


def get_project_root() -> Path:
    """Return the root directory of the project."""
    return Path(__file__).resolve().parent.parent


def parse_env_file(env_path: Path) -> Dict[str, str]:
    """Parse key=value pairs from a .env file without external dependencies."""
    values: Dict[str, str] = {}
    if not env_path.is_file():
        return values
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key:
                values[key] = val
    except OSError:
        pass
    return values


def load_config(config_path: Path | None = None, env_path: Path | None = None) -> AppConfig:
    """Load configuration from config.json, .env, and environment variables.

    Priority for API key:
      1. OPENWEATHER_API_KEY environment variable
      2. .env file in project root
      3. config.json
    """
    root = get_project_root()
    cfg_file = config_path or (root / "config.json")
    dot_env = env_path or (root / ".env")

    data: Dict[str, object] = {}
    if cfg_file.is_file():
        try:
            loaded = json.loads(cfg_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError):
            data = {}

    env_values = parse_env_file(dot_env)
    api_key = (
        os.environ.get("OPENWEATHER_API_KEY")
        or env_values.get("OPENWEATHER_API_KEY")
        or str(data.get("api_key", ""))
    ).strip()

    units = str(data.get("units", "metric")).strip().lower()
    if units not in ("metric", "imperial"):
        units = "metric"

    raw_recent = data.get("recent_cities", [])
    recent_cities: List[str] = []
    if isinstance(raw_recent, list):
        for item in raw_recent:
            if isinstance(item, str) and item.strip() and item.strip() not in recent_cities:
                recent_cities.append(item.strip())

    return AppConfig(
        api_key=api_key,
        units=units,
        recent_cities=recent_cities[:MAX_RECENT_CITIES],
    )


def save_config(config: AppConfig, config_path: Path | None = None) -> None:
    """Persist application configuration to config.json."""
    cfg_file = config_path or (get_project_root() / "config.json")
    payload = {
        "api_key": config.api_key.strip(),
        "units": config.units if config.units in ("metric", "imperial") else "metric",
        "recent_cities": config.recent_cities[:MAX_RECENT_CITIES],
    }
    cfg_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def add_recent_city(recent_cities: List[str], city_label: str) -> List[str]:
    """Insert a city at the front of recent_cities, deduplicated case-insensitively."""
    cleaned = city_label.strip()
    if not cleaned:
        return recent_cities[:MAX_RECENT_CITIES]
    filtered = [c for c in recent_cities if c.lower() != cleaned.lower()]
    return [cleaned, *filtered][:MAX_RECENT_CITIES]


def build_city_choices(recent_cities: List[str]) -> List[str]:
    """Combine recent searches and default popular cities without duplicates."""
    seen = set()
    choices: List[str] = []
    for city in [*recent_cities, *DEFAULT_POPULAR_CITIES]:
        key = city.lower()
        if key not in seen:
            seen.add(key)
            choices.append(city)
    return choices
