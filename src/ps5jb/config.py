
"""
PS5JB - Local Configuration Management

Stores non-sensitive console and application preferences.
Configuration is kept separate from application source code.
"""

import ipaddress
import json
import os
import tempfile

from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_VERSION = 1


class ConfigError(ValueError):
    """Raised when configuration data is invalid."""


def default_config() -> dict[str, Any]:
    """Return a fresh default configuration."""

    return {
        "schema_version": CONFIG_VERSION,
        "console": {
            "ip_address": None,
            "firmware": None,
        },
        "preferences": {
            "theme": "system",
            "confirm_actions": True,
        },
    }


def get_data_dir() -> Path:
    """Return the local application data directory."""

    override = os.environ.get("PS5JB_HOME")

    if override:
        return Path(override).expanduser().resolve()

    return PROJECT_ROOT / "data"


def get_config_path() -> Path:
    """Return the default configuration file location."""

    return get_data_dir() / "config.json"


def validate_config(raw: Any) -> dict[str, Any]:
    """Validate and normalize configuration data."""

    if not isinstance(raw, dict):
        raise ConfigError("Configuration must be a JSON object.")

    allowed = {"schema_version", "console", "preferences"}

    if set(raw) - allowed:
        raise ConfigError("Configuration contains unknown top-level keys.")

    if raw.get("schema_version") != CONFIG_VERSION:
        raise ConfigError("Unsupported configuration version.")

    console = raw.get("console", {})
    preferences = raw.get("preferences", {})

    if not isinstance(console, dict):
        raise ConfigError("'console' must be an object.")

    if not isinstance(preferences, dict):
        raise ConfigError("'preferences' must be an object.")

    if set(console) - {"ip_address", "firmware"}:
        raise ConfigError("Unknown console configuration key.")

    if set(preferences) - {"theme", "confirm_actions"}:
        raise ConfigError("Unknown preference key.")

    ip_address = console.get("ip_address")
    firmware = console.get("firmware")

    if ip_address is not None:
        if not isinstance(ip_address, str):
            raise ConfigError("Console IP address must be text.")

        try:
            ipaddress.ip_address(ip_address)
        except ValueError as exc:
            raise ConfigError("Invalid console IP address.") from exc

    if firmware is not None:
        if (
            not isinstance(firmware, str)
            or not firmware.strip()
            or len(firmware) > 30
        ):
            raise ConfigError("Invalid console firmware value.")

    theme = preferences.get("theme", "system")

    if theme not in ("system", "light", "dark"):
        raise ConfigError("Theme must be system, light, or dark.")

    confirm_actions = preferences.get("confirm_actions", True)

    if not isinstance(confirm_actions, bool):
        raise ConfigError("'confirm_actions' must be true or false.")

    return {
        "schema_version": CONFIG_VERSION,
        "console": {
            "ip_address": ip_address,
            "firmware": firmware.strip() if firmware else None,
        },
        "preferences": {
            "theme": theme,
            "confirm_actions": confirm_actions,
        },
    }


def load_config(
    path: str | Path | None = None,
) -> dict[str, Any]:
    """Load configuration, or return defaults when no file exists."""

    config_path = Path(path) if path is not None else get_config_path()

    if not config_path.exists():
        return default_config()

    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"Could not read configuration: {exc}") from exc

    return validate_config(raw)


def save_config(
    config: dict[str, Any],
    path: str | Path | None = None,
) -> Path:
    """Validate and atomically save configuration with private permissions."""

    validated = validate_config(config)
    config_path = Path(path) if path is not None else get_config_path()

    config_path.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary_name = tempfile.mkstemp(
        prefix=".ps5jb-config-",
        suffix=".tmp",
        dir=config_path.parent,
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(validated, file, indent=2)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())

        os.chmod(temporary_name, 0o600)
        os.replace(temporary_name, config_path)
        os.chmod(config_path, 0o600)

    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise

    return config_path
