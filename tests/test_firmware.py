
import unittest

from ps5jb.firmware import (
    FirmwareStatus,
    assess_firmware,
    parse_firmware_version,
    supported_versions,
)


class FirmwareTests(unittest.TestCase):

    def test_standard_version(self):
        self.assertEqual(
            parse_firmware_version("13.60"),
            "13.60",
        )

    def test_full_system_version(self):
        self.assertEqual(
            parse_firmware_version("26.05-13.60.00"),
            "13.60",
        )

    def test_single_decimal_digit(self):
        self.assertEqual(
            parse_firmware_version("13.6"),
            "13.60",
        )

    def test_documented_version(self):
        result = assess_firmware("13.60")

        self.assertEqual(
            result.status,
            FirmwareStatus.LISTED,
        )

    def test_version_not_in_source(self):
        result = assess_firmware("14.00")

        self.assertEqual(
            result.status,
            FirmwareStatus.NOT_LISTED,
        )

    def test_unlisted_does_not_mean_impossible(self):
        result = assess_firmware("14.00")

        self.assertIn(
            "does not establish",
            result.explanation,
        )

    def test_invalid_version(self):
        with self.assertRaises(ValueError):
            parse_firmware_version("banana")

    def test_empty_version(self):
        with self.assertRaises(ValueError):
            parse_firmware_version("")

    def test_supported_versions_are_ordered(self):
        versions = supported_versions()

        self.assertEqual(
            list(versions),
            sorted(
                versions,
                key=lambda v: tuple(map(int, v.split("."))),
            ),
        )


if __name__ == "__main__":
    unittest.main()
