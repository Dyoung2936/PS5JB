
"""
PS5JB - Local Web Dashboard Server

Provides read-only dashboard, firmware research,
system diagnostics, and file integrity APIs.

The server listens on localhost only.
"""

from pathlib import Path

from flask import Flask, jsonify, render_template, request

from ps5jb.config import ConfigError, load_config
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

        console = config["console"]

        return jsonify({
            "application": "PS5JB",
            "version": APP_VERSION,
            "console_configured": bool(
                console["ip_address"] or console["firmware"]
            ),
            "console": console,
            "preferences": config["preferences"],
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
        version = request.args.get("version", "")

        try:
            result = assess_firmware(version)

        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        return jsonify({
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
