"""Manifest and checksum helpers for local backup automation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, cast


class BackupVerificationError(ValueError):
    """Raised when a local backup artifact fails safety or integrity checks."""


def sha256_file(path: Path) -> str:
    """Return the SHA-256 checksum for a file."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup_manifest(
    *,
    backup_dir: Path,
    artifact_paths: list[Path],
    timestamp_utc: str,
) -> dict[str, Any]:
    """Create a manifest with relative paths, sizes, and SHA-256 checksums."""
    files: list[dict[str, Any]] = []
    for artifact_path in sorted(artifact_paths):
        if not artifact_path.is_file():
            raise BackupVerificationError(f"Backup artifact is missing: {artifact_path.name}")
        relative_path = artifact_path.relative_to(backup_dir).as_posix()
        files.append(
            {
                "path": relative_path,
                "size_bytes": artifact_path.stat().st_size,
                "sha256": sha256_file(artifact_path),
            }
        )

    return {
        "timestamp_utc": timestamp_utc,
        "files": files,
    }


def write_backup_manifest(
    *,
    backup_dir: Path,
    artifact_paths: list[Path],
    timestamp_utc: str,
) -> Path:
    """Write manifest.json and return its path."""
    manifest = create_backup_manifest(
        backup_dir=backup_dir,
        artifact_paths=artifact_paths,
        timestamp_utc=timestamp_utc,
    )
    manifest_path = backup_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def verify_backup_manifest(backup_dir: Path) -> dict[str, Any]:
    """Validate manifest.json and all listed artifact checksums."""
    manifest_path = backup_dir / "manifest.json"
    if not manifest_path.is_file():
        raise BackupVerificationError(f"Backup manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise BackupVerificationError("Backup manifest must include at least one file.")

    for file_entry in files:
        relative_path = file_entry.get("path")
        expected_size = file_entry.get("size_bytes")
        expected_sha256 = file_entry.get("sha256")
        if not isinstance(relative_path, str):
            raise BackupVerificationError("Backup manifest contains a file without a path.")
        if not isinstance(expected_size, int):
            raise BackupVerificationError(f"Backup manifest has invalid size for {relative_path}.")
        if not isinstance(expected_sha256, str):
            raise BackupVerificationError(
                f"Backup manifest has invalid checksum for {relative_path}."
            )

        artifact_path = backup_dir / relative_path
        if not artifact_path.is_file():
            raise BackupVerificationError(f"Backup artifact missing: {relative_path}")
        actual_size = artifact_path.stat().st_size
        if actual_size != expected_size:
            raise BackupVerificationError(
                f"Backup artifact size mismatch for {relative_path}: "
                f"expected {expected_size}, got {actual_size}."
            )
        actual_sha256 = sha256_file(artifact_path)
        if actual_sha256 != expected_sha256:
            raise BackupVerificationError(f"Backup artifact checksum mismatch for {relative_path}.")

    return cast(dict[str, Any], manifest)


def assert_restore_allowed(*, dry_run: bool, confirm_restore: bool) -> None:
    """Require an explicit confirmation switch before real restore operations."""
    if not dry_run and not confirm_restore:
        raise BackupVerificationError("Real restore requires -ConfirmRestore.")


def ensure_no_secret_values(manifest: dict[str, Any], secret_values: list[str]) -> None:
    """Reject manifests that contain provided secret values."""
    manifest_text = json.dumps(manifest, sort_keys=True)
    for secret_value in secret_values:
        if secret_value and secret_value in manifest_text:
            raise BackupVerificationError("Backup manifest contains a secret-like value.")


def main() -> None:
    """Small CLI used by local PowerShell backup scripts."""
    import argparse

    parser = argparse.ArgumentParser(description="ModelOps backup manifest utility.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    write_parser = subparsers.add_parser("write-manifest")
    write_parser.add_argument("--backup-dir", required=True)
    write_parser.add_argument("--timestamp-utc", required=True)
    write_parser.add_argument("--files", nargs="+", required=True)

    verify_parser = subparsers.add_parser("verify")
    verify_parser.add_argument("--backup-dir", required=True)

    args = parser.parse_args()
    try:
        if args.command == "write-manifest":
            manifest_path = write_backup_manifest(
                backup_dir=Path(args.backup_dir),
                artifact_paths=[Path(file_path) for file_path in args.files],
                timestamp_utc=args.timestamp_utc,
            )
            print(f"Wrote backup manifest: {manifest_path}")
        elif args.command == "verify":
            manifest = verify_backup_manifest(Path(args.backup_dir))
            print(f"Verified {len(manifest['files'])} backup artifact(s).")
    except BackupVerificationError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
