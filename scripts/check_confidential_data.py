"""Prevent data files and saved notebook outputs from entering repository changes."""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# File types that hold data, grouped so it's clear why each is blocked.
TABLE_SUFFIXES = {".csv", ".tsv", ".xls", ".xlsx", ".parquet", ".feather", ".arrow"}
GIS_SUFFIXES = {".geojson", ".gpkg", ".shp", ".shx", ".dbf", ".prj", ".kml", ".kmz", ".tif", ".tiff"}
SCIENCE_SUFFIXES = {".nc", ".grb", ".grib", ".h5", ".hdf5", ".rds", ".sav"}
DATABASE_SUFFIXES = {".db", ".sqlite"}
ARCHIVE_SUFFIXES = {".zip", ".gz", ".tar", ".7z", ".rar"}
DATA_SUFFIXES = frozenset(TABLE_SUFFIXES | GIS_SUFFIXES | SCIENCE_SUFFIXES | DATABASE_SUFFIXES | ARCHIVE_SUFFIXES)

LOGO_SUFFIXES = frozenset({".gif", ".ico", ".jpeg", ".jpg", ".png", ".svg", ".webp"})

# Folders where local data is kept. Anything new or changed here is blocked.
DATA_DIRECTORIES = (
    "backend/src/scripts/data/",
    "datascience/data/",
    "gis/sapling_estimation/data/",
)
# The one place data files may be added: made-up (synthetic) data, reviewed by the code owners.
# Files here are still checked for copies of tracked data.
SYNTHETIC_DATA_DIRECTORY = "synthetic_data/"

# Copy detection: tracked data in these formats is read row by row (also inside .gz),
# so reformatted copies and rows pasted into other files can be recognised.
ROW_SOURCE_SUFFIXES = frozenset({".csv", ".tsv", ".txt", ".json", ".jsonl", ".geojson"})
# A row must be at least this long and contain a digit, so headers and short values don't match by chance.
MIN_ROW_LENGTH = 20
# Changed files larger than this are not scanned for copied rows.
MAX_SCAN_BYTES = 20 * 1024 * 1024
FIELD_SEPARATORS = re.compile(r"\s*[,\t;|]\s*")
HAS_DIGIT = re.compile(r"\d")
QUOTED = re.compile(r"([\"'])(.*?)\1")


