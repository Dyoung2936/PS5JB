"""
PS5JB - Command Line Interface

PlayStation 4 and PlayStation 5 research, diagnostics,
configuration management, integrity records, and dashboard.
"""

import argparse
import sys

from pathlib import Path

from ps5jb.config import (
    CONSOLE_MODELS,
    PLATFORMS,
    ConfigError,
    get_config_path,
    load_config,
    save_config,
)

from ps5jb.diagnostics import run_diagnostics

from ps5jb.firmware import (
    FirmwareStatus,
    assess_firmware,
    parse_firmware_version,
    supported_versions,
)

from ps5jb.ps4_firmware import (
    EvidenceStatus,
    assess_ps4_firmware,
    changelog_additions,
    community_chart_versions,
    goldhen_upstream_versions,
)

from ps5jb.integrity import (
    IntegrityError,
    create_manifest,
    load_manifest,
    save_manifest,
    verify_manifest,
)


APP_NAME = "PS5JB"
VERSION = "0.1.0"

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_MANIFEST = "data/integrity/manifest.json"

INTEGRITY_FILES = (
    "README.md",
    "pyproject.toml",
    "src/ps5jb/__init__.py",
    "src/ps5jb/__main__.py",
    "src/ps5jb/cli.py",
    "src/ps5jb/config.py",
    "src/ps5jb/diagnostics.py",
    "src/ps5jb/firmware.py",
    "src/ps5jb/ps4_firmware.py",
    "src/ps5jb/integrity.py",
    "src/ps5jb/web/__init__.py",
    "src/ps5jb/web/server.py",
    "src/ps5jb/web/templates/index.html",
    "src/ps5jb/web/static/css/dashboard.css",
    "src/ps5jb/web/static/css/learning.css",
    "src/ps5jb/web/static/js/dashboard.js",
    "src/ps5jb/web/static/data/learning_library.json",
    "tests/test_config.py",
    "tests/test_diagnostics.py",
    "tests/test_firmware.py",
    "tests/test_ps4_firmware.py",
    "tests/test_integrity.py",
    "tests/test_web.py",
)


def resolve_manifest_path(value: str) -> Path:
    """Resolve a manifest path relative to the project root."""

    path = Path(value).expanduser()

    if not path.is_absolute():
        path = PROJECT_ROOT / path

    return path.resolve()


