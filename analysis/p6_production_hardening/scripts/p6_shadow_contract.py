"""Issue-time provenance and append-only records for the P6 shadow runner."""

import hashlib
import json
import os
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import mkstemp

from p6_time import IssueTime, monday

CLASSIFICATION = "SHADOW_FORECAST_NOT_AUTHORIZED_PRODUCTION"
PROXY = "E0_DYNAMIC_SHADOW_V1"
HORIZONS = (1, 2)


class ShadowBlock(ValueError):
    def __init__(self, cause, *, missing=False):
        super().__init__(cause)
        self.status = "DYNAMIC_SHADOW_BLOCKED_" + ("INPUT_MISSING" if missing else "PROVENANCE")


def require(condition, cause, *, missing=False):
    if not condition:
        raise ShadowBlock(cause, missing=missing)


def now():
    return datetime.now(timezone.utc)


def utc(value):
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(moment.utcoffset() == timedelta(0), "Receipt times must use explicit UTC")
    return moment


def iso(moment):
    return moment.isoformat().replace("+00:00", "Z")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def record(path):
    return {"path": str(path.resolve()), "sha256": sha(path)}


def checked_file(entry):
    path = Path(entry["path"])
    require(path.is_absolute(), "Receipt artifact path must be absolute")
    require(path.is_file(), f"Missing receipt artifact: {path.name}", missing=True)
    require(sha(path) == entry["sha256"], f"Checksum differs: {path.name}")
    return path


def write_once(path, payload, *, before=None):
    """Publish a complete JSON record in one step and refuse replacement."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = mkstemp(dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False).encode() + b"\n")
            handle.flush()
            os.fsync(handle.fileno())
        require(before is None or now() < before, "Registration deadline passed before publication")
        os.link(tmp, path)
    finally:
        tmp.unlink()


@contextmanager
def exclusive(path):
    """Serialize Atlas writers without leaving a stale process lock."""
    import fcntl

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def eligible(issue, reference, *, max_age=3, max_extrapolation=5):
    age = issue.age(reference)
    require(2 <= age <= max_age, f"Environmental age {age} is outside the primary envelope")
    require(all(issue.extrapolation(reference, h) <= max_extrapolation for h in HORIZONS),
            "Environmental extrapolation is outside the primary envelope")
    return HORIZONS


def information_cutoff(issue, generation_started):
    return min(issue.timestamp, generation_started)


def completed_by(issue, label, cutoff):
    return issue.completed(label) and IssueTime(label).timestamp + timedelta(weeks=1) <= cutoff


def lead_hours(issue, timestamp, horizons=HORIZONS):
    return {issue.target(h): (IssueTime(issue.target(h)).timestamp - timestamp).total_seconds() / 3600
            for h in horizons}


def verify_times(receipt, issue, *, replay=False, available_before=None):
    available = utc(receipt["available_at_utc"])
    created = utc(receipt["created_at_utc"])
    require(available <= created <= now(), "Receipt availability or creation timestamp is inconsistent")
    cutoff = issue.timestamp if available_before is None else available_before
    require(replay or created < cutoff, "Receipt was not established strictly before the information cutoff")
    return available, created


def select_environment(directory, issue, *, replay=False, available_before=None):
    """Use the newest eligible documented vintage. Integrity failures block its use."""
    cutoff = issue.timestamp if available_before is None else available_before
    entries = []
    for path in sorted(directory.glob("*.json")):
        receipt = read(path)
        reference = receipt["week"]
        if not issue.completed(reference) or (not replay and not completed_by(issue, reference, cutoff)):
            continue
        if not replay and utc(receipt["created_at_utc"]) >= cutoff:
            continue
        available, created = verify_times(receipt, issue, replay=replay, available_before=cutoff)
        entries.append((monday(reference), available, created, path, receipt))
    require(bool(entries), "No eligible environmental availability receipt", missing=True)
    entries.sort(key=lambda e: e[:3])
    require(len(entries) == 1 or entries[-1][:3] != entries[-2][:3],
            "Ambiguous environmental vintage at the latest eligible timestamp")
    _, _, _, path, receipt = entries[-1]
    return record(path), receipt
