"""
PS5JB - Local Web Dashboard Server

Provides a local dashboard, platform-aware firmware research,
system diagnostics, console configuration, and file integrity APIs.

The server listens on localhost only.
"""

from pathlib import Path

from flask import Flask, jsonify, render_template, request

from ps5jb.config import (
    PLATFORMS,
    ConfigError,
    load_config,
    save_config,
)

from ps5jb.diagnostics import run_diagnostics
from ps5jb.firmware import assess_firmware

from ps5jb.integrity import (
    IntegrityError,
    load_manifest,
    verify_manifest,
)


APP_VERSION = "0.1.0"

PROJECT_ROOT = Path(__file__).resolve().parents[3]

INTEGRITY_MANIFEST = (
    PROJECT_ROOT / "data" / "integrity" / "manifest.json"
)


def _empty_console_profile():
    """Return an empty profile when no platform is selected."""

    return {
        "model": None,
        "model_number": None,
        "ip_address": None,
        "firmware": None,
    }


def _profile_is_configured(profile):
    """Return whether a profile contains any configured details."""

    return bool(
        profile
        and any(
            profile.get(key)
            for key in (
                "model",
                "model_number",
                "ip_address",
                "firmware",
            )
        )
    )


def create_app(test_config=None):
    """Create and configure the Flask application."""

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
        static_url_path="/static",
    )

    app.config.update(TESTING=False)

    if test_config:
        app.config.update(test_config)

    @app.get("/")
    def dashboard():
        return render_template(
            "index.html",
            app_version=APP_VERSION,
        )

    # ---------------------------------------------------------
    # APPLICATION STATUS
    # ---------------------------------------------------------

    @app.get("/api/status")
    def api_status():
        try:
            config = load_config()

        except ConfigError as exc:
            return jsonify({"error": str(exc)}), 500

        selected_platform = config["selected_platform"]

        selected_console = (
            config["consoles"].get(selected_platform)
            if selected_platform
            else None
        )

        console_compatibility = (
            selected_console
            if selected_console is not None
            else _empty_console_profile()
        )

        return jsonify({
            "application": "PS5JB",
            "version": APP_VERSION,
            "selected_platform": selected_platform,
            "console_configured": _profile_is_configured(
                selected_console
            ),
            "console": console_compatibility,
            "consoles": config["consoles"],
            "unassigned_console": config["unassigned_console"],
            "preferences": config["preferences"],
        })

    # ---------------------------------------------------------
    # LOCAL PLATFORM SELECTION
    # ---------------------------------------------------------

    @app.post("/api/console/select")
    def api_select_console():
        """
        Select PS4 or PS5 as the active dashboard profile.

        This changes only the local PS5JB configuration.
        It does not communicate with the console.
        """

        payload = request.get_json(silent=True)

        if not isinstance(payload, dict):
            return jsonify({
                "error": "Request body must be a JSON object."
            }), 400

        platform = payload.get("platform")

        if not isinstance(platform, str):
            return jsonify({
                "error": "Provide platform as PS4 or PS5."
            }), 400

        platform = platform.strip().upper()

        if platform not in PLATFORMS:
            return jsonify({
                "error": "Platform must be PS4 or PS5."
            }), 400

        try:
            config = load_config()
            config["selected_platform"] = platform

            save_config(config)

        except ConfigError as exc:
            return jsonify({"error": str(exc)}), 500

        except OSError as exc:
            return jsonify({
                "error": f"Could not save platform selection: {exc}"
            }), 500

        selected_console = config["consoles"][platform]

        return jsonify({
            "success": True,
            "selected_platform": platform,
            "console_configured": _profile_is_configured(
                selected_console
            ),
            "console": selected_console,
        })

    # ---------------------------------------------------------
    # SYSTEM DIAGNOSTICS
    # ---------------------------------------------------------

    @app.get("/api/diagnostics")
    def api_diagnostics():
        results = run_diagnostics()

        counts = {
            "PASS": 0,
            "WARN": 0,
            "FAIL": 0,
            "INFO": 0,
        }

        items = []

        for result in results:
            counts[result.status] += 1

            items.append({
                "name": result.name,
                "status": result.status,
                "detail": result.detail,
            })

        return jsonify({
            "results": items,
            "summary": counts,
            "healthy": counts["FAIL"] == 0,
        })

    # ---------------------------------------------------------
    # FIRMWARE RESEARCH
    # ---------------------------------------------------------

    @app.get("/api/firmware/check")
    def api_firmware_check():
        """
        Check a version against the selected platform's source.

        PS4 and PS5 are intentionally handled separately.
        No platform is assumed when none has been selected.
        """

        platform = request.args.get(
            "platform",
            "",
        ).strip().upper()

        version = request.args.get("version", "")

        if not platform:
            try:
                config = load_config()

            except ConfigError as exc:
                return jsonify({"error": str(exc)}), 500

            platform = config["selected_platform"]

            if not platform:
                return jsonify({
                    "error": (
                        "No platform is selected. "
                        "Select PS4 or PS5 before checking firmware."
                    )
                }), 409

        if platform not in PLATFORMS:
            return jsonify({
                "error": "Platform must be PS4 or PS5."
            }), 400

        if platform == "PS4":
            return jsonify({
                "available": False,
                "platform": "PS4",
                "error": (
                    "PS4 firmware research is not integrated yet. "
                    "No PS5 source has been applied to this PS4 lookup."
                ),
            }), 501

        try:
            result = assess_firmware(version)

        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        return jsonify({
            "available": True,
            "platform": "PS5",
            "input": result.input_value,
            "normalized": result.version,
            "status": result.status.value,
            "explanation": result.explanation,
            "source": result.source_name,
            "source_url": result.source_url,
            "source_checked_on": result.source_checked_on,
        })

    # ---------------------------------------------------------
    # FILE INTEGRITY
    # ---------------------------------------------------------

    @app.get("/api/integrity")
    def api_integrity():
        """
        Verify project files against the saved local baseline.

        This endpoint never creates or updates the baseline.
        """

        if not INTEGRITY_MANIFEST.is_file():
            return jsonify({
                "available": False,
                "status": "NOT_CREATED",
                "healthy": False,
                "message": (
                    "No integrity baseline exists yet. "
                    "Create one using: ps5jb integrity create"
                ),
                "manifest_path": str(INTEGRITY_MANIFEST),
                "file_count": 0,
                "summary": {
                    "MATCH": 0,
                    "CHANGED": 0,
                    "MISSING": 0,
                    "INVALID": 0,
                },
                "results": [],
            })

        try:
            manifest = load_manifest(INTEGRITY_MANIFEST)

            results = verify_manifest(
                manifest,
                PROJECT_ROOT,
            )

        except IntegrityError as exc:
            return jsonify({
                "available": False,
                "status": "ERROR",
                "healthy": False,
                "error": str(exc),
                "manifest_path": str(INTEGRITY_MANIFEST),
            }), 500

        counts = {
            "MATCH": 0,
            "CHANGED": 0,
            "MISSING": 0,
            "INVALID": 0,
        }

        for result in results:
            counts[result["status"]] += 1

        problems = (
            counts["CHANGED"]
            + counts["MISSING"]
            + counts["INVALID"]
        )

        healthy = problems == 0

        return jsonify({
            "available": True,
            "status": "MATCH" if healthy else "ISSUES_FOUND",
            "healthy": healthy,
            "created_at": manifest["created_at"],
            "manifest_path": str(INTEGRITY_MANIFEST),
            "file_count": len(results),
            "summary": counts,
            "results": [
                {
                    "path": result["path"],
                    "status": result["status"],
                    "expected_size_bytes": (
                        result["expected_size_bytes"]
                    ),
                    "actual_size_bytes": (
                        result["actual_size_bytes"]
                    ),
                }
                for result in results
            ],
        })

    return app


def run_server(port: int = 5000) -> None:
    """Run the local dashboard."""

    if not isinstance(port, int) or not 1024 <= port <= 65535:
        raise ValueError("Port must be between 1024 and 65535.")

    app = create_app()

    print("Starting PS5JB local dashboard...")
    print("Address: http://127.0.0.1:" + str(port))
    print("Network access: disabled")
    print("Debug mode: disabled")
    print("Press Ctrl+C to stop.")

    app.run(
        host="127.0.0.1",
        port=port,
        debug=False,
        use_reloader=False,
    )