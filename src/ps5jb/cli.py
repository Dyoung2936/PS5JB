
"""
PS5JB - Command Line Interface

Main entry point for firmware research, diagnostics,
configuration management, and the local web dashboard.
"""

import argparse
import sys

from ps5jb.config import (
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


APP_NAME = "PS5JB"
VERSION = "0.1.0"


def build_parser() -> argparse.ArgumentParser:
    """Build the complete PS5JB command-line interface."""

    parser = argparse.ArgumentParser(
        prog="ps5jb",
        description="PS5 firmware research and preparation workbench.",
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

    # ---------------------------------------------------------
    # SYSTEM DIAGNOSTICS
    # ---------------------------------------------------------

    commands.add_parser(
        "doctor",
        help="Inspect the local application environment.",
    )

    # ---------------------------------------------------------
    # FIRMWARE RESEARCH
    # ---------------------------------------------------------

    firmware = commands.add_parser(
        "firmware",
        help="Firmware research tools.",
    )

    firmware_commands = firmware.add_subparsers(
        dest="firmware_command",
        required=True,
    )

    check = firmware_commands.add_parser(
        "check",
        help="Check a version against the selected research source.",
    )

    check.add_argument(
        "version",
        help="Firmware version to examine.",
    )

    firmware_commands.add_parser(
        "list",
        help="List firmware versions documented by the source.",
    )

    # ---------------------------------------------------------
    # CONFIGURATION MANAGEMENT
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
        help="Display current configuration.",
    )

    set_console_parser = config_commands.add_parser(
        "set-console",
        help="Save console network and firmware information.",
    )

    set_console_parser.add_argument(
        "--ip",
        help="Console IP address.",
    )

    set_console_parser.add_argument(
        "--firmware",
        help="Console firmware version.",
    )

    # ---------------------------------------------------------
    # LOCAL WEB DASHBOARD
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

def show_firmware(version: str) -> int:
    """Display a firmware research assessment."""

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
    print("PS5JB - FIRMWARE RESEARCH")
    print("=" * 58)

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


def show_firmware_list() -> int:
    """Display documented firmware versions."""

    versions = supported_versions()

    print()
    print("PS5JB - DOCUMENTED FIRMWARE VERSIONS")
    print("=" * 42)

    for version in versions:
        print(f"  {version}")

    print("=" * 42)
    print(f"Total documented versions: {len(versions)}")
    print("Source: Relapse-Exploit (ntfargo)")
    print(
        "Reference: "
        "https://github.com/ntfargo/Relapse-Exploit"
    )

    return 0


# =============================================================
# CONFIGURATION
# =============================================================

def show_config() -> int:
    """Display current application configuration."""

    try:
        config = load_config()

    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    console = config["console"]
    preferences = config["preferences"]

    print()
    print("=" * 55)
    print("PS5JB - APPLICATION CONFIGURATION")
    print("=" * 55)

    print(f"Configuration file: {get_config_path()}")

    print()
    print("CONSOLE")
    print(
        f"  IP address: "
        f"{console['ip_address'] or 'Not configured'}"
    )
    print(
        f"  Firmware:   "
        f"{console['firmware'] or 'Not configured'}"
    )

    print()
    print("PREFERENCES")
    print(f"  Theme: {preferences['theme']}")
    print(
        f"  Confirm actions: "
        f"{preferences['confirm_actions']}"
    )

    print("=" * 55)

    return 0


def set_console(args: argparse.Namespace) -> int:
    """Save console information."""

    if args.ip is None and args.firmware is None:
        print(
            "Provide at least one of --ip or --firmware.",
            file=sys.stderr,
        )
        return 2

    try:
        config = load_config()

        if args.ip is not None:
            config["console"]["ip_address"] = args.ip

        if args.firmware is not None:
            config["console"]["firmware"] = (
                parse_firmware_version(args.firmware)
            )

        path = save_config(config)

    except (ConfigError, ValueError) as exc:
        print(
            f"Configuration error: {exc}",
            file=sys.stderr,
        )
        return 2

    print(f"Configuration saved: {path}")

    if args.ip is not None:
        print(f"Console IP: {args.ip}")

    if args.firmware is not None:
        print(
            f"Console firmware: "
            f"{config['console']['firmware']}"
        )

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
            return show_firmware(args.version)

        if args.firmware_command == "list":
            return show_firmware_list()

    if args.command == "config":

        if args.config_command == "show":
            return show_config()

        if args.config_command == "set-console":
            return set_console(args)

    if args.command == "web":
        return launch_web(args.port)

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
