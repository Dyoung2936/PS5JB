
"""
PS5JB - Local Web Dashboard Server

Provides read-only dashboard and research APIs.
The server listens on localhost only.
"""

from flask import Flask, jsonify, render_template, request

from ps5jb.config import ConfigError, load_config
from ps5jb.diagnostics import run_diagnostics
from ps5jb.firmware import assess_firmware


APP_VERSION = "0.1.0"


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