def git(*args: str) -> bytes:
    result = subprocess.run(
        ["git", *args],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode:
        message = result.stderr.decode(errors="replace").strip()
        raise RuntimeError(f"git {' '.join(args)} failed: {message}")
    return result.stdout


def is_data_file(path: str) -> bool:
    return Path(path.lower()).suffix in DATA_SUFFIXES


def is_logo_file(path: str) -> bool:
    lower_path = path.lower()
    return "logo" in Path(lower_path).name and Path(lower_path).suffix in LOGO_SUFFIXES


def is_sensitive_path(path: str) -> bool:
    return path.lower().startswith(DATA_DIRECTORIES)


def is_synthetic(path: str) -> bool:
    return path.lower().startswith(SYNTHETIC_DATA_DIRECTORY)


def is_protected(path: str) -> bool:
    """Tracked files that must not be copied elsewhere. Synthetic data is not protected."""
    return not is_synthetic(path) and (is_data_file(path) or is_logo_file(path) or is_sensitive_path(path))


def decompress_if_gzip(path: str, content: bytes) -> bytes | None:
    if not path.lower().endswith(".gz"):
        return content
    try:
        return gzip.decompress(content)
    except OSError:
        return None


def notebook_issue(content: bytes) -> str | None:
    notebook = json.loads(content)
    if not isinstance(notebook, dict) or not isinstance(notebook.get("cells"), list):
        raise ValueError("notebook must contain a cells array")
    metadata = notebook.get("metadata", {})
    if not isinstance(metadata, dict):
        raise ValueError("notebook metadata must be an object")
    if metadata.get("widgets"):
        return "saved widget state is not allowed; clear notebook widget state"
    for cell in notebook["cells"]:
        if not isinstance(cell, dict):
            raise ValueError("notebook cells must be objects")
        if cell.get("execution_count") is not None or cell.get("outputs"):
            return "saved cell outputs are not allowed; clear notebook outputs"
    return None


def tracked_paths(revision: str | None) -> list[str]:
    output = git("ls-tree", "-r", "--name-only", "-z", revision) if revision else git("ls-files", "-z")
    return [os.fsdecode(path) for path in output.split(b"\0") if path]


def blob_id(revision: str | None, path: str) -> str:
    spec = f"{revision}:{path}" if revision else f":{path}"
    return git("rev-parse", "--verify", spec).decode().strip()


def changed_paths(base: str | None, head: str | None) -> list[str]:
    args = ["diff", "--name-only", "--no-renames", "--diff-filter=ACMRT", "-z"]
    if base and head:
        args.extend([base, head])
    else:
        args.extend(["--cached"])
    output = git(*args)
    return [os.fsdecode(path) for path in output.split(b"\0") if path]


def notebook_paths(revision: str | None) -> list[str]:
    return [path for path in tracked_paths(revision) if path.lower().endswith(".ipynb")]


def check_notebooks(revision: str | None, paths: list[str] | None = None) -> list[str]:
    errors = []
    if paths is None:
        paths = notebook_paths(revision)
    for path in paths:
        if not path.lower().endswith(".ipynb"):
            continue
        spec = f"{revision}:{path}" if revision else f":{path}"
        try:
            content = git("show", spec)
            issue = notebook_issue(content)
            if issue:
                errors.append(f"{path}: {issue}.")
        except (RuntimeError, ValueError, UnicodeDecodeError) as error:
            errors.append(f"{path}: could not validate notebook contents ({error}).")
    return errors


def data_blob_ids(revision: str) -> set[str]:
    object_ids = set()
    for path in tracked_paths(revision):
        if is_protected(path):
            object_ids.add(blob_id(revision, path))
    return object_ids


def normalise_row(text: str) -> str:
    """Ignore spacing, quotes, case and the separator, so reformatted rows still match."""
    row = FIELD_SEPARATORS.sub(",", text.strip()).replace('"', "").replace("'", "").lower()
    return row.strip(" ,;[](){}")


def row_fingerprint(text: str) -> int | None:
    row = normalise_row(text)
    if len(row) < MIN_ROW_LENGTH or not HAS_DIGIT.search(row):
        return None
    return hash(row)


def candidate_rows(text: str) -> set[int]:
    """Rows in a changed file: each whole line, plus each quoted string (rows pasted into code)."""
    rows = set()
    for line in text.splitlines():
        for part in (line, *(quoted for _, quoted in QUOTED.findall(line))):
            fingerprint = row_fingerprint(part)
            if fingerprint is not None:
                rows.add(fingerprint)
    return rows


def whole_file_fingerprint(text: str) -> int:
    rows = (normalise_row(line) for line in text.splitlines())
    return hash("\n".join(row for row in rows if row))


def readable_text(path: str, content: bytes) -> str | None:
    """The text to search for copied rows: notebook cell sources, or the file if it is text."""
    if len(content) > MAX_SCAN_BYTES:
        return None
    if path.lower().endswith(".ipynb"):
        try:
            cells = json.loads(content).get("cells", [])
        except (ValueError, AttributeError):
            return None
        return "\n".join("".join(cell.get("source", "")) for cell in cells if isinstance(cell, dict))
    if b"\0" in content[:8192]:
        return None
    return content.decode("utf-8", errors="replace")


class TrackedDataRows:
    """The rows of tracked data files at one revision, read only when needed."""

    def __init__(self, revision: str) -> None:
        self.revision = revision
        self._sources: list[tuple[str, str]] | None = None
        self._whole_files: set[int] | None = None

    def sources(self) -> list[tuple[str, str]]:
        if self._sources is None:
            self._sources = []
            for path in tracked_paths(self.revision):
                lower_path = path.lower()
                if is_synthetic(path) or not (is_data_file(path) or is_sensitive_path(path)):
                    continue
                if Path(lower_path.removesuffix(".gz")).suffix not in ROW_SOURCE_SUFFIXES:
                    continue
                content = decompress_if_gzip(path, git("show", f"{self.revision}:{path}"))
                if content is not None and b"\0" not in content[:8192]:
                    self._sources.append((path, content.decode("utf-8", errors="replace")))
        return self._sources

    def find_copies(self, texts: dict[str, str]) -> list[str]:
        """Report changed files that are reformatted copies of, or contain rows from, tracked data."""
        errors = []
        if not texts:
            return errors
        if self._whole_files is None:
            self._whole_files = {whole_file_fingerprint(text) for _, text in self.sources()}

        wanted: dict[int, list[str]] = {}
        for path, text in texts.items():
            if text.strip() and whole_file_fingerprint(text) in self._whole_files:
                errors.append(f"{path}: this file is a reformatted copy of a tracked data asset; copying data is not allowed.")
                continue
            for fingerprint in candidate_rows(text):
                wanted.setdefault(fingerprint, []).append(path)
        if not wanted:
            return errors

        # One pass over the tracked data for all changed files together.
        matches: dict[str, set[int]] = {}
        first_source: dict[str, str] = {}
        for source_path, source_text in self.sources():
            for line in source_text.splitlines():
                fingerprint = row_fingerprint(line)
                for path in wanted.get(fingerprint, ()):
                    matches.setdefault(path, set()).add(fingerprint)
                    first_source.setdefault(path, source_path)
        for path in sorted(matches):
            errors.append(f"{path}: contains {len(matches[path])} row(s) copied from {first_source[path]}; copying rows of tracked data into other files is not allowed.")
        return errors


def check_data_changes(base: str | None, head: str | None, confidential_blob_ids: set[str], tracked_rows: TrackedDataRows) -> list[str]:
    errors = []
    paths = changed_paths(base, head)
    texts = {}

    for path in paths:
        blocked_data_file = is_data_file(path) and not is_synthetic(path)
        if blocked_data_file or is_logo_file(path) or is_sensitive_path(path):
            errors.append(
                f"{path}: data files cannot be added or modified here. Keep real farm and farmer data out of "
                f"the repository; made-up (synthetic) data goes in {SYNTHETIC_DATA_DIRECTORY} and needs a code "
                "owner's review. Do not modify or copy existing tracked data."
            )
            continue

        spec = f"{head}:{path}" if head else f":{path}"
        if not path.lower().endswith(".ipynb"):
            object_id = blob_id(head, path)
            if object_id in confidential_blob_ids:
                errors.append(f"{path}: this file exactly matches a tracked data asset; copying confidential or unconfirmed data to another path is not allowed.")
                continue

        content = decompress_if_gzip(path, git("show", spec))
        text = readable_text(path, content) if content is not None else None
        if text:
            texts[path] = text

    errors.extend(tracked_rows.find_copies(texts))
    return errors


def check_commit_range(base: str, head: str) -> list[str]:
    errors = []
    confidential_blob_ids = data_blob_ids(base)
    tracked_rows = TrackedDataRows(base)
    commits = git("rev-list", "--reverse", "--topo-order", head, "--not", base).decode().splitlines()
    for commit in commits:
        parents = git("rev-list", "--parents", "-n", "1", commit).decode().split()[1:]
        if not parents:
            raise RuntimeError(f"cannot check root commit {commit} against a parent")
        parent = parents[0]
        confidential_blob_ids.update(data_blob_ids(parent))
        commit_errors = check_data_changes(parent, commit, confidential_blob_ids, tracked_rows)
        commit_errors.extend(check_notebooks(commit, changed_paths(parent, commit)))
        errors.extend(f"commit {commit[:12]}: {error}" for error in commit_errors)
    errors.extend(check_notebooks(head))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true", help="check staged changes before commit")
    parser.add_argument("--base", help="base commit to compare in CI")
    parser.add_argument("--head", help="head commit to compare in CI")
    args = parser.parse_args()

    if args.staged == bool(args.base or args.head):
        parser.error("use either --staged or both --base and --head")
    if bool(args.base) != bool(args.head):
        parser.error("--base and --head must be supplied together")

    try:
        if args.staged:
            errors = check_data_changes(None, None, data_blob_ids("HEAD"), TrackedDataRows("HEAD"))
            errors.extend(check_notebooks(None))
        else:
            errors = check_commit_range(args.base, args.head)
    except RuntimeError as error:
        print(f"Data safety check could not run: {error}", file=sys.stderr)
        return 2

    if errors:
        print("Data safety check failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print("Data safety check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
