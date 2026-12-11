
"""Read-only SHA-256 integrity records for local research files."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile

from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Iterable


INTEGRITY_SCHEMA_VERSION = 1
HASH_CHUNK_SIZE = 1024 * 1024
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class IntegrityError(Exception):
    """Raised when an integrity manifest or file cannot be processed."""


def _utc_timestamp() -> str:
    """Return the current UTC time in ISO 8601 format."""

    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def _resolve_root(root: str | Path) -> Path:
    """Resolve and validate the integrity-check root directory."""

    try:
        resolved = Path(root).resolve(strict=True)
    except OSError as exc:
        raise IntegrityError(f"Root directory cannot be accessed: {exc}") from exc

    if not resolved.is_dir():
        raise IntegrityError("Integrity root must be a directory.")

    return resolved


def _validate_relative_path(value: str | Path) -> PurePosixPath:
    """Reject absolute paths and paths that escape the selected root."""

    raw = os.fspath(value)

    if not isinstance(raw, str) or not raw.strip():
        raise IntegrityError("A non-empty relative file path is required.")

    normalized = raw.replace("\\", "/")

    if normalized.startswith("/") or re.match(r"^[A-Za-z]:/", normalized):
        raise IntegrityError("Absolute paths are not allowed.")

    relative = PurePosixPath(normalized)

    if any(part in ("", ".", "..") for part in normalized.split("/")):
        raise IntegrityError("Invalid relative file path.")

    if relative.is_absolute():
        raise IntegrityError("Absolute paths are not allowed.")

    return relative


def _resolve_file(root: Path, relative_path: str | Path) -> Path:
    """Resolve a regular file without following symbolic links."""

    relative = _validate_relative_path(relative_path)
    current = root

    for part in relative.parts:
        current = current / part

        if current.is_symlink():
            raise IntegrityError(
                f"Symbolic links are not accepted: {relative.as_posix()}"
            )

    try:
        resolved = current.resolve(strict=True)
        resolved.relative_to(root)
    except FileNotFoundError:
        raise
    except (OSError, ValueError) as exc:
        raise IntegrityError(
            f"File path is invalid or outside the root: {relative.as_posix()}"
        ) from exc

    if not resolved.is_file():
        raise IntegrityError(
            f"Path is not a regular file: {relative.as_posix()}"
        )

    return resolved


def calculate_sha256(path: str | Path) -> str:
    """Calculate a file's SHA-256 digest without loading it all into memory."""

    file_path = Path(path)

    digest = hashlib.sha256()

    try:
        with file_path.open("rb") as file:
            while chunk := file.read(HASH_CHUNK_SIZE):
                digest.update(chunk)
    except OSError as exc:
        raise IntegrityError(
            f"Could not read file {file_path}: {exc}"
        ) from exc

    return digest.hexdigest()


def create_manifest(
    root: str | Path,
    files: Iterable[str | Path],
) -> dict:
    """
    Create an integrity manifest for explicitly selected files.

    File paths in the manifest are relative to root. No files are modified.
    """

    resolved_root = _resolve_root(root)

    records = []
    seen_paths = set()

    for supplied_path in files:
        relative = _validate_relative_path(supplied_path)
        relative_name = relative.as_posix()

        if relative_name in seen_paths:
            raise IntegrityError(
                f"Duplicate file path: {relative_name}"
            )

        seen_paths.add(relative_name)

        file_path = _resolve_file(resolved_root, relative)
        records.append(
            {
                "path": relative_name,
                "size_bytes": file_path.stat().st_size,
                "sha256": calculate_sha256(file_path),
            }
        )

    records.sort(key=lambda item: item["path"])

    return {
        "schema_version": INTEGRITY_SCHEMA_VERSION,
        "created_at": _utc_timestamp(),
        "records": records,
    }


def validate_manifest(manifest: dict) -> None:
    """Validate the structure and contents of an integrity manifest."""

    if not isinstance(manifest, dict):
        raise IntegrityError("Manifest must be a JSON object.")

    if manifest.get("schema_version") != INTEGRITY_SCHEMA_VERSION:
        raise IntegrityError("Unsupported integrity manifest version.")

    if not isinstance(manifest.get("created_at"), str):
        raise IntegrityError("Manifest creation timestamp is missing.")

    records = manifest.get("records")

    if not isinstance(records, list):
        raise IntegrityError("Manifest records must be a list.")

    seen_paths = set()

    for record in records:
        if not isinstance(record, dict):
            raise IntegrityError("Invalid integrity record.")

        relative = _validate_relative_path(record.get("path", ""))
        relative_name = relative.as_posix()

        if relative_name in seen_paths:
            raise IntegrityError(
                f"Duplicate manifest entry: {relative_name}"
            )

        seen_paths.add(relative_name)

        size = record.get("size_bytes")
        digest = record.get("sha256")

        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise IntegrityError(
                f"Invalid file size for {relative_name}."
            )

        if not isinstance(digest, str) or not SHA256_PATTERN.fullmatch(digest):
            raise IntegrityError(
                f"Invalid SHA-256 digest for {relative_name}."
            )


def save_manifest(
    manifest: dict,
    destination: str | Path,
) -> Path:
    """Save a validated manifest using an atomic replacement."""

    validate_manifest(manifest)

    target = Path(destination)
    parent = target.parent

    try:
        parent.mkdir(parents=True, exist_ok=True)

        temporary_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                prefix=f".{target.name}.",
                suffix=".tmp",
                dir=parent,
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                os.chmod(temporary_path, 0o600)

                json.dump(
                    manifest,
                    temporary,
                    indent=2,
                    sort_keys=True,
                )
                temporary.write("\n")
                temporary.flush()
                os.fsync(temporary.fileno())

            os.replace(temporary_path, target)
            os.chmod(target, 0o600)

        except Exception:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise

    except OSError as exc:
        raise IntegrityError(
            f"Could not save integrity manifest: {exc}"
        ) from exc

    return target


def load_manifest(source: str | Path) -> dict:
    """Load and validate an integrity manifest from disk."""

    manifest_path = Path(source)

    try:
        with manifest_path.open("r", encoding="utf-8") as file:
            manifest = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise IntegrityError(
            f"Could not load integrity manifest: {exc}"
        ) from exc

    validate_manifest(manifest)

    return manifest


def verify_manifest(
    manifest: dict,
    root: str | Path,
) -> list[dict]:
    """
    Compare recorded file sizes and SHA-256 digests with current files.

    Possible statuses:
      MATCH   - size and digest match.
      CHANGED - the file exists but differs from its recorded version.
      MISSING - the file no longer exists.
      INVALID - the path cannot safely be checked.
    """

    validate_manifest(manifest)
    resolved_root = _resolve_root(root)

    results = []

    for record in manifest["records"]:
        relative_name = record["path"]

        result = {
            "path": relative_name,
            "status": None,
            "expected_size_bytes": record["size_bytes"],
            "actual_size_bytes": None,
            "expected_sha256": record["sha256"],
            "actual_sha256": None,
        }

        try:
            file_path = _resolve_file(resolved_root, relative_name)

            actual_size = file_path.stat().st_size
            actual_digest = calculate_sha256(file_path)

            result["actual_size_bytes"] = actual_size
            result["actual_sha256"] = actual_digest

            result["status"] = (
                "MATCH"
                if (
                    actual_size == record["size_bytes"]
                    and actual_digest == record["sha256"]
                )
                else "CHANGED"
            )

        except FileNotFoundError:
            result["status"] = "MISSING"

        except IntegrityError:
            result["status"] = "INVALID"

        results.append(result)

    return results
