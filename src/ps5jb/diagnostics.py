
"""
PS5JB - System Diagnostics

Read-only checks of the local development environment.
"""

import platform
import shutil
import sys
import tomllib

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DiagnosticResult:
    name: str
    status: str
    detail: str


def project_root() -> Path:
    """Locate the PS5JB project root."""
    return Path(__file__).resolve().parents[2]


def check_python() -> DiagnosticResult:
    version = platform.python_version()
    supported = sys.version_info >= (3, 11)

    return DiagnosticResult(
        name="Python",
        status="PASS" if supported else "FAIL",
        detail=f"Python {version}",
    )


def check_virtual_environment() -> DiagnosticResult:
    active = sys.prefix != sys.base_prefix

    return DiagnosticResult(
        name="Virtual environment",
        status="PASS" if active else "WARN",
        detail=(
            "Project virtual environment is active."
            if active
            else "Activate the project's .venv environment."
        ),
    )


def check_project_layout(root: Path) -> DiagnosticResult:
    required = [
        "pyproject.toml",
        "README.md",
        "src/ps5jb/__init__.py",
        "src/ps5jb/cli.py",
        "src/ps5jb/firmware.py",
        "src/ps5jb/diagnostics.py",
    ]

    missing = [
        item for item in required
        if not (root / item).is_file()
    ]

    return DiagnosticResult(
        name="Project structure",
        status="PASS" if not missing else "FAIL",
        detail=(
            "All required foundation files are present."
            if not missing
            else "Missing: " + ", ".join(missing)
        ),
    )


def check_project_configuration(root: Path) -> DiagnosticResult:
    config = root / "pyproject.toml"

    try:
        with config.open("rb") as file:
            data = tomllib.load(file)

        name = data["project"]["name"]

        if name != "ps5jb":
            raise ValueError("Unexpected project name.")

        return DiagnosticResult(
            name="Project configuration",
            status="PASS",
            detail="pyproject.toml is valid.",
        )

    except (OSError, ValueError, KeyError, tomllib.TOMLDecodeError) as exc:
        return DiagnosticResult(
            name="Project configuration",
            status="FAIL",
            detail=str(exc),
        )


def check_executable(name: str, required: bool = False) -> DiagnosticResult:
    path = shutil.which(name)

    if path:
        return DiagnosticResult(
            name=f"Dependency: {name}",
            status="PASS",
            detail=path,
        )

    return DiagnosticResult(
        name=f"Dependency: {name}",
        status="FAIL" if required else "INFO",
        detail=(
            "Required executable not found."
            if required
            else "Optional executable is not installed."
        ),
    )


def run_diagnostics(
    root: Path | None = None,
) -> list[DiagnosticResult]:
    """Run the local, read-only system checks."""

    root = root or project_root()

    return [
        check_python(),
        check_virtual_environment(),
        check_project_layout(root),
        check_project_configuration(root),
        check_executable("git", required=True),
        check_executable("ip", required=True),
        check_executable("tmux"),
        check_executable("nft"),
        check_executable("dnsmasq"),
    ]
