"""Rename files by date and organize them into month folders."""

from datetime import datetime
from pathlib import Path
import re
from typing import List, Optional, Tuple


TARGET_FOLDER = Path(r"E:\prezenty\zdjecia do albumow")
DATE_SOURCE = "modified"
START_INDEX = 1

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


def file_suffix(file_path: Path) -> str:
    suffixes = file_path.suffixes
    if suffixes:
        return "".join(suffixes)
    if file_path.name.startswith("."):
        return file_path.name
    return ""


def parse_named_file(file_path: Path) -> Optional[Tuple[int, datetime]]:
    suffix = file_suffix(file_path)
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


def prepare_jobs() -> List[Tuple[Path, Path]]:
    if not TARGET_FOLDER.is_dir():
        raise NotADirectoryError("Nie znaleziono folderu: {}".format(TARGET_FOLDER))
    if DATE_SOURCE not in ("modified", "created"):
        raise ValueError('DATE_SOURCE musi mieć wartość "modified" albo "created".')

    existing_named_files = []
    unprocessed_files = []
    highest_index = START_INDEX - 1

    for file_path in TARGET_FOLDER.iterdir():
        if not file_path.is_file():
            continue

        parsed_name = parse_named_file(file_path)
        if parsed_name is not None:
            index, file_date = parsed_name
            existing_named_files.append((file_path, index, file_date))
            highest_index = max(highest_index, index)
            continue

        stat = file_path.stat()
        timestamp = stat.st_mtime if DATE_SOURCE == "modified" else stat.st_ctime
        unprocessed_files.append((file_path, timestamp))

    if not existing_named_files and not unprocessed_files:
        raise FileNotFoundError(
            "Nie znaleziono plików do uporządkowania w: {}".format(TARGET_FOLDER)
        )

    unprocessed_files.sort(key=lambda item: (-item[1], item[0].name.casefold()))
    dated_files = [
        (file_path, index, file_date)
        for file_path, index, file_date in existing_named_files
    ]
    for index, (file_path, timestamp) in enumerate(
        unprocessed_files, start=highest_index + 1
    ):
        dated_files.append((file_path, index, datetime.fromtimestamp(timestamp)))

    jobs = []
    seen_destinations = set()
    for file_path, index, file_date in dated_files:
        month_folder = TARGET_FOLDER / "{}{}".format(
            MONTH_NAMES[file_date.month - 1], file_date.year
        )
        suffix = file_suffix(file_path)
        destination = month_folder / "{}_{}{}".format(
            index, file_date.strftime("%d-%m-%Y"), suffix
        )
        resolved_destination = destination.resolve()

        if resolved_destination in seen_destinations:
            raise FileExistsError(
                "Kilka plików ma tę samą nazwę docelową: {}".format(destination)
            )
        seen_destinations.add(resolved_destination)

        if month_folder.exists() and not month_folder.is_dir():
            raise NotADirectoryError(
                "Ścieżka folderu miesiąca jest już zajęta: {}".format(month_folder)
            )
        if destination.exists() and destination.resolve() != file_path.resolve():
            raise FileExistsError(
                "Plik docelowy już istnieje: {}".format(destination)
            )

        jobs.append((file_path, destination))

    return jobs


def process_files() -> None:
    jobs = prepare_jobs()
    print("Plan zmiany nazw i przeniesienia ({} plików):".format(len(jobs)))
    for source, destination in jobs:
        print(
            "{} -> {}\\{}".format(
                source.name, destination.parent.name, destination.name
            )
        )

    confirmation = input('Wpisz TAK, aby wykonać zmiany (cokolwiek innego anuluje): ')
    if confirmation.strip().upper() != "TAK":
        print("Anulowano. Nie zmieniono nazw ani lokalizacji.")
        return

    month_folders = sorted({destination.parent for _, destination in jobs})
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
                    "Nie można usunąć pustego folderu {}: {}".format(
                        month_folder, cleanup_error
                    )
                )
        if rollback_errors:
            raise RuntimeError(
                "Operacja nie powiodła się, a cofnięcie części zmian również "
                "zakończyło się błędem: {}".format("; ".join(rollback_errors))
            ) from error
        raise

    print("Zmieniono nazwy i przeniesiono {} plików.".format(len(moved_files)))


if __name__ == "__main__":
    process_files()
