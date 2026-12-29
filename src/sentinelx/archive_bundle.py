"""Safe bundling of Kaggle's download ZIP and any nested user ZIP archives."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

DEFAULT_MAX_UNCOMPRESSED_BYTES = 8 * 1024**3
DEFAULT_MAX_MEMBERS = 20_000
DEFAULT_MAX_NESTING = 4


def _safe_member(name: str) -> str:
    normalized = name.replace("\\", "/")
    parts = normalized.split("/")
    path = PurePosixPath(normalized)
    if (
        not normalized
        or "\x00" in normalized
        or normalized.startswith("/")
        or path.is_absolute()
        or any(part in ("", ".", "..") for part in parts)
        or re.match(r"^[A-Za-z]:", normalized)
    ):
        raise ValueError(f"Unsafe ZIP member path: {name!r}")
    return path.as_posix()


def combine_nested_archives(
    input_directory: str | Path,
    output_path: str | Path,
    *,
    max_uncompressed_bytes: int = DEFAULT_MAX_UNCOMPRESSED_BYTES,
    max_members: int = DEFAULT_MAX_MEMBERS,
    max_nesting: int = DEFAULT_MAX_NESTING,
) -> dict[str, Any]:
    """Flatten top-level download ZIPs and nested ZIPs without extracting arbitrary paths."""
    root = Path(input_directory).resolve()
    destination = Path(output_path).resolve()
    if not root.is_dir():
        raise ValueError(f"Input directory does not exist: {root}")
    if max_uncompressed_bytes <= 0 or max_members <= 0 or max_nesting < 0:
        raise ValueError("Archive safety limits must be positive (nesting may be zero).")

    downloads = sorted(
        path
        for path in root.iterdir()
        if path.is_file() and path.suffix.casefold() == ".zip" and path.resolve() != destination
    )
    if not downloads:
        raise ValueError(f"No downloaded ZIP archives found in {root}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix="railai-nested-", dir=destination.parent))
    staged = temp_dir / "combined.zip"
    stats: dict[str, Any] = {
        "input_archives": [path.name for path in downloads],
        "archive_members_seen": 0,
        "files_written": 0,
        "nested_archives_expanded": 0,
        "uncompressed_bytes_seen": 0,
        "output_path": str(destination),
    }
    used_names: set[str] = set()

    def add_archive(source: Path, bundle: zipfile.ZipFile, prefix: str, depth: int) -> None:
        if depth > max_nesting:
            raise ValueError(f"Nested ZIP depth exceeds configured limit ({max_nesting}).")
        with zipfile.ZipFile(source) as archive:
            # ZipFile checks the CRC as each member is read to EOF. Apply limits
            # before decompression and avoid a second pass over large downloads.
            for info in archive.infolist():
                if info.is_dir():
                    continue
                safe = _safe_member(info.filename)
                stats["archive_members_seen"] += 1
                stats["uncompressed_bytes_seen"] += info.file_size
                if stats["archive_members_seen"] > max_members:
                    raise ValueError(
                        f"Archive member count exceeds configured limit ({max_members})."
                    )
                if stats["uncompressed_bytes_seen"] > max_uncompressed_bytes:
                    raise ValueError(
                        f"Expanded input exceeds configured limit "
                        f"({max_uncompressed_bytes:,} bytes)."
                    )

                if safe.casefold().endswith(".zip"):
                    nested = temp_dir / f"nested-{stats['nested_archives_expanded']:06d}.zip"
                    with archive.open(info) as source_handle, nested.open("wb") as target_handle:
                        shutil.copyfileobj(source_handle, target_handle, length=1024 * 1024)
                    stats["nested_archives_expanded"] += 1
                    nested_prefix = prefix + str(PurePosixPath(safe).with_suffix("")) + "/"
                    try:
                        add_archive(nested, bundle, nested_prefix, depth + 1)
                    finally:
                        nested.unlink(missing_ok=True)
                    continue

                target_name = prefix + safe
                if target_name in used_names:
                    target_name = f"duplicate-{stats['files_written']:06d}/" + target_name
                used_names.add(target_name)
                with (
                    archive.open(info) as source_handle,
                    bundle.open(target_name, "w") as target_handle,
                ):
                    shutil.copyfileobj(source_handle, target_handle, length=1024 * 1024)
                stats["files_written"] += 1

    try:
        with zipfile.ZipFile(
            staged, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1
        ) as combined:
            for download in downloads:
                add_archive(download, combined, download.stem + "/", 0)
        if stats["files_written"] == 0:
            raise ValueError("The downloaded ZIP archives contained no files.")
        staged.replace(destination)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return stats


def main() -> None:
    parser = argparse.ArgumentParser(prog="sentinelx-archive-bundle")
    parser.add_argument("input_directory")
    parser.add_argument("output_path")
    parser.add_argument("--github-output", default=os.getenv("GITHUB_OUTPUT"))
    args = parser.parse_args()
    result = combine_nested_archives(args.input_directory, args.output_path)
    print(json.dumps(result, indent=2))
    if args.github_output:
        with Path(args.github_output).open("a", encoding="utf-8") as handle:
            handle.write(f"archive={Path(args.output_path).resolve()}\n")


if __name__ == "__main__":
    main()
