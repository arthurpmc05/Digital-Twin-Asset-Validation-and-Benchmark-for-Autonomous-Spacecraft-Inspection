#!/usr/bin/env python3
"""Check this recorded copy of Twin Studio against its own lists, with the Python standard library alone.

Run `python3 check_copy.py` in this folder. It reads every file here and prints one line for each of three checks:
(1) every file is a row of MANIFEST.csv with the same size and SHA-256, and every row is a file; (2) every answer that
snapshot/manifest.csv marks as placed is a file with the size and SHA-256 recorded for it, no other row has a file, and
no file under snapshot/files is without a row; (3) the counts in PROVENANCE.json are the counts of the files, and every
sentence it quotes from README.md is in README.md. The exit status is 0 when nothing fails.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIST = "MANIFEST.csv"  # the list of files does not list itself
RECORDING = "snapshot/manifest.csv"
PICTURES = ("image/png", "image/jpeg")
BLOCK = 1 << 20  # bytes read at a time


def measure(path: Path) -> tuple[int, str]:
    """Size and SHA-256 of one file."""
    size, sha = 0, hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(BLOCK):
            size += len(block)
            sha.update(block)
    return size, sha.hexdigest()


def measured_files(root: Path) -> dict[str, tuple[int, str]]:
    """Every file under the folder, by its path with forward slashes."""
    found = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            found[path.relative_to(root).as_posix()] = measure(path)
    return found


def recorded_rows(root: Path) -> list[dict[str, str]]:
    """The rows of the recording's own manifest."""
    with (root / RECORDING).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def counts_of(files: dict[str, tuple[int, str]], rows: list[dict[str, str]]) -> dict[str, int]:
    """The counts PROVENANCE.json states, taken from the files and from the recording's manifest."""
    placed = {row["file"]: row for row in rows if row["placed"] == "yes"}
    not_placed = {row["file"]: row for row in rows if row["placed"] == "no"}
    return {
        "files": len(files),
        "bytes": sum(size for size, _ in files.values()),
        "largest_file_bytes": max(size for size, _ in files.values()),
        "client_files": sum(1 for name in files if name.startswith("web/")),
        "recorded_rows": len(rows),
        "rows_with_status_200": sum(1 for row in rows if row["status"] == "200"),
        "rows_with_another_status": sum(1 for row in rows if row["status"] != "200"),
        "answer_rows_placed": sum(1 for row in rows if row["placed"] == "yes"),
        "answer_files_placed": len(placed),
        "answer_files_placed_bytes": sum(int(row["bytes"]) for row in placed.values()),
        "placed_data_answers": sum(1 for row in placed.values() if row["content_type"] == "application/json"),
        "placed_pictures": sum(1 for row in placed.values() if row["content_type"] in PICTURES),
        "placed_films": sum(1 for row in placed.values() if row["content_type"] == "video/mp4"),
        "answer_rows_not_placed": sum(1 for row in rows if row["placed"] == "no"),
        "answer_files_not_placed": len(not_placed),
        "answer_files_not_placed_bytes": sum(int(row["bytes"]) for row in not_placed.values()),
    }


def against_the_list(root: Path, files: dict[str, tuple[int, str]]) -> list[str]:
    """Check 1: the files and the rows of MANIFEST.csv are the same set, with the same sizes and digests."""
    failures = []
    with (root / LIST).open(newline="", encoding="utf-8") as handle:
        listed = {row["path"]: (int(row["bytes"]), row["sha256"]) for row in csv.DictReader(handle)}
    for name in sorted(set(files) - set(listed) - {LIST}):
        failures.append(f"{name}: a file that {LIST} does not list")
    for name in sorted(set(listed) - set(files)):
        failures.append(f"{name}: listed in {LIST} and not here")
    for name in sorted(set(listed) & set(files)):
        if listed[name] != files[name]:
            failures.append(f"{name}: size and SHA-256 are {files[name][0]} and {files[name][1]}, listed as {listed[name][0]} and {listed[name][1]}")
    return failures


def against_the_recording(files: dict[str, tuple[int, str]], rows: list[dict[str, str]]) -> list[str]:
    """Check 2: placed answers are the files under snapshot/files, each with its recorded size and digest."""
    failures = []
    named = set()
    for row in rows:
        if not row["file"]:
            continue
        name = "snapshot/" + row["file"]
        named.add(name)
        if row["placed"] == "yes" and name not in files:
            failures.append(f"{name}: marked as placed and not here")
        elif row["placed"] == "yes" and files[name] != (int(row["bytes"]), row["sha256"]):
            failures.append(f"{name}: size and SHA-256 are {files[name][0]} and {files[name][1]}, recorded as {row['bytes']} and {row['sha256']}")
        elif row["placed"] != "yes" and name in files:
            failures.append(f"{name}: here, and its row does not mark it as placed")
    for name in sorted(files):
        if name.startswith("snapshot/files/") and name not in named:
            failures.append(f"{name}: a file with no row in {RECORDING}")
    return failures


def against_the_page(root: Path, counts: dict[str, int]) -> list[str]:
    """Check 3: PROVENANCE.json states the counts of the files, and its quoted sentences are in README.md."""
    failures = []
    stated = json.loads((root / "PROVENANCE.json").read_text(encoding="utf-8"))
    for key in sorted(set(counts) | set(stated["counts"])):
        if counts.get(key) != stated["counts"].get(key):
            failures.append(f"count {key}: the files give {counts.get(key)}, PROVENANCE.json states {stated['counts'].get(key)}")
    page = (root / "README.md").read_text(encoding="utf-8")
    for quote in stated["readme_quotes"]:
        if quote not in page:
            failures.append(f"README.md does not hold the quoted sentence: {quote}")
    return failures


def main() -> int:
    print(f"check: reading every file under {HERE.name}/", flush=True)
    files = measured_files(HERE)
    rows = recorded_rows(HERE)
    counts = counts_of(files, rows)
    checks = [
        (f"files against {LIST}", f"files={counts['files']} bytes={counts['bytes']}", against_the_list(HERE, files)),
        (f"placed answers against {RECORDING}", f"rows={counts['recorded_rows']} placed_rows={counts['answer_rows_placed']} placed_files={counts['answer_files_placed']} not_placed_files={counts['answer_files_not_placed']}", against_the_recording(files, rows)),
        ("counts and quoted sentences against PROVENANCE.json and README.md", f"counts={len(counts)}", against_the_page(HERE, counts)),
    ]
    total = 0
    for title, detail, failures in checks:
        total += len(failures)
        print(f"check: {title}: {detail} failures={len(failures)}")
        for line in failures[:20]:
            print(f"FAIL {line}")
        if len(failures) > 20:
            print(f"FAIL and {len(failures) - 20} more of this check")
    print(f"check-copy: files={counts['files']} bytes={counts['bytes']} recorded_rows={counts['recorded_rows']} placed_files={counts['answer_files_placed']} failures={total}")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
