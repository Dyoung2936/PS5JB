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
    # DASHBOARD AND STATIC ASSETS
    # ---------------------------------------------------------

    def test_homepage_loads(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"PS5JB", response.data)
        self.assertIn(b"PlayStation 4", response.data)
        self.assertIn(b"PlayStation 5", response.data)
        self.assertIn(b"platform-switcher", response.data)

    def test_dashboard_stylesheet_is_served(self):
        response = self.client.get(
            "/static/css/dashboard.css"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b".platform-switcher", response.data)

    def test_dashboard_javascript_is_served(self):
        response = self.client.get(
            "/static/js/dashboard.js"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"/api/console/select", response.data)
        self.assertIn(b"showPS4FirmwareResult", response.data)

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
        self.assertIsNone(data["selected_platform"])

        self.assertIn("PS4", data["consoles"])
        self.assertIn("PS5", data["consoles"])
        self.assertIn("unassigned_console", data)

    @patch("ps5jb.web.server.load_config")
    def test_status_api_returns_selected_console(self, mock_config):
        config = default_config()

        config["selected_platform"] = "PS4"

        config["consoles"]["PS4"].update({
            "model": "Slim",
            "model_number": "CUH-2215B",
            "ip_address": "192.168.1.40",
            "firmware": "11.00",
        })

        mock_config.return_value = config

        response = self.client.get("/api/status")

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertEqual(data["selected_platform"], "PS4")
        self.assertTrue(data["console_configured"])
        self.assertEqual(
            data["console"]["model_number"],
            "CUH-2215B",
        )

    def test_console_select_api_selects_ps4(self):
        config = default_config()

        with (
            patch(
                "ps5jb.web.server.load_config",
                return_value=config,
            ),
            patch(
                "ps5jb.web.server.save_config",
            ) as mock_save,
        ):
            response = self.client.post(
                "/api/console/select",
                json={"platform": "PS4"},
            )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertTrue(data["success"])
        self.assertEqual(data["selected_platform"], "PS4")
        self.assertEqual(config["selected_platform"], "PS4")
        mock_save.assert_called_once()

    def test_console_select_api_selects_ps5(self):
        config = default_config()

        with (
            patch(
                "ps5jb.web.server.load_config",
                return_value=config,
            ),
            patch(
                "ps5jb.web.server.save_config",
            ),
        ):
            response = self.client.post(
                "/api/console/select",
                json={"platform": "PS5"},
            )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertEqual(data["selected_platform"], "PS5")

    def test_console_select_api_rejects_unknown_platform(self):
        response = self.client.post(
            "/api/console/select",
            json={"platform": "PS6"},
        )

        self.assertEqual(response.status_code, 400)

        data = response.get_json()

        self.assertIn("error", data)

    def test_console_select_api_rejects_missing_platform(self):
        response = self.client.post(
            "/api/console/select",
            json={},
        )

        self.assertEqual(response.status_code, 400)

    def test_console_select_api_rejects_non_json_body(self):
        response = self.client.post(
            "/api/console/select",
            data="not json",
            content_type="text/plain",
        )

        self.assertEqual(response.status_code, 400)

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
    # PS5 FIRMWARE API
    # ---------------------------------------------------------

    def test_firmware_api_documented_ps5_version(self):
        response = self.client.get(
            "/api/firmware/check?platform=PS5&version=13.60"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertTrue(data["available"])
        self.assertEqual(data["platform"], "PS5")
        self.assertEqual(
            data["status"],
            "listed_in_source",
        )

    def test_firmware_api_unlisted_ps5_version(self):
        response = self.client.get(
            "/api/firmware/check?platform=PS5&version=14.00"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertEqual(data["platform"], "PS5")
        self.assertEqual(
            data["status"],
            "not_listed_in_source",
        )

    def test_firmware_api_invalid_ps5_version(self):
        response = self.client.get(
            "/api/firmware/check?platform=PS5&version=banana"
        )

        self.assertEqual(response.status_code, 400)

    # ---------------------------------------------------------
    # PS4 FIRMWARE API
    # ---------------------------------------------------------

    def test_firmware_api_ps4_14_02_returns_separate_sources(self):
        response = self.client.get(
            "/api/firmware/check?platform=PS4&version=14.02"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertTrue(data["available"])
        self.assertEqual(data["platform"], "PS4")
        self.assertEqual(data["normalized"], "14.02")

        assessments = {
            item["source_id"]: item
            for item in data["assessments"]
        }

        self.assertIn("goldhen_v2_4b18", assessments)
        self.assertIn(
            "goldhen_incremental_changelog",
            assessments,
        )
        self.assertIn(
            "consolemods_exploit_chart",
            assessments,
        )

        self.assertEqual(
            assessments["goldhen_v2_4b18"]["status"],
            "not_listed_in_source",
        )

        self.assertEqual(
            assessments["goldhen_incremental_changelog"]["status"],
            "support_addition_recorded",
        )

        self.assertEqual(
            assessments["consolemods_exploit_chart"]["status"],
            "listed_in_community_chart",
        )

    def test_firmware_api_ps4_5_05_is_in_goldhen_release(self):
        response = self.client.get(
            "/api/firmware/check?platform=PS4&version=5.05"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        assessments = {
            item["source_id"]: item
            for item in data["assessments"]
        }

        self.assertEqual(
            assessments["goldhen_v2_4b18"]["status"],
            "listed_in_source",
        )

        self.assertEqual(
            assessments["consolemods_exploit_chart"]["status"],
            "listed_in_community_chart",
        )

    def test_firmware_api_ps4_14_04_separates_public_and_private_reports(self):
        response = self.client.get(
            "/api/firmware/check?platform=PS4&version=14.04"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        assessments = {
            item["source_id"]: item
            for item in data["assessments"]
        }

        self.assertEqual(
            assessments["consolemods_exploit_chart"]["status"],
            "no_public_exploit_listed",
        )

        self.assertEqual(
            assessments["private_1404_demo_report"]["status"],
            "reported_private_demo",
        )

        self.assertIn(
            "does not establish a public",
            assessments["private_1404_demo_report"]["explanation"],
        )

    def test_firmware_api_ps4_invalid_version(self):
        response = self.client.get(
            "/api/firmware/check?platform=PS4&version=banana"
        )

        self.assertEqual(response.status_code, 400)

        data = response.get_json()

        self.assertIn("error", data)

    def test_firmware_api_ps4_unknown_version_remains_unlisted(self):
        response = self.client.get(
            "/api/firmware/check?platform=PS4&version=15.00"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        assessments = {
            item["source_id"]: item
            for item in data["assessments"]
        }

        self.assertEqual(
            assessments["consolemods_exploit_chart"]["status"],
            "not_listed_in_source",
        )

    # ---------------------------------------------------------
    # PLATFORM DEFAULTING AND VALIDATION
    # ---------------------------------------------------------

    def test_firmware_api_requires_selection_when_platform_omitted(self):
        config = default_config()

        with patch(
            "ps5jb.web.server.load_config",
            return_value=config,
        ):
            response = self.client.get(
                "/api/firmware/check?version=13.60"
            )

        self.assertEqual(response.status_code, 409)

        data = response.get_json()

        self.assertIn(
            "No platform is selected",
            data["error"],
        )

    def test_firmware_api_uses_selected_platform_when_omitted(self):
        config = default_config()
        config["selected_platform"] = "PS4"

        with patch(
            "ps5jb.web.server.load_config",
            return_value=config,
        ):
            response = self.client.get(
                "/api/firmware/check?version=14.02"
            )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertEqual(data["platform"], "PS4")
        self.assertEqual(data["normalized"], "14.02")

    def test_firmware_api_uses_selected_ps5_when_omitted(self):
        config = default_config()
        config["selected_platform"] = "PS5"

        with patch(
            "ps5jb.web.server.load_config",
            return_value=config,
        ):
            response = self.client.get(
                "/api/firmware/check?version=13.60"
            )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertEqual(data["platform"], "PS5")
        self.assertEqual(
            data["status"],
            "listed_in_source",
        )

    def test_firmware_api_rejects_unknown_platform(self):
        response = self.client.get(
            "/api/firmware/check?platform=PS6&version=13.60"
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

        # Change expected size in the temporary manifest.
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