def build_parser() -> argparse.ArgumentParser:
    """Build the complete PS5JB command-line interface."""

    parser = argparse.ArgumentParser(
        prog="ps5jb",
        description=(
            "PlayStation 4 and PlayStation 5 "
            "research and preparation workbench."
        ),
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"{APP_NAME} {VERSION}",
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    commands.add_parser(
        "doctor",
        help="Inspect the local application environment.",
    )

    # ---------------------------------------------------------
    # FIRMWARE RESEARCH
    # ---------------------------------------------------------

    firmware = commands.add_parser(
        "firmware",
        help="Platform-specific firmware research tools.",
    )

    firmware_commands = firmware.add_subparsers(
        dest="firmware_command",
        required=True,
    )

    check = firmware_commands.add_parser(
        "check",
        help="Check a version against platform-specific sources.",
    )

    check.add_argument(
        "version",
        help="Firmware version to examine.",
    )

    check.add_argument(
        "--platform",
        required=True,
        choices=PLATFORMS,
        help="Console platform whose research sources should be used.",
    )

    list_parser = firmware_commands.add_parser(
        "list",
        help="List firmware versions documented by platform sources.",
    )

    list_parser.add_argument(
        "--platform",
        required=True,
        choices=PLATFORMS,
        help="Platform whose documented versions should be listed.",
    )

    # ---------------------------------------------------------
    # CONFIGURATION
    # ---------------------------------------------------------

    config = commands.add_parser(
        "config",
        help="Manage local application configuration.",
    )

    config_commands = config.add_subparsers(
        dest="config_command",
        required=True,
    )

    config_commands.add_parser(
        "show",
        help="Display both platform profiles and the active selection.",
    )

    set_console_parser = config_commands.add_parser(
        "set-console",
        help="Select and configure one platform profile.",
    )

    set_console_parser.add_argument(
        "--platform",
        required=True,
        choices=PLATFORMS,
        help="Platform profile to select and configure.",
    )

    set_console_parser.add_argument(
        "--model",
        choices=CONSOLE_MODELS,
        help="Console model category: Original, Slim, or Pro.",
    )

    set_console_parser.add_argument(
        "--model-number",
        help="Optional model number, such as CUH-2215B or CFI-1215A.",
    )

    set_console_parser.add_argument(
        "--ip",
        help="Console IP address.",
    )

    set_console_parser.add_argument(
        "--firmware",
        help="Installed system software version.",
    )

    set_console_parser.add_argument(
        "--adopt-unassigned",
        action="store_true",
        help=(
            "Move legacy IP and firmware values into this platform "
            "profile when those fields are currently empty."
        ),
    )

    # ---------------------------------------------------------
    # INTEGRITY
    # ---------------------------------------------------------

    integrity = commands.add_parser(
        "integrity",
        help="Create and verify local SHA-256 integrity records.",
    )

    integrity_commands = integrity.add_subparsers(
        dest="integrity_command",
        required=True,
    )

    create = integrity_commands.add_parser(
        "create",
        help="Create a baseline for selected PS5JB project files.",
    )

    create.add_argument(
        "--manifest",
        default=DEFAULT_MANIFEST,
        help=(
            "Manifest output path relative to the project root "
            f"(default: {DEFAULT_MANIFEST})."
        ),
    )

    verify = integrity_commands.add_parser(
        "verify",
        help="Compare project files with the saved integrity baseline.",
    )

    verify.add_argument(
        "--manifest",
        default=DEFAULT_MANIFEST,
        help=(
            "Manifest path relative to the project root "
            f"(default: {DEFAULT_MANIFEST})."
        ),
    )

    # ---------------------------------------------------------
    # WEB DASHBOARD
    # ---------------------------------------------------------

    web = commands.add_parser(
        "web",
        help="Launch the local PS5JB browser dashboard.",
    )

    web.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Dashboard port (default: 5000).",
    )

    return parser


# =============================================================
# DIAGNOSTICS
# =============================================================

def show_doctor() -> int:
    """Display system diagnostic results."""

    results = run_diagnostics()

    counts = {
        "PASS": 0,
        "WARN": 0,
        "FAIL": 0,
        "INFO": 0,
    }

    print()
    print("=" * 60)
    print("PS5JB - SYSTEM DIAGNOSTICS")
    print("=" * 60)

    for result in results:
        counts[result.status] += 1

        print(f"[{result.status:<4}] {result.name}")
        print(f"       {result.detail}")

    print()
    print("-" * 60)

    print(
        f"PASS: {counts['PASS']}  "
        f"WARN: {counts['WARN']}  "
        f"FAIL: {counts['FAIL']}  "
        f"INFO: {counts['INFO']}"
    )

    print("=" * 60)

    if counts["FAIL"]:
        print("Some required checks failed.")
        return 1

    print("Diagnostic checks completed.")
    return 0


# =============================================================
# FIRMWARE RESEARCH
# =============================================================

def show_ps5_firmware(version: str) -> int:
    """Display the existing PS5 research assessment."""

    try:
        result = assess_firmware(version)

    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    status = (
        "LISTED"
        if result.status == FirmwareStatus.LISTED
        else "NOT LISTED"
    )

    print()
    print("=" * 58)
    print("PS5JB - PS5 FIRMWARE RESEARCH")
    print("=" * 58)

    print("Platform:       PS5")
    print(f"Input:          {result.input_value}")
    print(f"Normalized:     {result.version}")
    print(f"Source status:  {status}")
    print(f"Source:         {result.source_name}")
    print(f"Checked on:     {result.source_checked_on}")
    print(f"Reference:      {result.source_url}")

    print()
    print("Assessment:")
    print(result.explanation)

    print()
    print("Important:")
    print("This is a source lookup, not a jailbreak guarantee.")
    print("Other research may cover versions not listed here.")

    print("=" * 58)

    return 0


