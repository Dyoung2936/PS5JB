
"""Tests for the PS5JB file integrity module."""

import hashlib
import os
import stat
import tempfile
import unittest

from pathlib import Path

from ps5jb.integrity import (
    IntegrityError,
    calculate_sha256,
    create_manifest,
    load_manifest,
    save_manifest,
    validate_manifest,
    verify_manifest,
)


class IntegrityTests(unittest.TestCase):

    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_directory.name)

        self.sample = self.root / "sample.txt"
        self.sample.write_text("original content", encoding="utf-8")

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_calculate_sha256_returns_expected_digest(self):
        expected = hashlib.sha256(b"original content").hexdigest()

        actual = calculate_sha256(self.sample)

        self.assertEqual(actual, expected)

    def test_create_manifest_sorts_records_and_records_size(self):
        nested = self.root / "nested"
        nested.mkdir()

        (self.root / "z.txt").write_text("last", encoding="utf-8")
        (nested / "a.txt").write_text("first", encoding="utf-8")

        manifest = create_manifest(
            self.root,
            ["z.txt", "nested/a.txt"],
        )

        paths = [record["path"] for record in manifest["records"]]

        self.assertEqual(paths, ["nested/a.txt", "z.txt"])
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["records"][0]["size_bytes"], 5)
        self.assertEqual(len(manifest["records"][0]["sha256"]), 64)

    def test_create_manifest_rejects_absolute_paths(self):
        with self.assertRaises(IntegrityError):
            create_manifest(self.root, [self.sample])

    def test_create_manifest_rejects_traversal_paths(self):
        with self.assertRaises(IntegrityError):
            create_manifest(self.root, ["../outside.txt"])

    def test_create_manifest_rejects_duplicate_paths(self):
        with self.assertRaises(IntegrityError):
            create_manifest(
                self.root,
                ["sample.txt", "sample.txt"],
            )

    def test_create_manifest_rejects_symbolic_links(self):
        outside = self.root.parent / "outside-ps5jb-test.txt"
        outside.write_text("outside", encoding="utf-8")

        link = self.root / "linked.txt"

        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            outside.unlink(missing_ok=True)
            self.skipTest("Symbolic links are unavailable.")

        try:
            with self.assertRaises(IntegrityError):
                create_manifest(self.root, ["linked.txt"])
        finally:
            outside.unlink(missing_ok=True)

    def test_save_and_load_manifest_and_restrict_permissions(self):
        manifest = create_manifest(self.root, ["sample.txt"])
        destination = self.root / "integrity.json"

        saved_path = save_manifest(manifest, destination)
        loaded = load_manifest(saved_path)

        self.assertEqual(loaded, manifest)

        permissions = stat.S_IMODE(saved_path.stat().st_mode)
        self.assertEqual(permissions, 0o600)

    def test_validate_manifest_rejects_bad_digest(self):
        manifest = create_manifest(self.root, ["sample.txt"])
        manifest["records"][0]["sha256"] = "not-a-valid-hash"

        with self.assertRaises(IntegrityError):
            validate_manifest(manifest)

    def test_validate_manifest_rejects_duplicate_records(self):
        manifest = create_manifest(self.root, ["sample.txt"])
        manifest["records"].append(dict(manifest["records"][0]))

        with self.assertRaises(IntegrityError):
            validate_manifest(manifest)

    def test_verify_manifest_matches_unchanged_file(self):
        manifest = create_manifest(self.root, ["sample.txt"])

        results = verify_manifest(manifest, self.root)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["status"], "MATCH")

    def test_verify_manifest_detects_changed_file(self):
        manifest = create_manifest(self.root, ["sample.txt"])

        self.sample.write_text("modified content", encoding="utf-8")

        results = verify_manifest(manifest, self.root)

        self.assertEqual(results[0]["status"], "CHANGED")

    def test_verify_manifest_detects_missing_file(self):
        manifest = create_manifest(self.root, ["sample.txt"])

        self.sample.unlink()

        results = verify_manifest(manifest, self.root)

        self.assertEqual(results[0]["status"], "MISSING")

    def test_verify_manifest_rejects_replaced_symbolic_link(self):
        manifest = create_manifest(self.root, ["sample.txt"])

        outside = self.root.parent / "outside-ps5jb-verify.txt"
        outside.write_text("outside", encoding="utf-8")

        self.sample.unlink()

        try:
            self.sample.symlink_to(outside)
        except (OSError, NotImplementedError):
            outside.unlink(missing_ok=True)
            self.skipTest("Symbolic links are unavailable.")

        try:
            results = verify_manifest(manifest, self.root)
            self.assertEqual(results[0]["status"], "INVALID")
        finally:
            outside.unlink(missing_ok=True)

    def test_empty_manifest_has_no_verification_results(self):
        manifest = create_manifest(self.root, [])

        results = verify_manifest(manifest, self.root)

        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()
