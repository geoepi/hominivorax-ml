#!/usr/bin/env python3
"""Activate, verify, or roll back a prepared P6 deployment selector."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


class ReleaseError(Exception):
    """A selector precondition or integrity check failed."""


@dataclass(frozen=True)
class Snapshot:
    data: bytes
    sha256: str
    mode: int
    uid: int
    gid: int


def sha256_argument(value: str) -> str:
    if not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise argparse.ArgumentTypeError("expected a 64-character SHA-256")
    return value.lower()


def read_snapshot(path: Path, role: str, expected: str) -> Snapshot:
    try:
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode):
            raise ReleaseError(f"{role} must be a regular file")
        with path.open("rb") as stream:
            opened = os.fstat(stream.fileno())
            if not os.path.samestat(before, opened):
                raise ReleaseError(f"{role} changed while opening")
            data = stream.read()
        after = path.lstat()
    except OSError as exc:
        raise ReleaseError(f"cannot read {role}") from exc
    if not os.path.samestat(opened, after) or before.st_mtime_ns != after.st_mtime_ns:
        raise ReleaseError(f"{role} changed while reading")
    observed = hashlib.sha256(data).hexdigest()
    if observed != expected:
        raise ReleaseError(f"{role} SHA-256 mismatch")
    return Snapshot(data, observed, stat.S_IMODE(opened.st_mode), opened.st_uid, opened.st_gid)


@contextmanager
def selector_lock(selector: Path):
    # All selector writers must acquire this lock before checking the old hash.
    lock = selector.with_name(f".{selector.name}.lock")
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise ReleaseError("selector lock exists") from exc
    try:
        yield
    finally:
        lock.rmdir()


def sync_directory(path: Path) -> None:
    if os.name != "nt":
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def save_private(path: Path, data: bytes) -> None:
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def archive_previous(
    directory: Path, selector_path: Path, selector: Snapshot, candidate: Snapshot, legacy_path: Path, legacy: Snapshot
) -> None:
    try:
        directory.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise ReleaseError("rollback directory already exists") from exc
    save_private(directory / "selector.yaml", selector.data)
    save_private(directory / "deployment_manifest.yaml", legacy.data)
    metadata = {
        "selector_path": str(selector_path),
        "selector_sha256": selector.sha256,
        "candidate_sha256": candidate.sha256,
        "selector_mode": selector.mode,
        "legacy_manifest_path": str(legacy_path),
        "legacy_manifest_sha256": legacy.sha256,
    }
    save_private(directory / "rollback.json", (json.dumps(metadata, sort_keys=True) + "\n").encode())
    sync_directory(directory)
    sync_directory(directory.parent)


def exchange(selector: Path, old: Snapshot, replacement: Snapshot, mode: int) -> None:
    descriptor, name = tempfile.mkstemp(dir=selector.parent, prefix=f".{selector.name}.")
    staged = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(replacement.data)
            stream.flush()
            staged_stat = os.fstat(stream.fileno())
            if os.name != "nt" and (staged_stat.st_uid, staged_stat.st_gid) != (old.uid, old.gid):
                os.fchown(stream.fileno(), old.uid, old.gid)
            os.chmod(staged, mode)
            os.fsync(stream.fileno())
        current = read_snapshot(selector, "current selector", old.sha256)
        if (current.mode, current.uid, current.gid) != (old.mode, old.uid, old.gid):
            raise ReleaseError("current selector permissions changed")
        os.replace(staged, selector)
        sync_directory(selector.parent)
    finally:
        staged.unlink(missing_ok=True)


def activate(args: argparse.Namespace) -> dict[str, str]:
    with selector_lock(args.selector):
        old = read_snapshot(args.selector, "current selector", args.expected_current_sha256)
        candidate = read_snapshot(args.candidate, "candidate selector", args.expected_candidate_sha256)
        legacy = read_snapshot(args.legacy_manifest, "legacy manifest", args.expected_legacy_manifest_sha256)
        if len({args.selector.resolve(), args.candidate.resolve(), args.legacy_manifest.resolve()}) != 3:
            raise ReleaseError("selector, candidate and legacy manifest must use different paths")
        if old.sha256 == candidate.sha256:
            raise ReleaseError("candidate selector is identical to the current selector")
        archive_previous(
            args.rollback_dir, args.selector.resolve(), old, candidate, args.legacy_manifest.resolve(), legacy
        )
        read_snapshot(args.legacy_manifest, "legacy manifest", legacy.sha256)
        exchange(args.selector, old, candidate, old.mode)
        return {"status": "ACTIVATED", "selector_sha256": candidate.sha256, "previous_sha256": old.sha256}


def load_rollback_metadata(directory: Path) -> dict:
    try:
        directory_mode = directory.lstat().st_mode
        if not stat.S_ISDIR(directory_mode) or directory.is_symlink():
            raise ReleaseError("rollback archive must be a real directory")
        if os.name != "nt" and stat.S_IMODE(directory_mode) & 0o077:
            raise ReleaseError("rollback archive directory must be private")
        metadata_path = directory / "rollback.json"
        if not stat.S_ISREG(metadata_path.lstat().st_mode) or metadata_path.is_symlink():
            raise ReleaseError("rollback metadata must be a regular file")
        metadata = json.loads(metadata_path.read_bytes())
        ancestor = metadata["selector_sha256"]
        candidate = metadata["candidate_sha256"]
        legacy = metadata["legacy_manifest_sha256"]
        mode = metadata["selector_mode"]
        selector_path = Path(metadata["selector_path"])
        legacy_path = Path(metadata["legacy_manifest_path"])
        for digest in (ancestor, candidate, legacy):
            sha256_argument(digest)
        if type(mode) is not int or mode < 0 or mode > 0o7777:
            raise ValueError("invalid selector mode")
        if not selector_path.is_absolute() or not legacy_path.is_absolute():
            raise ValueError("invalid archive path")
    except (OSError, TypeError, KeyError, ValueError, argparse.ArgumentTypeError) as exc:
        raise ReleaseError("invalid rollback metadata") from exc
    return metadata


def rollback(args: argparse.Namespace) -> dict[str, str]:
    with selector_lock(args.selector):
        current = read_snapshot(args.selector, "current selector", args.expected_current_sha256)
        metadata = load_rollback_metadata(args.rollback_dir)
        if Path(metadata["selector_path"]) != args.selector.resolve():
            raise ReleaseError("rollback archive belongs to a different selector path")
        if metadata["candidate_sha256"] != current.sha256:
            raise ReleaseError("current selector does not belong to the rollback archive")
        if metadata["selector_sha256"] != args.expected_rollback_sha256:
            raise ReleaseError("rollback selector does not match the expected SHA-256")
        old = read_snapshot(args.rollback_dir / "selector.yaml", "archived selector", args.expected_rollback_sha256)
        legacy_hash = metadata["legacy_manifest_sha256"]
        read_snapshot(args.rollback_dir / "deployment_manifest.yaml", "archived legacy manifest", legacy_hash)
        read_snapshot(Path(metadata["legacy_manifest_path"]), "live legacy manifest", legacy_hash)
        exchange(args.selector, current, old, metadata["selector_mode"])
        return {"status": "ROLLED_BACK", "selector_sha256": old.sha256, "previous_sha256": current.sha256}


def verify(args: argparse.Namespace) -> dict[str, str]:
    selector = read_snapshot(args.selector, "selector", args.expected_sha256)
    return {"status": "VERIFIED", "selector_sha256": selector.sha256}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    activate_cmd = commands.add_parser("activate", help="archive the old config and atomically select the candidate")
    verify_cmd = commands.add_parser("verify", help="verify the current selector bytes")
    rollback_cmd = commands.add_parser("rollback", help="atomically restore an archived selector")
    for command in (activate_cmd, verify_cmd, rollback_cmd):
        command.add_argument("--selector", type=Path, required=True)
    for command in (activate_cmd, rollback_cmd):
        command.add_argument("--expected-current-sha256", type=sha256_argument, required=True)
        command.add_argument("--rollback-dir", type=Path, required=True)
    activate_cmd.add_argument("--candidate", type=Path, required=True)
    activate_cmd.add_argument("--expected-candidate-sha256", type=sha256_argument, required=True)
    activate_cmd.add_argument("--legacy-manifest", type=Path, required=True)
    activate_cmd.add_argument("--expected-legacy-manifest-sha256", type=sha256_argument, required=True)
    verify_cmd.add_argument("--expected-sha256", type=sha256_argument, required=True)
    rollback_cmd.add_argument("--expected-rollback-sha256", type=sha256_argument, required=True)
    activate_cmd.set_defaults(action=activate)
    verify_cmd.set_defaults(action=verify)
    rollback_cmd.set_defaults(action=rollback)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        print(json.dumps(args.action(args), sort_keys=True))
    except ReleaseError as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc)}), file=sys.stderr)
        return 1
    except OSError:
        print(json.dumps({"status": "FILESYSTEM_ERROR", "reason": "verify the selector before retrying"}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