def show_ps4_firmware(version: str) -> int:
    """Display independent PS4 firmware source assessments."""

    try:
        result = assess_ps4_firmware(version)

    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print()
    print("=" * 68)
    print("PS5JB - PS4 MULTI-SOURCE FIRMWARE RESEARCH")
    print("=" * 68)

    print(f"Input:      {result.input_value}")
    print(f"Normalized: {result.version}")
    print()

    for evidence in result.assessments:
        print("-" * 68)
        print(evidence.source_name)
        print("-" * 68)
        print(f"Status:      {evidence.status.value}")
        print(f"Confidence:  {evidence.confidence}")
        print(
            f"Source date: "
            f"{evidence.source_date or 'Not specified'}"
        )
        print(f"Checked on:  {evidence.source_checked_on}")
        print(f"Reference:   {evidence.source_url}")
        print()
        print(evidence.explanation)
        print()

    print("-" * 68)
    print("RESEARCH NOTES")

    for note in result.notes:
        print(f"- {note}")

    print("=" * 68)

    return 0


def show_firmware(platform: str, version: str) -> int:
    """Dispatch to the correct platform-specific research module."""

    if platform == "PS4":
        return show_ps4_firmware(version)

    return show_ps5_firmware(version)


def show_firmware_list(platform: str) -> int:
    """Display documented versions for a selected platform."""

    if platform == "PS5":
        versions = supported_versions()

        print()
        print("PS5JB - PS5 DOCUMENTED FIRMWARE VERSIONS")
        print("=" * 46)

        for version in versions:
            print(f"  {version}")

        print("=" * 46)
        print(f"Total documented versions: {len(versions)}")
        print("Source: Relapse-Exploit (ntfargo)")
        print(
            "Reference: "
            "https://github.com/ntfargo/Relapse-Exploit"
        )

        return 0

    upstream = goldhen_upstream_versions()
    chart = community_chart_versions()
    additions = changelog_additions()

    print()
    print("=" * 68)
    print("PS5JB - PS4 FIRMWARE RESEARCH LISTS")
    print("=" * 68)

    print()
    print("OFFICIAL GOLDHEN v2.4b18 RELEASE LIST")
    print("These versions appear in that release's Supported Firmware section.")

    for version in upstream:
        print(f"  {version}")

    print(f"Total: {len(upstream)}")

    print()
    print("LATER GOLDHEN CHANGELOG ADDITIONS")
    print("Secondary archived changelog mirror; not a full compatibility list.")

    for version, release in additions:
        print(f"  {version:<8} recorded in {release}")

    print()
    print("CONSOLEMODS COMMUNITY CHART ENTRIES")

    for version in chart:
        print(f"  {version}")

    print(f"Total exact entries: {len(chart)}")

    print()
    print("14.04 RESEARCH NOTE")
    print(
        "The community chart says no public userland or kernel "
        "exploit is listed for 14.04."
    )
    print(
        "A December 11 private-demo report is recorded separately "
        "by the firmware checker."
    )

    print()
    print("The three lists describe different sources and must not be merged.")
    print("=" * 68)

    return 0


# =============================================================
# CONFIGURATION
# =============================================================

