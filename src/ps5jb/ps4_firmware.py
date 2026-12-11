"""
PS5JB - PS4 Firmware Research

Read-only, source-separated PS4 firmware research.

This module records what individual sources say. It does not
combine separate claims into a jailbreak guarantee.

Source categories:
- Official GoldHEN v2.4b18 release
- Secondary mirror of later GoldHEN changelog entries
- Community-maintained ConsoleMods exploit chart
- Unverified report of a private PS4 14.04 demonstration
"""

from dataclasses import asdict, dataclass
from enum import Enum

from ps5jb.firmware import parse_firmware_version


RESEARCH_CHECKED_ON = "2026-12-11"


GOLDHEN_RELEASE_NAME = "GoldHEN upstream release v2.4b18"

GOLDHEN_RELEASE_URL = (
    "https://github.com/GoldHEN/GoldHEN/releases/tag/2.4b18"
)

GOLDHEN_RELEASE_DATE = "2024-10-28"

GOLDHEN_UPSTREAM_VERSIONS = frozenset({
    "5.05",
    "6.71",
    "6.72",
    "9.00",
    "9.60",
    "10.00",
    "10.01",
    "10.50",
    "10.70",
    "10.71",
    "11.00",
})


GOLDHEN_CHANGELOG_NAME = (
    "GoldHEN v2.4b18.x archived changelog mirror"
)

GOLDHEN_CHANGELOG_URL = (
    "https://github.com/JTekLtd/GoldHEN_Archived/blob/main/CHANGELOG.md"
)

# These are incremental additions recorded by the changelog.
# This is not a complete compatibility matrix.
GOLDHEN_CHANGELOG_ADDITIONS = {
    "12.50": "2.4b18.7",
    "12.52": "2.4b18.7",
    "13.00": "2.4b18.9",
    "13.52": "2.4b18.11",
    "13.02": "2.4b18.12",
    "13.04": "2.4b18.12",
    "13.50": "2.4b18.12",
    "14.00": "2.4b18.13",
    "14.02": "2.4b18.14",
}


COMMUNITY_CHART_NAME = "ConsoleMods PS4 Exploit Chart"

COMMUNITY_CHART_URL = (
    "https://consolemods.org/wiki/PS4:Exploit_Chart"
)

COMMUNITY_CHART_LAST_EDITED = "2026-12-08"

# Exact firmware rows represented in the retrieved chart.
# "Charted" means the community chart has an entry for the
# firmware. It is not a guarantee of a working jailbreak.
COMMUNITY_CHART_VERSIONS = frozenset({
    "4.00",
    "4.05",
    "4.50",
    "4.55",
    "4.70",
    "4.71",
    "4.72",
    "4.73",
    "4.74",
    "5.00",
    "5.01",
    "5.03",
    "5.05",
    "5.50",
    "5.53",
    "5.55",
    "5.56",
    "6.00",
    "6.02",
    "6.20",
    "6.50",
    "6.51",
    "6.70",
    "6.71",
    "6.72",
    "7.00",
    "7.01",
    "7.02",
    "7.50",
    "7.51",
    "7.55",
    "8.00",
    "8.01",
    "8.03",
    "8.50",
    "8.52",
    "9.00",
    "9.03",
    "9.04",
    "9.50",
    "9.51",
    "9.60",
    "10.00",
    "10.01",
    "10.50",
    "10.70",
    "10.71",
    "11.00",
    "11.02",
    "11.50",
    "11.52",
    "12.00",
    "12.02",
    "12.50",
    "12.52",
    "13.00",
    "13.02",
    "13.04",
    "13.50",
    "13.52",
    "14.00",
    "14.02",
})

LATEST_CHARTED_FIRMWARE = "14.02"

NO_PUBLIC_EXPLOIT_VERSION = "14.04"


PRIVATE_DEMO_NAME = (
    "TheXpertGee report: private PS4 14.04 HEN demonstration"
)

PRIVATE_DEMO_URL = "https://www.youtube.com/watch?v=63yM8YtPLFE"

PRIVATE_DEMO_REPORTED_ON = "2026-12-11"


