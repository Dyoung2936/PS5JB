"""
PS5JB - Local Configuration Management

Stores separate PS4 and PS5 profiles while keeping only one
platform selected as the active view at a time.
"""

import ipaddress
import json
import os
import tempfile

from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CONFIG_VERSION = 2

PLATFORMS = ("PS4", "PS5")
CONSOLE_MODELS = ("Original", "Slim", "Pro")

PROFILE_KEYS = {
    "model",
    "model_number",
    "ip_address",
    "firmware",
}

LEGACY_CONSOLE_KEYS = {
    "ip_address",
    "firmware",
}


class ConfigError(ValueError):
    """Raised when configuration data is invalid."""


def _empty_profile() -> dict[str, Any]:
    """Return an empty console profile."""

    return {
        "model": None,
        "model_number": None,
        "ip_address": None,
        "firmware": None,
    }


def default_config() -> dict[str, Any]:
    """Return a fresh default configuration."""

    return {
        "schema_version": CONFIG_VERSION,
        "selected_platform": None,
        "consoles": {
            "PS4": _empty_profile(),
            "PS5": _empty_profile(),
        },
        "unassigned_console": {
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


def _normalize_ip_address(value: Any) -> str | None:
    """Validate an optional IP address."""

    if value is None:
        return None

    if not isinstance(value, str):
        raise ConfigError("Console IP address must be text.")

    value = value.strip()

    try:
        return str(ipaddress.ip_address(value))
    except ValueError as exc:
        raise ConfigError("Invalid console IP address.") from exc


def _normalize_firmware(value: Any) -> str | None:
    """Validate an optional firmware label."""

    if value is None:
        return None

    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value.strip()) > 30
    ):
        raise ConfigError("Invalid console firmware value.")

    return value.strip()


def _normalize_model(value: Any) -> str | None:
    """Validate and normalize a console model category."""

    if value is None:
        return None

    if not isinstance(value, str):
        raise ConfigError("Console model must be text.")

    normalized = value.strip().casefold()

    models = {
        model.casefold(): model
        for model in CONSOLE_MODELS
    }

    if normalized not in models:
        raise ConfigError(
            "Console model must be Original, Slim, or Pro."
        )

    return models[normalized]


def _normalize_model_number(
    value: Any,
    platform: str,
) -> str | None:
    """Validate the model-number family for a platform."""

    if value is None:
        return None

    if not isinstance(value, str):
        raise ConfigError("Console model number must be text.")

    value = value.strip().upper()

    if not value or len(value) > 30:
        raise ConfigError("Invalid console model number.")

    expected_prefix = "CUH-" if platform == "PS4" else "CFI-"

    if not value.startswith(expected_prefix):
        raise ConfigError(
            f"{platform} model numbers must begin with "
            f"{expected_prefix}"
        )

    return value


def _normalize_profile(
    raw: Any,
    platform: str,
) -> dict[str, Any]:
    """Validate and normalize one platform profile."""

    if not isinstance(raw, dict):
        raise ConfigError(f"{platform} profile must be an object.")

    if set(raw) - PROFILE_KEYS:
        raise ConfigError(
            f"{platform} profile contains an unknown key."
        )

    return {
        "model": _normalize_model(raw.get("model")),
        "model_number": _normalize_model_number(
            raw.get("model_number"),
            platform,
        ),
        "ip_address": _normalize_ip_address(
            raw.get("ip_address")
        ),
        "firmware": _normalize_firmware(
            raw.get("firmware")
        ),
    }


def _normalize_unassigned_console(
    raw: Any,
) -> dict[str, Any]:
    """Validate legacy details not yet assigned to a platform."""

    if not isinstance(raw, dict):
        raise ConfigError(
            "'unassigned_console' must be an object."
        )

    if set(raw) - LEGACY_CONSOLE_KEYS:
        raise ConfigError(
            "'unassigned_console' contains an unknown key."
        )

    return {
        "ip_address": _normalize_ip_address(
            raw.get("ip_address")
        ),
        "firmware": _normalize_firmware(
            raw.get("firmware")
        ),
    }


