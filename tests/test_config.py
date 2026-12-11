import json
import tempfile
import unittest

from pathlib import Path

from ps5jb.config import (
    CONFIG_VERSION,
    ConfigError,
    default_config,
    load_config,
    save_config,
)


class ConfigTests(unittest.TestCase):

    def test_default_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"

            result = load_config(path)

            self.assertEqual(result, default_config())
            self.assertFalse(path.exists())

    def test_default_has_separate_platform_profiles(self):
        config = default_config()

        self.assertIn("PS4", config["consoles"])
        self.assertIn("PS5", config["consoles"])
        self.assertIsNone(config["selected_platform"])

        self.assertEqual(
            config["consoles"]["PS4"],
            config["consoles"]["PS5"],
        )

    def test_save_and_load_both_platform_profiles(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"

            config = default_config()

            config["selected_platform"] = "PS5"

            config["consoles"]["PS4"].update({
                "model": "Slim",
                "model_number": "CUH-2215B",
                "ip_address": "192.168.1.40",
                "firmware": "11.00",
            })

            config["consoles"]["PS5"].update({
                "model": "Original",
                "model_number": "CFI-1215A",
                "ip_address": "192.168.1.50",
                "firmware": "13.60",
            })

            save_config(config, path)
            result = load_config(path)

            self.assertEqual(
                result["selected_platform"],
                "PS5",
            )

            self.assertEqual(
                result["consoles"]["PS4"]["ip_address"],
                "192.168.1.40",
            )

            self.assertEqual(
                result["consoles"]["PS5"]["firmware"],
                "13.60",
            )

    def test_version_one_configuration_migrates_without_guessing_platform(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"

            old_config = {
                "schema_version": 1,
                "console": {
                    "ip_address": "192.168.1.50",
                    "firmware": "13.60",
                },
                "preferences": {
                    "theme": "dark",
                    "confirm_actions": True,
                },
            }

            path.write_text(
                json.dumps(old_config),
                encoding="utf-8",
            )

            result = load_config(path)

            self.assertEqual(
                result["schema_version"],
                CONFIG_VERSION,
            )

            self.assertIsNone(result["selected_platform"])

            self.assertEqual(
                result["unassigned_console"]["ip_address"],
                "192.168.1.50",
            )

            self.assertEqual(
                result["unassigned_console"]["firmware"],
                "13.60",
            )

            self.assertIsNone(
                result["consoles"]["PS4"]["ip_address"]
            )

            self.assertIsNone(
                result["consoles"]["PS5"]["ip_address"]
            )

            self.assertEqual(
                result["preferences"]["theme"],
                "dark",
            )

    def test_save_migrated_configuration_writes_new_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"

            old_config = {
                "schema_version": 1,
                "console": {
                    "ip_address": "192.168.1.60",
                    "firmware": "10.00",
                },
                "preferences": {},
            }

            path.write_text(
                json.dumps(old_config),
                encoding="utf-8",
            )

            migrated = load_config(path)
            save_config(migrated, path)

            saved = json.loads(
                path.read_text(encoding="utf-8")
            )

            self.assertEqual(
                saved["schema_version"],
                CONFIG_VERSION,
            )

            self.assertIn("consoles", saved)
            self.assertIn("unassigned_console", saved)
            self.assertNotIn("console", saved)

    def test_invalid_ip_address(self):
        config = default_config()

        config["consoles"]["PS4"]["ip_address"] = "not-an-ip"

        with self.assertRaises(ConfigError):
            save_config(
                config,
                "/tmp/invalid-ps5jb-config.json",
            )

    def test_invalid_theme(self):
        config = default_config()
        config["preferences"]["theme"] = "neon"

        with self.assertRaises(ConfigError):
            save_config(
                config,
                "/tmp/invalid-ps5jb-theme.json",
            )

    def test_invalid_schema_version(self):
        config = default_config()
        config["schema_version"] = 99

        with self.assertRaises(ConfigError):
            save_config(
                config,
                "/tmp/invalid-ps5jb-version.json",
            )

    def test_configuration_file_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"

            save_config(default_config(), path)

            permissions = path.stat().st_mode & 0o777

            self.assertEqual(permissions, 0o600)

    def test_confirm_actions_must_be_boolean(self):
        config = default_config()
        config["preferences"]["confirm_actions"] = "yes"

        with self.assertRaises(ConfigError):
            save_config(
                config,
                "/tmp/invalid-ps5jb-confirm.json",
            )

    def test_invalid_selected_platform(self):
        config = default_config()
        config["selected_platform"] = "PS6"

        with self.assertRaises(ConfigError):
            save_config(
                config,
                "/tmp/invalid-ps5jb-platform.json",
            )

    def test_ps4_rejects_ps5_model_number(self):
        config = default_config()

        config["consoles"]["PS4"]["model_number"] = "CFI-1215A"

        with self.assertRaises(ConfigError):
            save_config(
                config,
                "/tmp/invalid-ps5jb-ps4-model.json",
            )

    def test_ps5_rejects_ps4_model_number(self):
        config = default_config()

        config["consoles"]["PS5"]["model_number"] = "CUH-2215B"

        with self.assertRaises(ConfigError):
            save_config(
                config,
                "/tmp/invalid-ps5jb-ps5-model.json",
            )

    def test_invalid_console_model(self):
        config = default_config()

        config["consoles"]["PS5"]["model"] = "Portable"

        with self.assertRaises(ConfigError):
            save_config(
                config,
                "/tmp/invalid-ps5jb-model.json",
            )

    def test_unknown_platform_profile_is_rejected(self):
        config = default_config()
        config["consoles"]["PS6"] = {}

        with self.assertRaises(ConfigError):
            save_config(
                config,
                "/tmp/invalid-ps5jb-profile.json",
            )


if __name__ == "__main__":
    unittest.main()