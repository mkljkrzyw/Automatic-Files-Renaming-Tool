"""Rename files using their timestamps and organize them into month folders."""

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple


Job = Tuple[Path, Path]

MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
NAMED_FILE_PATTERNS = (
    (re.compile(r"^(?P<index>\d+)_(?P<date>\d{4}-\d{2}-\d{2})$"), "%Y-%m-%d"),
    (re.compile(r"^(?P<index>\d+)_(?P<date>\d{2}-\d{2}-\d{4})$"), "%d-%m-%Y"),
)


def _file_suffix(file_path: Path) -> str:
    suffixes = file_path.suffixes
    if suffixes:
        return "".join(suffixes)
    if file_path.name.startswith("."):
        return file_path.name
    return ""


def _parse_named_file(file_path: Path) -> Optional[Tuple[int, datetime]]:
    suffix = _file_suffix(file_path)
    stem = file_path.name[:-len(suffix)] if suffix else file_path.name

    for pattern, date_format in NAMED_FILE_PATTERNS:
        match = pattern.fullmatch(stem)
        if match:
            try:
                file_date = datetime.strptime(match.group("date"), date_format)
            except ValueError:
                return None
            return int(match.group("index")), file_date
    return None


def build_plan(folder: Path, date_source: str = "modified") -> List[Job]:
    """Build a collision-checked plan for files directly inside ``folder``."""
    if not folder.is_dir():
        raise NotADirectoryError("The target folder does not exist: {}".format(folder))
    if date_source not in ("modified", "created"):
        raise ValueError('date_source must be either "modified" or "created".')

    already_named = []
    unprocessed = []
    used_indices = set()

    for file_path in folder.iterdir():
        if not file_path.is_file():
            continue

        parsed_name = _parse_named_file(file_path)
        if parsed_name is not None:
            index, file_date = parsed_name
            if index in used_indices:
                raise ValueError(
                    "More than one file already uses index {}.".format(index)
                )
            used_indices.add(index)
            already_named.append((file_path, index, file_date))
            continue

        stat = file_path.stat()
        timestamp = stat.st_mtime if date_source == "modified" else stat.st_ctime
        unprocessed.append((file_path, timestamp))

    if not already_named and not unprocessed:
        raise FileNotFoundError("No files to organize were found in: {}".format(folder))

    unprocessed.sort(key=lambda item: (-item[1], item[0].name.casefold()))
    numbered_files = list(already_named)
    next_index = max(used_indices, default=0) + 1
    for index, (file_path, timestamp) in enumerate(unprocessed, start=next_index):
        numbered_files.append((file_path, index, datetime.fromtimestamp(timestamp)))

    numbered_files.sort(key=lambda item: item[1])
    jobs = []
    seen_destinations = set()

    for file_path, index, file_date in numbered_files:
        month_folder = folder / "{}{}".format(
            MONTH_NAMES[file_date.month - 1], file_date.year
        )
        suffix = _file_suffix(file_path)
        destination = month_folder / "{}_{}{}".format(
            index, file_date.strftime("%d-%m-%Y"), suffix
        )
        destination_key = os.path.normcase(str(destination.resolve()))

        if destination_key in seen_destinations:
            raise FileExistsError(
                "Multiple files map to the same destination: {}".format(destination)
            )
        seen_destinations.add(destination_key)

        if month_folder.exists() and not month_folder.is_dir():
            raise NotADirectoryError(
                "A file already occupies the month-folder path: {}".format(month_folder)
            )
        if destination.exists():
            raise FileExistsError(
                "The destination file already exists: {}".format(destination)
            )

        jobs.append((file_path, destination))

    return jobs


def apply_plan(jobs: List[Job]) -> int:
    """Create month folders and move files, attempting rollback on failure."""
    month_folders = sorted(
        {destination.parent for _, destination in jobs},
        key=lambda path: str(path).casefold(),
    )
    created_folders = []
    moved_files = []

    try:
        for month_folder in month_folders:
            if not month_folder.exists():
                month_folder.mkdir()
                created_folders.append(month_folder)

        for source, destination in jobs:
            source.rename(destination)
            moved_files.append((source, destination))
    except OSError as error:
        rollback_errors = []
        for source, destination in reversed(moved_files):
            try:
                destination.rename(source)
            except OSError as rollback_error:
                rollback_errors.append(
                    "{} -> {}: {}".format(destination, source, rollback_error)
                )

        for month_folder in reversed(created_folders):
            try:
                month_folder.rmdir()
            except OSError as cleanup_error:
                rollback_errors.append(
                    "Could not remove empty folder {}: {}".format(
                        month_folder, cleanup_error
                    )
                )

        if rollback_errors:
            raise RuntimeError(
                "The operation failed and rollback was incomplete: {}".format(
                    "; ".join(rollback_errors)
                )
            ) from error
        raise

    return len(moved_files)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Rename files from their timestamps and move them into "
            "month-and-year folders."
        )
    )
    parser.add_argument(
        "--folder",
        required=True,
        type=Path,
        help="Folder containing the files to organize (not searched recursively).",
    )
    parser.add_argument(
        "--date-source",
        choices=("modified", "created"),
        default="modified",
        help="Timestamp used for new filenames and folder names (default: modified).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show the planned changes without modifying any files.",
    )
    args = parser.parse_args(argv)
    folder = args.folder.expanduser().resolve()

    try:
        jobs = build_plan(folder, args.date_source)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    print("Planned changes ({} files):".format(len(jobs)))
    for source, destination in jobs:
        relative_destination = destination.relative_to(folder).as_posix()
        print("{} -> {}".format(source.name, relative_destination))

    if args.dry_run:
        print("Dry run complete. No files were changed.")
        return 0

    try:
        confirmation = input(
            'Type YES to rename and move these files (anything else cancels): '
        )
    except EOFError:
        print("No confirmation received. No files were changed.", file=sys.stderr)
        return 1

    if confirmation.strip().upper() != "YES":
        print("Cancelled. No files were changed.")
        return 0

    try:
        moved_count = apply_plan(jobs)
    except (OSError, RuntimeError) as error:
        print("Error: {}".format(error), file=sys.stderr)
        return 1

    print("Successfully renamed and moved {} files.".format(moved_count))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
