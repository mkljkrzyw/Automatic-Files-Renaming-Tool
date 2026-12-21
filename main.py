"""Rename configured files using their modification dates."""

from datetime import datetime
from pathlib import Path
import re
from typing import List, Tuple


TARGET_FOLDER = Path(r"E:/prezenty/zdjecia do albumow")
DATE_SOURCE = "modified"
START_INDEX = 3

RENAMED_FILE_PATTERN = re.compile(r"^\d+_\d{4}-\d{2}-\d{2}$")


def prepare_jobs() -> List[Tuple[Path, Path]]:
    if not TARGET_FOLDER.is_dir():
        raise NotADirectoryError("Nie znaleziono folderu: {}".format(TARGET_FOLDER))
    if DATE_SOURCE not in ("modified", "created"):
        raise ValueError('DATE_SOURCE musi mieć wartość "modified" albo "created".')

    files = [
        path
        for path in TARGET_FOLDER.iterdir()
        if path.is_file() and not RENAMED_FILE_PATTERN.fullmatch(path.stem)
    ]
    if not files:
        raise FileNotFoundError(
            "Nie znaleziono nieprzetworzonych plików w: {}".format(TARGET_FOLDER)
        )

    dated_files = []
    for file_path in files:
        stat = file_path.stat()
        timestamp = stat.st_mtime if DATE_SOURCE == "modified" else stat.st_ctime
        dated_files.append((file_path, timestamp))
    dated_files.sort(key=lambda item: (-item[1], item[0].name.casefold()))

    jobs = []
    seen_destinations = set()

    for index, (file_path, timestamp) in enumerate(dated_files, start=START_INDEX):
        file_date = datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d")
        destination = file_path.with_name(
            "{}_{}{}".format(index, file_date, file_path.suffix)
        )
        resolved_destination = destination.resolve()

        if resolved_destination in seen_destinations:
            raise FileExistsError(
                "Kilka plików ma tę samą nazwę docelową: {}".format(destination)
            )
        seen_destinations.add(resolved_destination)

        if destination.exists() and destination.resolve() != file_path.resolve():
            raise FileExistsError(
                "Plik docelowy już istnieje: {}".format(destination)
            )

        jobs.append((file_path, destination))

    return jobs


def process_files() -> None:
    jobs = prepare_jobs()
    print("Plan zmiany nazw ({} plików):".format(len(jobs)))
    for source, destination in jobs:
        print("{} -> {}".format(source.name, destination.name))

    confirmation = input('Wpisz TAK, aby wykonać zmiany (cokolwiek innego anuluje): ')
    if confirmation.strip().upper() != "TAK":
        print("Anulowano. Nie zmieniono nazw.")
        return

    renamed = []
    try:
        for source, destination in jobs:
            if source.resolve() == destination.resolve():
                continue
            source.rename(destination)
            renamed.append((source, destination))
    except OSError as error:
        rollback_errors = []
        for source, destination in reversed(renamed):
            try:
                destination.rename(source)
            except OSError as rollback_error:
                rollback_errors.append(
                    "{} -> {}: {}".format(destination, source, rollback_error)
                )
        if rollback_errors:
            raise RuntimeError(
                "Zmiana nazw nie powiodła się, a cofnięcie części zmian również "
                "zakończyło się błędem: {}".format("; ".join(rollback_errors))
            ) from error
        raise

    print("Zakończono zmianę nazw.")


if __name__ == "__main__":
    process_files()