def show_config() -> int:
    """Display both platform profiles and the active selection."""

    try:
        config = load_config()

    except ConfigError as exc:
        print(
            f"Configuration error: {exc}",
            file=sys.stderr,
        )
        return 1

    print()
    print("=" * 60)
    print("PS5JB - APPLICATION CONFIGURATION")
    print("=" * 60)

    print(f"Configuration file: {get_config_path()}")
    print(
        "Active platform:   "
        f"{config['selected_platform'] or 'Not selected'}"
    )

    for platform in PLATFORMS:
        console = config["consoles"][platform]

        print()
        print(f"{platform} PROFILE")
        print(
            f"  Model:        "
            f"{console['model'] or 'Not configured'}"
        )
        print(
            f"  Model number: "
            f"{console['model_number'] or 'Not configured'}"
        )
        print(
            f"  IP address:   "
            f"{console['ip_address'] or 'Not configured'}"
        )
        print(
            f"  Firmware:     "
            f"{console['firmware'] or 'Not configured'}"
        )

    unassigned = config["unassigned_console"]

    if unassigned["ip_address"] or unassigned["firmware"]:
        print()
        print("UNASSIGNED LEGACY DETAILS")
        print(
            f"  IP address: "
            f"{unassigned['ip_address'] or 'Not configured'}"
        )
        print(
            f"  Firmware:   "
            f"{unassigned['firmware'] or 'Not configured'}"
        )
        print(
            "  These values have not been assigned to PS4 or PS5."
        )

    preferences = config["preferences"]

    print()
    print("PREFERENCES")
    print(f"  Theme: {preferences['theme']}")
    print(
        f"  Confirm actions: "
        f"{preferences['confirm_actions']}"
    )

    print("=" * 60)

    return 0


def set_console(args: argparse.Namespace) -> int:
    """Select and update one platform profile."""

    supplied_values = any((
        args.model is not None,
        args.model_number is not None,
        args.ip is not None,
        args.firmware is not None,
        args.adopt_unassigned,
    ))

    if not supplied_values:
        print(
            "Provide at least one console setting or "
            "use --adopt-unassigned.",
            file=sys.stderr,
        )
        return 2

    try:
        config = load_config()

        platform = args.platform
        profile = config["consoles"][platform]

        config["selected_platform"] = platform

        if args.adopt_unassigned:
            legacy = config["unassigned_console"]

            for key in ("ip_address", "firmware"):
                legacy_value = legacy[key]

                if legacy_value is None:
                    continue

                if profile[key] is not None:
                    raise ConfigError(
                        f"Cannot adopt legacy {key}: the {platform} "
                        "profile already has a value. Review that "
                        "profile before adopting legacy details."
                    )

                profile[key] = legacy_value
                legacy[key] = None

        if args.model is not None:
            profile["model"] = args.model

        if args.model_number is not None:
            profile["model_number"] = args.model_number

        if args.ip is not None:
            profile["ip_address"] = args.ip

        if args.firmware is not None:
            profile["firmware"] = parse_firmware_version(
                args.firmware
            )

        path = save_config(config)

    except (ConfigError, ValueError) as exc:
        print(
            f"Configuration error: {exc}",
            file=sys.stderr,
        )
        return 2

    saved_profile = config["consoles"][platform]

    print()
    print(f"{platform} profile selected.")
    print(f"Configuration saved: {path}")
    print(f"Model:        {saved_profile['model'] or 'Not configured'}")
    print(
        f"Model number: "
        f"{saved_profile['model_number'] or 'Not configured'}"
    )
    print(
        f"IP address:   "
        f"{saved_profile['ip_address'] or 'Not configured'}"
    )
    print(
        f"Firmware:     "
        f"{saved_profile['firmware'] or 'Not configured'}"
    )

    return 0


# =============================================================
# INTEGRITY MANAGEMENT
# =============================================================

