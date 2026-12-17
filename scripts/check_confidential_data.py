"""Prevent data files and saved notebook outputs from entering repository changes."""

from __future__ import annotations

import argparse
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

# Whole words in a file name (split on "_", "-", "." etc.) that suggest confidential data.
SENSITIVE_NAME_PARTS = frozenset({"farm", "farmer", "treeo2", "species", "shade", "soil", "waterway", "waterways", "dem", "logo", "crop"})

# Folders where local data is kept. Anything new or changed here is blocked.
DATA_DIRECTORIES = (
    "backend/src/scripts/data/",
    "datascience/data/",
    "gis/sapling_estimation/data/",
)
# Text formats that real data could be saved as.
SENSITIVE_TEXT_SUFFIXES = frozenset({".json", ".jsonl", ".txt"})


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
    lower_path = path.lower()
    if lower_path.startswith(DATA_DIRECTORIES):
        return True
    name = Path(lower_path)
    if name.suffix not in SENSITIVE_TEXT_SUFFIXES:
        return False
    filename_parts = set(re.split(r"[^a-z0-9]+", name.stem))
    return bool(filename_parts.intersection(SENSITIVE_NAME_PARTS))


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
        if is_data_file(path) or is_logo_file(path) or is_sensitive_path(path):
            object_ids.add(blob_id(revision, path))
    return object_ids


def check_data_changes(base: str | None, head: str | None, confidential_blob_ids: set[str]) -> list[str]:
    errors = []
    paths = changed_paths(base, head)

    for path in paths:
        if is_data_file(path) or is_logo_file(path) or is_sensitive_path(path):
            errors.append(
                f"{path}: data files cannot be added or modified. Real farm/farmer data, "
                "species/reference data, and unconfirmed GIS data must stay out of new "
                "repository changes; do not modify or copy existing tracked data."
            )
            continue

        if path.lower().endswith(".ipynb"):
            continue

        object_id = blob_id(head, path)
        if object_id in confidential_blob_ids:
            errors.append(f"{path}: this file exactly matches a tracked data asset; copying confidential or unconfirmed data to another path is not allowed.")

    return errors


def check_commit_range(base: str, head: str) -> list[str]:
    errors = []
    confidential_blob_ids = data_blob_ids(base)
    commits = git("rev-list", "--reverse", "--topo-order", head, "--not", base).decode().splitlines()
    for commit in commits:
        parents = git("rev-list", "--parents", "-n", "1", commit).decode().split()[1:]
        if not parents:
            raise RuntimeError(f"cannot check root commit {commit} against a parent")
        parent = parents[0]
        confidential_blob_ids.update(data_blob_ids(parent))
        commit_errors = check_data_changes(parent, commit, confidential_blob_ids)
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
            errors = check_data_changes(None, None, data_blob_ids("HEAD"))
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
