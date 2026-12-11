
"""Tests for the PS5JB Flask web application."""

import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from ps5jb.config import default_config
from ps5jb.integrity import create_manifest, save_manifest
from ps5jb.web.server import PROJECT_ROOT, create_app


class WebTests(unittest.TestCase):

    def setUp(self):
        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()

        self.temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_directory.cleanup)

        self.manifest_path = (
            Path(self.temp_directory.name) / "manifest.json"
        )

        self.manifest_patch = patch(
            "ps5jb.web.server.INTEGRITY_MANIFEST",
            self.manifest_path,
        )
        self.manifest_patch.start()
        self.addCleanup(self.manifest_patch.stop)

    def create_test_manifest(self):
        """Create a temporary baseline containing the project README."""

        manifest = create_manifest(
            PROJECT_ROOT,
            ["README.md"],
        )

        save_manifest(
            manifest,
            self.manifest_path,
        )

        return manifest

    # ---------------------------------------------------------
    # DASHBOARD
    # ---------------------------------------------------------

    def test_homepage_loads(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"PS5JB", response.data)

    # ---------------------------------------------------------
    # CONFIGURATION API
    # ---------------------------------------------------------

    @patch(
        "ps5jb.web.server.load_config",
        return_value=default_config(),
    )
    def test_status_api(self, mock_config):
        response = self.client.get("/api/status")

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertEqual(data["application"], "PS5JB")
        self.assertFalse(data["console_configured"])

    # ---------------------------------------------------------
    # DIAGNOSTICS API
    # ---------------------------------------------------------

    def test_diagnostics_api(self):
        response = self.client.get("/api/diagnostics")

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertIn("results", data)
        self.assertIn("summary", data)
        self.assertTrue(data["healthy"])

    # ---------------------------------------------------------
    # FIRMWARE API
    # ---------------------------------------------------------

    def test_firmware_api_documented_version(self):
        response = self.client.get(
            "/api/firmware/check?version=13.60"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertEqual(
            data["status"],
            "listed_in_source",
        )

    def test_firmware_api_unlisted_version(self):
        response = self.client.get(
            "/api/firmware/check?version=14.00"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertEqual(
            data["status"],
            "not_listed_in_source",
        )

    def test_firmware_api_invalid_version(self):
        response = self.client.get(
            "/api/firmware/check?version=banana"
        )

        self.assertEqual(response.status_code, 400)

    # ---------------------------------------------------------
    # INTEGRITY API
    # ---------------------------------------------------------

    def test_integrity_api_healthy_baseline(self):
        manifest = self.create_test_manifest()

        response = self.client.get("/api/integrity")

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertTrue(data["available"])
        self.assertTrue(data["healthy"])
        self.assertEqual(data["status"], "MATCH")
        self.assertEqual(data["file_count"], 1)
        self.assertEqual(data["summary"]["MATCH"], 1)
        self.assertEqual(data["summary"]["CHANGED"], 0)
        self.assertEqual(data["results"][0]["path"], "README.md")
        self.assertEqual(
            data["created_at"],
            manifest["created_at"],
        )

    def test_integrity_api_detects_changed_file(self):
        manifest = self.create_test_manifest()

        # Change the expected size in the temporary manifest.
        # This simulates a difference without modifying README.md.
        manifest["records"][0]["size_bytes"] += 1

        save_manifest(
            manifest,
            self.manifest_path,
        )

        response = self.client.get("/api/integrity")

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertTrue(data["available"])
        self.assertFalse(data["healthy"])
        self.assertEqual(data["status"], "ISSUES_FOUND")
        self.assertEqual(data["summary"]["MATCH"], 0)
        self.assertEqual(data["summary"]["CHANGED"], 1)
        self.assertEqual(
            data["results"][0]["status"],
            "CHANGED",
        )

    def test_integrity_api_missing_manifest(self):
        response = self.client.get("/api/integrity")

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertFalse(data["available"])
        self.assertFalse(data["healthy"])
        self.assertEqual(data["status"], "NOT_CREATED")
        self.assertEqual(data["file_count"], 0)
        self.assertIn("message", data)

    def test_integrity_api_invalid_manifest(self):
        self.manifest_path.write_text(
            '{"schema_version": 999, "records": []}',
            encoding="utf-8",
        )

        response = self.client.get("/api/integrity")

        self.assertEqual(response.status_code, 500)

        data = response.get_json()

        self.assertFalse(data["available"])
        self.assertFalse(data["healthy"])
        self.assertEqual(data["status"], "ERROR")
        self.assertIn("error", data)


if __name__ == "__main__":
    unittest.main()