def create_integrity_baseline(manifest_value: str) -> int:
    """Create a SHA-256 baseline for the selected project files."""

    destination = resolve_manifest_path(manifest_value)

    try:
        manifest = create_manifest(
            PROJECT_ROOT,
            INTEGRITY_FILES,
        )

        save_manifest(
            manifest,
            destination,
        )

    except IntegrityError as exc:
        print(
            f"Integrity error: {exc}",
            file=sys.stderr,
        )
        return 1

    except OSError as exc:
        print(
            f"Could not create integrity baseline: {exc}",
            file=sys.stderr,
        )
        return 1

    print()
    print("=" * 60)
    print("PS5JB - INTEGRITY BASELINE CREATED")
    print("=" * 60)

    print(f"Project root: {PROJECT_ROOT}")
    print(f"Manifest:     {destination}")
    print(f"Files hashed: {len(manifest['records'])}")

    for record in manifest["records"]:
        print(
            f"  SHA-256  {record['sha256']}  "
            f"{record['path']}"
        )

    print()
    print("The checked project files were not modified.")
    print("The manifest is a local reference, not a signed attestation.")
    print("=" * 60)

    return 0


def verify_integrity_baseline(manifest_value: str) -> int:
    """Verify project files against a previously saved baseline."""

    manifest_path = resolve_manifest_path(manifest_value)

    try:
        manifest = load_manifest(manifest_path)

        results = verify_manifest(
            manifest,
            PROJECT_ROOT,
        )

    except IntegrityError as exc:
        print(
            f"Integrity error: {exc}",
            file=sys.stderr,
        )
        return 1

    counts = {
        "MATCH": 0,
        "CHANGED": 0,
        "MISSING": 0,
        "INVALID": 0,
    }

    print()
    print("=" * 60)
    print("PS5JB - INTEGRITY VERIFICATION")
    print("=" * 60)

    print(f"Project root: {PROJECT_ROOT}")
    print(f"Manifest:     {manifest_path}")
    print()

    for result in results:
        status = result["status"]
        counts[status] += 1

        print(f"[{status:<7}] {result['path']}")

        if status == "CHANGED":
            print(
                f"          Expected size: "
                f"{result['expected_size_bytes']}"
            )
            print(
                f"          Actual size:   "
                f"{result['actual_size_bytes']}"
            )

    print()
    print("-" * 60)
    print(
        f"MATCH: {counts['MATCH']}  "
        f"CHANGED: {counts['CHANGED']}  "
        f"MISSING: {counts['MISSING']}  "
        f"INVALID: {counts['INVALID']}"
    )
    print("=" * 60)

    problems = (
        counts["CHANGED"]
        + counts["MISSING"]
        + counts["INVALID"]
    )

    if problems:
        print("Integrity differences were detected.")
        return 1

    print("All recorded files match the saved baseline.")
    return 0


# =============================================================
# WEB DASHBOARD
# =============================================================

def launch_web(port: int) -> int:
    """Launch the local Flask dashboard."""

    if not 1024 <= port <= 65535:
        print(
            "Error: port must be between 1024 and 65535.",
            file=sys.stderr,
        )
        return 2

    try:
        from ps5jb.web.server import run_server

    except ImportError as exc:
        print(
            f"Could not load the web application: {exc}",
            file=sys.stderr,
        )
        return 1

    try:
        run_server(port)

    except OSError as exc:
        print(
            f"Could not start dashboard: {exc}",
            file=sys.stderr,
        )
        return 1

    return 0


# =============================================================
# MAIN ENTRY POINT
# =============================================================

def main(argv: list[str] | None = None) -> int:
    """Dispatch commands to their respective handlers."""

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "doctor":
        return show_doctor()

    if args.command == "firmware":

        if args.firmware_command == "check":
            return show_firmware(
                args.platform,
                args.version,
            )

        if args.firmware_command == "list":
            return show_firmware_list(args.platform)

    if args.command == "config":

        if args.config_command == "show":
            return show_config()

        if args.config_command == "set-console":
            return set_console(args)

    if args.command == "integrity":

        if args.integrity_command == "create":
            return create_integrity_baseline(args.manifest)

        if args.integrity_command == "verify":
            return verify_integrity_baseline(args.manifest)

    if args.command == "web":
        return launch_web(args.port)

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())