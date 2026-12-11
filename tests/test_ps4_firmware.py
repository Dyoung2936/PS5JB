"""Tests for source-separated PS4 firmware research."""

import unittest

from ps5jb.ps4_firmware import (
    EvidenceStatus,
    assess_ps4_firmware,
    changelog_additions,
    community_chart_versions,
    goldhen_upstream_versions,
)


class PS4FirmwareTests(unittest.TestCase):

    def source(self, assessment, source_id):
        for item in assessment.assessments:
            if item.source_id == source_id:
                return item

        self.fail(f"Source assessment not found: {source_id}")

    def test_official_goldhen_version_is_listed(self):
        result = assess_ps4_firmware("5.05")

        evidence = self.source(
            result,
            "goldhen_v2_4b18",
        )

        self.assertEqual(
            evidence.status,
            EvidenceStatus.LISTED_IN_SOURCE,
        )

    def test_goldhen_list_does_not_include_14_02(self):
        result = assess_ps4_firmware("14.02")

        evidence = self.source(
            result,
            "goldhen_v2_4b18",
        )

        self.assertEqual(
            evidence.status,
            EvidenceStatus.NOT_LISTED_IN_SOURCE,
        )

    def test_secondary_changelog_records_14_02_addition(self):
        result = assess_ps4_firmware("14.02")

        evidence = self.source(
            result,
            "goldhen_incremental_changelog",
        )

        self.assertEqual(
            evidence.status,
            EvidenceStatus.SUPPORT_ADDITION_RECORDED,
        )

        self.assertIn("2.4b18.14", evidence.explanation)
        self.assertIn("secondary", evidence.confidence)

    def test_changelog_absence_is_not_a_negative_compatibility_claim(self):
        result = assess_ps4_firmware("11.00")

        evidence = self.source(
            result,
            "goldhen_incremental_changelog",
        )

        self.assertEqual(
            evidence.status,
            EvidenceStatus.NOT_MENTIONED_IN_CHANGELOG,
        )

        self.assertIn(
            "not evidence",
            evidence.explanation,
        )

    def test_14_02_is_in_community_chart(self):
        result = assess_ps4_firmware("14.02")

        evidence = self.source(
            result,
            "consolemods_exploit_chart",
        )

        self.assertEqual(
            evidence.status,
            EvidenceStatus.LISTED_IN_COMMUNITY_CHART,
        )

    def test_14_04_has_no_public_exploit_listed_in_chart(self):
        result = assess_ps4_firmware("14.04")

        evidence = self.source(
            result,
            "consolemods_exploit_chart",
        )

        self.assertEqual(
            evidence.status,
            EvidenceStatus.NO_PUBLIC_EXPLOIT_LISTED,
        )

    def test_14_04_private_demo_is_separate_evidence(self):
        result = assess_ps4_firmware("14.04")

        evidence = self.source(
            result,
            "private_1404_demo_report",
        )

        self.assertEqual(
            evidence.status,
            EvidenceStatus.REPORTED_PRIVATE_DEMO,
        )

        self.assertIn(
            "does not establish a public",
            evidence.explanation,
        )

    def test_private_demo_record_is_not_added_to_other_versions(self):
        result = assess_ps4_firmware("14.02")

        source_ids = {
            item.source_id
            for item in result.assessments
        }

        self.assertNotIn(
            "private_1404_demo_report",
            source_ids,
        )

    def test_unknown_version_is_not_called_impossible(self):
        result = assess_ps4_firmware("15.00")

        chart = self.source(
            result,
            "consolemods_exploit_chart",
        )

        self.assertEqual(
            chart.status,
            EvidenceStatus.NOT_LISTED_IN_SOURCE,
        )

        self.assertIn(
            "does not establish",
            chart.explanation,
        )

    def test_full_system_version_is_normalized(self):
        result = assess_ps4_firmware("26.05-14.02.00")

        self.assertEqual(result.version, "14.02")

    def test_single_decimal_digit_is_normalized(self):
        result = assess_ps4_firmware("9.6")

        self.assertEqual(result.version, "9.60")

    def test_invalid_firmware_is_rejected(self):
        with self.assertRaises(ValueError):
            assess_ps4_firmware("banana")

    def test_empty_firmware_is_rejected(self):
        with self.assertRaises(ValueError):
            assess_ps4_firmware("")

    def test_result_converts_to_json_compatible_dictionary(self):
        result = assess_ps4_firmware("14.04")
        data = result.to_dict()

        self.assertEqual(data["platform"], "PS4")
        self.assertEqual(data["normalized"], "14.04")
        self.assertTrue(data["available"])
        self.assertEqual(len(data["assessments"]), 4)

        for item in data["assessments"]:
            self.assertIsInstance(item["status"], str)

    def test_goldhen_upstream_versions_are_sorted(self):
        versions = goldhen_upstream_versions()

        self.assertEqual(
            list(versions),
            sorted(
                versions,
                key=lambda value: tuple(
                    map(int, value.split("."))
                ),
            ),
        )

    def test_community_chart_versions_are_sorted(self):
        versions = community_chart_versions()

        self.assertEqual(
            list(versions),
            sorted(
                versions,
                key=lambda value: tuple(
                    map(int, value.split("."))
                ),
            ),
        )

    def test_changelog_additions_are_sorted(self):
        additions = changelog_additions()
        versions = [item[0] for item in additions]

        self.assertEqual(
            versions,
            sorted(
                versions,
                key=lambda value: tuple(
                    map(int, value.split("."))
                ),
            ),
        )


if __name__ == "__main__":
    unittest.main()