class EvidenceStatus(str, Enum):
    """Status labels used for individual research sources."""

    LISTED_IN_SOURCE = "listed_in_source"
    NOT_LISTED_IN_SOURCE = "not_listed_in_source"

    SUPPORT_ADDITION_RECORDED = "support_addition_recorded"
    NOT_MENTIONED_IN_CHANGELOG = "not_mentioned_in_changelog"

    LISTED_IN_COMMUNITY_CHART = "listed_in_community_chart"
    NO_PUBLIC_EXPLOIT_LISTED = "no_public_exploit_listed"

    REPORTED_PRIVATE_DEMO = "reported_private_demo"


@dataclass(frozen=True)
class SourceEvidence:
    """One source-specific assessment."""

    source_id: str
    source_name: str
    status: EvidenceStatus
    confidence: str
    source_url: str
    source_date: str | None
    source_checked_on: str
    explanation: str

    def to_dict(self) -> dict:
        """Convert the source assessment into JSON-compatible data."""

        result = asdict(self)
        result["status"] = self.status.value
        return result


@dataclass(frozen=True)
class PS4FirmwareAssessment:
    """Combined PS4 assessment with independent source results."""

    input_value: str
    version: str
    assessments: tuple[SourceEvidence, ...]
    notes: tuple[str, ...]

    def to_dict(self) -> dict:
        """Convert the complete assessment into JSON-compatible data."""

        return {
            "available": True,
            "platform": "PS4",
            "input": self.input_value,
            "normalized": self.version,
            "assessments": [
                item.to_dict()
                for item in self.assessments
            ],
            "notes": list(self.notes),
        }


def _sort_key(version: str) -> tuple[int, int]:
    """Return a numeric sort key for a normalized version."""

    major, minor = version.split(".")
    return int(major), int(minor)


def goldhen_upstream_versions() -> tuple[str, ...]:
    """Return the official v2.4b18 release list in numeric order."""

    return tuple(
        sorted(
            GOLDHEN_UPSTREAM_VERSIONS,
            key=_sort_key,
        )
    )


def community_chart_versions() -> tuple[str, ...]:
    """Return exact chart entries in numeric order."""

    return tuple(
        sorted(
            COMMUNITY_CHART_VERSIONS,
            key=_sort_key,
        )
    )


def changelog_additions() -> tuple[tuple[str, str], ...]:
    """Return incremental changelog additions in numeric order."""

    return tuple(
        sorted(
            GOLDHEN_CHANGELOG_ADDITIONS.items(),
            key=lambda item: _sort_key(item[0]),
        )
    )


def _assess_goldhen_release(version: str) -> SourceEvidence:
    """Assess against the official v2.4b18 release's own list."""

    if version in GOLDHEN_UPSTREAM_VERSIONS:
        status = EvidenceStatus.LISTED_IN_SOURCE

        explanation = (
            f"Firmware {version} appears in the Supported Firmware "
            f"section of the official GoldHEN v2.4b18 release."
        )

    else:
        status = EvidenceStatus.NOT_LISTED_IN_SOURCE

        explanation = (
            f"Firmware {version} does not appear in the Supported "
            "Firmware section of this specific release. This does "
            "not rule out later versions, other releases, or other "
            "PS4 research."
        )

    return SourceEvidence(
        source_id="goldhen_v2_4b18",
        source_name=GOLDHEN_RELEASE_NAME,
        status=status,
        confidence="official upstream release record",
        source_url=GOLDHEN_RELEASE_URL,
        source_date=GOLDHEN_RELEASE_DATE,
        source_checked_on=RESEARCH_CHECKED_ON,
        explanation=explanation,
    )


