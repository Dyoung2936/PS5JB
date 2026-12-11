
import tempfile
import unittest

from pathlib import Path

from ps5jb.config import (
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

    def test_save_and_load_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"

            config = default_config()
            config["console"]["ip_address"] = "192.168.1.50"
            config["console"]["firmware"] = "13.60"

            save_config(config, path)
            result = load_config(path)

            self.assertEqual(
                result["console"]["ip_address"],
                "192.168.1.50",
            )
            self.assertEqual(
                result["console"]["firmware"],
                "13.60",
            )

    def test_invalid_ip_address(self):
        config = default_config()
        config["console"]["ip_address"] = "not-an-ip"

        with self.assertRaises(ConfigError):
            save_config(config, "/tmp/invalid-ps5jb-config.json")

    def test_invalid_theme(self):
        config = default_config()
        config["preferences"]["theme"] = "neon"

        with self.assertRaises(ConfigError):
            save_config(config, "/tmp/invalid-ps5jb-theme.json")

    def test_invalid_schema_version(self):
        config = default_config()
        config["schema_version"] = 99

        with self.assertRaises(ConfigError):
            save_config(config, "/tmp/invalid-ps5jb-version.json")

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
            save_config(config, "/tmp/invalid-ps5jb-confirm.json")


if __name__ == "__main__":
    unittest.main()
