#!/usr/bin/env python3
"""Focused tests of P6 selector activation and rollback."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("p6_release.py")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class SelectorTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.selector = self.root / "atlas-production.yaml"
        self.candidate = self.root / "atlas-production-candidate.yaml"
        self.manifest = self.root / "legacy-manifest.yaml"
        self.archive = self.root / "rollback"
        self.old = b"deployed_model_manifest: legacy-manifest.yaml\n"
        self.new = b"deployed_model_manifest: versioned-manifest.yaml\n"
        self.legacy = b"model: legacy\n"
        for path, data in ((self.selector, self.old), (self.candidate, self.new), (self.manifest, self.legacy)):
            path.write_bytes(data)
        self.selector.chmod(0o640)

    def invoke(self, command, *arguments, expected_status, expected_returncode=0):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), command, "--selector", str(self.selector), *map(str, arguments)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(expected_returncode, result.returncode, result.stderr)
        report = json.loads(result.stderr if expected_returncode else result.stdout)
        self.assertEqual(expected_status, report["status"])
        return report

    def activate(self, old=None, new=None, legacy=None, blocked=False):
        return self.invoke(
            "activate",
            "--candidate", self.candidate,
            "--legacy-manifest", self.manifest,
            "--rollback-dir", self.archive,
            "--expected-current-sha256", digest(self.old if old is None else old),
            "--expected-candidate-sha256", digest(self.new if new is None else new),
            "--expected-legacy-manifest-sha256", digest(self.legacy if legacy is None else legacy),
            expected_status="BLOCKED" if blocked else "ACTIVATED",
            expected_returncode=int(blocked),
        )

    def rollback(self, current=None, blocked=False):
        return self.invoke(
            "rollback",
            "--rollback-dir", self.archive,
            "--expected-current-sha256", digest(self.new if current is None else current),
            "--expected-rollback-sha256", digest(self.old),
            expected_status="BLOCKED" if blocked else "ROLLED_BACK",
            expected_returncode=int(blocked),
        )

    def test_round_trip_preserves_original_files_and_selector_mode(self):
        mode = stat.S_IMODE(self.selector.stat().st_mode)
        report = self.activate()
        self.assertEqual(digest(self.new), report["selector_sha256"])
        self.assertEqual(self.new, self.selector.read_bytes())
        self.assertEqual(self.old, (self.archive / "selector.yaml").read_bytes())
        self.assertEqual(self.legacy, (self.archive / "deployment_manifest.yaml").read_bytes())
        self.assertEqual(self.legacy, self.manifest.read_bytes())
        self.assertEqual(mode, stat.S_IMODE(self.selector.stat().st_mode))
        if os.name != "nt":
            self.assertEqual(0, stat.S_IMODE(self.archive.stat().st_mode) & 0o077)
            self.assertEqual(0, stat.S_IMODE((self.archive / "selector.yaml").stat().st_mode) & 0o077)
        self.invoke("verify", "--expected-sha256", digest(self.new), expected_status="VERIFIED")
        self.rollback()
        self.assertEqual(self.old, self.selector.read_bytes())
        self.assertEqual(self.new, self.candidate.read_bytes())
        self.assertEqual(mode, stat.S_IMODE(self.selector.stat().st_mode))
        self.assertTrue((self.archive / "rollback.json").is_file())
        self.assertFalse(list(self.root.glob(".atlas-production.yaml.*")))

    def test_activation_rejects_stale_selector_and_unexpected_candidate_or_manifest(self):
        for field in ("old", "new", "legacy"):
            with self.subTest(field=field):
                self.activate(**{field: b"unexpected"}, blocked=True)
                self.assertEqual(self.old, self.selector.read_bytes())
                self.assertFalse(self.archive.exists())

    def test_concurrent_writer_lock_blocks_activation(self):
        self.selector.with_name(f".{self.selector.name}.lock").mkdir()
        self.activate(blocked=True)
        self.assertEqual(self.old, self.selector.read_bytes())
        self.assertFalse(self.archive.exists())

    def test_existing_archive_cannot_be_overwritten(self):
        self.archive.mkdir()
        (self.archive / "selector.yaml").write_bytes(b"earlier backup")
        self.activate(blocked=True)
        self.assertEqual(self.old, self.selector.read_bytes())
        self.assertEqual(b"earlier backup", (self.archive / "selector.yaml").read_bytes())

    def test_rollback_rejects_selector_different_from_archived_candidate(self):
        self.activate()
        third_selector = b"newer deployment"
        self.selector.write_bytes(third_selector)
        self.rollback(current=third_selector, blocked=True)
        self.assertEqual(third_selector, self.selector.read_bytes())

    def test_rollback_rejects_corrupt_archive_or_modified_legacy_manifest(self):
        self.activate()
        self.manifest.write_bytes(b"modified legacy manifest")
        self.rollback(blocked=True)
        self.assertEqual(self.new, self.selector.read_bytes())
        self.manifest.write_bytes(self.legacy)
        (self.archive / "selector.yaml").write_bytes(b"corrupt archive")
        self.rollback(blocked=True)
        self.assertEqual(self.new, self.selector.read_bytes())

    def test_verify_rejects_unexpected_hash(self):
        self.invoke(
            "verify", "--expected-sha256", digest(self.new), expected_status="BLOCKED", expected_returncode=1
        )
        self.assertEqual(self.old, self.selector.read_bytes())


if __name__ == "__main__":
    unittest.main()
