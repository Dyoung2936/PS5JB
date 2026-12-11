
"""
PS5JB - Firmware Research Module

Parses PS5 firmware version strings and checks whether a version
is explicitly listed in the selected public research source.

Important:
Not being listed in one source does NOT prove that a firmware
has no available research or compatibility information.
"""

from dataclasses import dataclass
from enum import Enum
import re


SOURCE_NAME = "Relapse-Exploit (ntfargo)"
SOURCE_URL = (
    "https://github.com/ntfargo/Relapse-Exploit/blob/main/src/firmware.js"
)
SOURCE_CHECKED_ON = "2026-12-11"


# Exact firmware versions listed in the upstream firmware.js file.
DOCUMENTED_VERSIONS = frozenset({
    "7.00", "7.01", "7.20", "7.40", "7.60", "7.61",
    "8.00", "8.20", "8.40", "8.60",
    "9.00", "9.20", "9.40", "9.60",
    "10.00", "10.01", "10.20", "10.40", "10.60",
    "11.00", "11.20", "11.60",
    "12.00", "12.02", "12.20", "12.40", "12.60", "12.70",
    "13.00", "13.20", "13.40", "13.42", "13.60",
})


class FirmwareStatus(str, Enum):
    LISTED = "listed_in_source"
    NOT_LISTED = "not_listed_in_source"


@dataclass(frozen=True)
class FirmwareAssessment:
    input_value: str
    version: str
    status: FirmwareStatus
    source_name: str = SOURCE_NAME
    source_url: str = SOURCE_URL
    source_checked_on: str = SOURCE_CHECKED_ON

    @property
    def explanation(self) -> str:
        if self.status == FirmwareStatus.LISTED:
            return (
                f"Firmware {self.version} is explicitly listed "
                f"in {self.source_name}."
            )

        return (
            f"Firmware {self.version} is not listed in "
            f"{self.source_name}. This does not establish that "
            "no other research or compatibility information exists."
        )


_VERSION_PATTERN = re.compile(
    r"(?<!\d)(\d{1,2})\.(\d{1,2})(?:\.\d+)?(?!\d)"
)


def parse_firmware_version(value: str) -> str:
    """
    Extract and normalize a firmware version.

    Examples:
        13.60             -> 13.60
        26.05-13.60.00    -> 13.60
        13.6              -> 13.60
    """

    if not isinstance(value, str) or not value.strip():
        raise ValueError("A firmware version must be provided.")

    matches = list(_VERSION_PATTERN.finditer(value))

    if not matches:
        raise ValueError(
            f"Could not identify a firmware version in: {value!r}"
        )

    # In full system-version strings, the firmware follows the hyphen.
    major, minor = matches[-1].groups()

    return f"{int(major)}.{minor.ljust(2, '0')}"


def assess_firmware(value: str) -> FirmwareAssessment:
    """Return a source-backed firmware assessment."""

    version = parse_firmware_version(value)

    status = (
        FirmwareStatus.LISTED
        if version in DOCUMENTED_VERSIONS
        else FirmwareStatus.NOT_LISTED
    )

    return FirmwareAssessment(
        input_value=value,
        version=version,
        status=status,
    )


def supported_versions() -> tuple[str, ...]:
    """Return documented versions in numeric order."""

    def sort_key(version: str) -> tuple[int, int]:
        major, minor = version.split(".")
        return int(major), int(minor)

    return tuple(sorted(DOCUMENTED_VERSIONS, key=sort_key))