def _assess_goldhen_changelog(version: str) -> SourceEvidence:
    """
    Check whether the secondary changelog records an addition
    for this exact version.

    Absence from an incremental changelog is not a compatibility
    conclusion.
    """

    release = GOLDHEN_CHANGELOG_ADDITIONS.get(version)

    if release:
        status = EvidenceStatus.SUPPORT_ADDITION_RECORDED

        explanation = (
            f"The archived changelog records a support addition "
            f"for firmware {version} in GoldHEN {release}. "
            "This is a secondary changelog mirror, not the official "
            "v2.4b18 release page."
        )

    else:
        status = EvidenceStatus.NOT_MENTIONED_IN_CHANGELOG

        explanation = (
            f"The retrieved incremental changelog does not record "
            f"a specific support addition for {version}. This is "
            "not evidence that the firmware is unsupported."
        )

    return SourceEvidence(
        source_id="goldhen_incremental_changelog",
        source_name=GOLDHEN_CHANGELOG_NAME,
        status=status,
        confidence="secondary archived changelog mirror",
        source_url=GOLDHEN_CHANGELOG_URL,
        source_date=None,
        source_checked_on=RESEARCH_CHECKED_ON,
        explanation=explanation,
    )


def _assess_community_chart(version: str) -> SourceEvidence:
    """Assess against the retrieved ConsoleMods community chart."""

    if version == NO_PUBLIC_EXPLOIT_VERSION:
        status = EvidenceStatus.NO_PUBLIC_EXPLOIT_LISTED

        explanation = (
            "The ConsoleMods chart states that no public userland "
            "or kernel exploit is listed for PS4 firmware 14.04. "
            "The chart was last edited on 2026-12-08. This describes "
            "the chart's public-source status, not private research."
        )

    elif version in COMMUNITY_CHART_VERSIONS:
        status = EvidenceStatus.LISTED_IN_COMMUNITY_CHART

        explanation = (
            f"Firmware {version} has an entry in the ConsoleMods "
            "community exploit chart. The chart is a community "
            "reference, not an upstream GoldHEN compatibility "
            "guarantee or a promise of successful operation."
        )

    else:
        status = EvidenceStatus.NOT_LISTED_IN_SOURCE

        explanation = (
            f"Firmware {version} is not an exact version entry in "
            "the retrieved ConsoleMods chart data. This does not "
            "establish that no research exists."
        )

    return SourceEvidence(
        source_id="consolemods_exploit_chart",
        source_name=COMMUNITY_CHART_NAME,
        status=status,
        confidence="community-maintained reference",
        source_url=COMMUNITY_CHART_URL,
        source_date=COMMUNITY_CHART_LAST_EDITED,
        source_checked_on=RESEARCH_CHECKED_ON,
        explanation=explanation,
    )


def _private_demo_evidence(
    version: str,
) -> SourceEvidence | None:
    """Return the 14.04 private-demo report when relevant."""

    if version != NO_PUBLIC_EXPLOIT_VERSION:
        return None

    return SourceEvidence(
        source_id="private_1404_demo_report",
        source_name=PRIVATE_DEMO_NAME,
        status=EvidenceStatus.REPORTED_PRIVATE_DEMO,
        confidence="unverified media report",
        source_url=PRIVATE_DEMO_URL,
        source_date=PRIVATE_DEMO_REPORTED_ON,
        source_checked_on=RESEARCH_CHECKED_ON,
        explanation=(
            "A video published on 2026-12-11 reports a private "
            "demonstration of HEN on firmware 14.04. Its description "
            "explicitly says this does not establish a public "
            "jailbreak release. Treat this as an unverified scene "
            "report, not public compatibility."
        ),
    )


def assess_ps4_firmware(value: str) -> PS4FirmwareAssessment:
    """
    Assess one PS4 firmware version against separate research sources.

    No source is allowed to override or silently replace another.
    """

    version = parse_firmware_version(value)

    evidence = [
        _assess_goldhen_release(version),
        _assess_goldhen_changelog(version),
        _assess_community_chart(version),
    ]

    private_demo = _private_demo_evidence(version)

    if private_demo is not None:
        evidence.append(private_demo)

    notes = (
        "Each source is assessed independently. A missing entry "
        "does not mean a firmware is impossible to research.",
        "GoldHEN release compatibility, community exploit-chart "
        "coverage, and private demonstrations are different types "
        "of evidence.",
        "This is an informational lookup. It does not guarantee "
        "compatibility, stability, or a working jailbreak on a "
        "particular console.",
    )

    return PS4FirmwareAssessment(
        input_value=value,
        version=version,
        assessments=tuple(evidence),
        notes=notes,
    )