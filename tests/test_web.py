
import unittest
from unittest.mock import patch

from ps5jb.config import default_config
from ps5jb.web.server import create_app


class WebTests(unittest.TestCase):

    def setUp(self):
        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()

    def test_homepage_loads(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"PS5JB", response.data)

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

    def test_diagnostics_api(self):
        response = self.client.get("/api/diagnostics")

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertIn("results", data)
        self.assertIn("summary", data)
        self.assertTrue(data["healthy"])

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


if __name__ == "__main__":
    unittest.main()