def _migrate_v1_config(raw: dict[str, Any]) -> dict[str, Any]:
    """
    Convert the original single-console configuration to version 2.

    The old console is deliberately left unassigned because the
    original configuration did not identify whether it was a PS4
    or PS5.
    """

    allowed = {
        "schema_version",
        "console",
        "preferences",
    }

    if set(raw) - allowed:
        raise ConfigError(
            "Configuration contains unknown top-level keys."
        )

    old_console = raw.get("console", {})
    preferences = raw.get("preferences", {})

    if not isinstance(old_console, dict):
        raise ConfigError("'console' must be an object.")

    if set(old_console) - LEGACY_CONSOLE_KEYS:
        raise ConfigError(
            "Unknown legacy console configuration key."
        )

    if not isinstance(preferences, dict):
        raise ConfigError("'preferences' must be an object.")

    migrated = default_config()

    migrated["unassigned_console"] = {
        "ip_address": old_console.get("ip_address"),
        "firmware": old_console.get("firmware"),
    }

    migrated["preferences"] = preferences

    return migrated


def validate_config(raw: Any) -> dict[str, Any]:
    """Validate and normalize configuration data."""

    if not isinstance(raw, dict):
        raise ConfigError("Configuration must be a JSON object.")

    version = raw.get("schema_version")

    if version == 1:
        raw = _migrate_v1_config(raw)

    elif version != CONFIG_VERSION:
        raise ConfigError("Unsupported configuration version.")

    allowed = {
        "schema_version",
        "selected_platform",
        "consoles",
        "unassigned_console",
        "preferences",
    }

    if set(raw) - allowed:
        raise ConfigError(
            "Configuration contains unknown top-level keys."
        )

    selected_platform = raw.get("selected_platform")

    if selected_platform is not None:
        if not isinstance(selected_platform, str):
            raise ConfigError("Selected platform must be text or null.")

        selected_platform = selected_platform.strip().upper()

        if selected_platform not in PLATFORMS:
            raise ConfigError("Selected platform must be PS4 or PS5.")

    raw_consoles = raw.get("consoles", {})

    if not isinstance(raw_consoles, dict):
        raise ConfigError("'consoles' must be an object.")

    if set(raw_consoles) - set(PLATFORMS):
        raise ConfigError(
            "'consoles' contains an unsupported platform."
        )

    consoles = {}

    for platform in PLATFORMS:
        consoles[platform] = _normalize_profile(
            raw_consoles.get(platform, {}),
            platform,
        )

    unassigned_console = _normalize_unassigned_console(
        raw.get(
            "unassigned_console",
            {},
        )
    )

    preferences = raw.get("preferences", {})

    if not isinstance(preferences, dict):
        raise ConfigError("'preferences' must be an object.")

    if set(preferences) - {"theme", "confirm_actions"}:
        raise ConfigError("Unknown preference key.")

    theme = preferences.get("theme", "system")

    if theme not in ("system", "light", "dark"):
        raise ConfigError("Theme must be system, light, or dark.")

    confirm_actions = preferences.get("confirm_actions", True)

    if not isinstance(confirm_actions, bool):
        raise ConfigError("'confirm_actions' must be true or false.")

    return {
        "schema_version": CONFIG_VERSION,
        "selected_platform": selected_platform,
        "consoles": consoles,
        "unassigned_console": unassigned_console,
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
        raw = json.loads(
            config_path.read_text(encoding="utf-8")
        )

    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(
            f"Could not read configuration: {exc}"
        ) from exc

    return validate_config(raw)


def save_config(
    config: dict[str, Any],
    path: str | Path | None = None,
) -> Path:
    """Validate and atomically save configuration with private permissions."""

    validated = validate_config(config)

    config_path = (
        Path(path)
        if path is not None
        else get_config_path()
    )

    config_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    fd, temporary_name = tempfile.mkstemp(
        prefix=".ps5jb-config-",
        suffix=".tmp",
        dir=config_path.parent,
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(
                validated,
                file,
                indent=2,
            )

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