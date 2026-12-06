"""Exact ISO boundary, provenance and publication regressions for shadow issues."""

from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import p6_shadow_contract as contract
from p6_time import IssueTime, monday


class ShadowContractTests(unittest.TestCase):
    def setUp(self):
        self.issue = IssueTime("2027-W01")
        self.clock = datetime(2027, 1, 12, tzinfo=timezone.utc)
        self.patcher = patch.object(contract, "now", return_value=self.clock)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_issue_convention(self):
        self.assertEqual(contract.iso(self.issue.timestamp), "2027-01-04T00:00:00Z")
        self.assertEqual(self.issue.last_completed, "2026-W53")
        self.assertEqual(self.issue.target(1), "2027-W02")
        self.assertEqual(IssueTime("2026-W53").target(1), "2027-W01")
        self.assertEqual(IssueTime("2026-W50").target(2), "2026-W52")
        self.assertTrue(self.issue.completed("2026-W53"))
        self.assertFalse(self.issue.completed("2027-W01"))
        self.assertFalse(self.issue.completed("2027-W02"))
        for label in ("2027-W1", "2027-W00", "2027-W53"):
            with self.assertRaises(ValueError):
                monday(label)

    def test_environmental_age_and_extrapolation(self):
        self.assertEqual(self.issue.age("2026-W52"), 2)
        self.assertEqual(contract.eligible(self.issue, "2026-W52"), (1, 2))
        self.assertEqual(contract.eligible(self.issue, "2026-W51"), (1, 2))
        self.assertEqual(self.issue.extrapolation("2026-W51", 2), 5)
        for reference in ("2026-W50", "2026-W53", "2027-W01"):
            with self.assertRaises(contract.ShadowBlock):
                contract.eligible(self.issue, reference)
        with self.assertRaisesRegex(contract.ShadowBlock, "extrapolation"):
            contract.eligible(self.issue, "2026-W51", max_extrapolation=4)

    def test_receipt_timestamp_edges(self):
        last = "2027-01-03T23:59:59.999999Z"
        contract.verify_times({"available_at_utc": last, "created_at_utc": last}, self.issue)
        for invalid in ("2027-01-04T00:00:00Z", "2027-01-04T00:00:01Z"):
            receipt = {"available_at_utc": last, "created_at_utc": invalid}
            with self.assertRaises(contract.ShadowBlock):
                contract.verify_times(receipt, self.issue)
            contract.verify_times(receipt, self.issue, replay=True)
        with self.assertRaises(contract.ShadowBlock):
            contract.utc("2027-01-04T00:00:00")
        with self.assertRaises(contract.ShadowBlock):
            contract.verify_times({"available_at_utc": "2027-01-03T23:59:59Z",
                                   "created_at_utc": "2027-01-03T23:59:58Z"}, self.issue)

    def test_early_cutoff_never_uses_a_pending_week_or_later_receipt(self):
        cutoff = contract.utc("2027-01-03T20:00:00Z")
        self.assertEqual(contract.information_cutoff(self.issue, cutoff), cutoff)
        self.assertEqual(contract.information_cutoff(self.issue, self.clock), self.issue.timestamp)
        self.assertTrue(contract.completed_by(self.issue, "2026-W52", cutoff))
        self.assertFalse(contract.completed_by(self.issue, "2026-W53", cutoff))
        receipt = {"week": "2026-W52", "available_at_utc": "2027-01-03T19:00:00Z",
                   "created_at_utc": "2027-01-03T20:00:00Z"}
        with self.assertRaises(contract.ShadowBlock):
            contract.verify_times(receipt, self.issue, available_before=cutoff)
        with TemporaryDirectory() as directory:
            path = Path(directory)
            older = {**receipt, "week": "2026-W51", "created_at_utc": "2027-01-03T19:00:00Z"}
            contract.write_once(path / "timely.json", older)
            contract.write_once(path / "too-late.json", receipt)
            self.assertEqual(contract.select_environment(path, self.issue, available_before=cutoff)[1], older)
            self.assertEqual(contract.select_environment(path, self.issue)[1], receipt)
            expired = path / "cannot-register.json"
            with self.assertRaises(contract.ShadowBlock):
                contract.write_once(expired, {}, before=self.clock)
            self.assertFalse(expired.exists())

    def test_reference_selection_and_revision(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            with self.assertRaises(contract.ShadowBlock) as caught:
                contract.select_environment(base, self.issue)
            self.assertEqual(caught.exception.status, "DYNAMIC_SHADOW_BLOCKED_INPUT_MISSING")
            old = {"week": "2026-W51", "available_at_utc": "2027-01-01T00:00:00Z",
                   "created_at_utc": "2027-01-01T00:00:00Z"}
            current = {**old, "week": "2026-W52"}
            revised = {**current, "created_at_utc": "2027-01-05T00:00:00Z"}
            for key, receipt in (("old", old), ("current", current), ("revised", revised)):
                contract.write_once(base / f"{key}.json", receipt)
            self.assertEqual(contract.select_environment(base, self.issue)[1], current)
            self.assertEqual(contract.select_environment(base, self.issue, replay=True)[1], revised)
            contract.write_once(base / "duplicate.json", current)
            with self.assertRaisesRegex(contract.ShadowBlock, "Ambiguous"):
                contract.select_environment(base, self.issue)

    def test_immutable_archive_and_artifact_integrity(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            p = base / "receipt.json"
            contract.write_once(p, {"status": "blocked"})
            receipt = contract.record(p)
            self.assertEqual(contract.checked_file(receipt), p)
            with self.assertRaises(FileExistsError):
                contract.write_once(p, {"status": "complete"})
            self.assertEqual(contract.read(p), {"status": "blocked"})
            p.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(contract.ShadowBlock, "Checksum"):
                contract.checked_file(receipt)
            p.unlink()
            with self.assertRaises(contract.ShadowBlock) as caught:
                contract.checked_file(receipt)
            self.assertEqual(caught.exception.status, "DYNAMIC_SHADOW_BLOCKED_INPUT_MISSING")


if __name__ == "__main__":
    unittest.main()
