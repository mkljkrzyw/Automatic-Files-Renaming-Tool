"""Rename two selected Explorer files using their modification dates."""

from datetime import datetime
from pathlib import Path
from threading import Lock, Thread
from time import sleep
from typing import Optional, Tuple

import pyautogui
from pynput import keyboard


# Replace these with the full paths of the first two files, in the same order
# they will appear at FILE_ROW_POINT as you scroll through Explorer. Sort
# Explorer by DATE_SOURCE so renaming does not reorder the remaining test files.
TEST_FILES = [
    Path(r"C:\UZUPELNIJ\plik1.ext"),
    Path(r"C:\UZUPELNIJ\plik2.ext"),
]

# Set these screen coordinates after opening the folder in File Explorer:
# - FILE_ROW_POINT: center of the file row to select.
# - PROPERTIES_MENU_POINT: position of "Properties" in the right-click menu.
FILE_ROW_POINT: Optional[Tuple[int, int]] = None
PROPERTIES_MENU_POINT: Optional[Tuple[int, int]] = None

# Negative values scroll down; adjust this to move to the next file row.
SCROLL_AMOUNT = -1

# Choose "modified" or "created". Windows file Properties uses these same dates.
DATE_SOURCE = "modified"
START_INDEX = 1
MAX_FILES_PER_RUN = 2
PROPERTIES_WAIT_SECONDS = 1.5
RENAME_WAIT_SECONDS = 0.5

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.25

_batch_lock = Lock()


def prepare_jobs():
    if len(TEST_FILES) != MAX_FILES_PER_RUN:
        raise ValueError("Ustaw dokładnie dwa pliki w TEST_FILES.")
    if FILE_ROW_POINT is None or PROPERTIES_MENU_POINT is None:
        raise ValueError(
            "Ustaw FILE_ROW_POINT i PROPERTIES_MENU_POINT na współrzędne ekranu."
        )
    if DATE_SOURCE not in ("modified", "created"):
        raise ValueError('DATE_SOURCE musi mieć wartość "modified" albo "created".')

    jobs = []
    seen_paths = set()
    for index, file_path in enumerate(TEST_FILES, start=START_INDEX):
        if not file_path.is_file():
            raise FileNotFoundError("Nie znaleziono pliku: {}".format(file_path))
        resolved_path = file_path.resolve()
        if resolved_path in seen_paths:
            raise ValueError("TEST_FILES zawiera ten sam plik więcej niż raz.")
        seen_paths.add(resolved_path)

        stat = file_path.stat()
        timestamp = stat.st_mtime if DATE_SOURCE == "modified" else stat.st_ctime
        file_date = datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d")
        new_name = "{}_{}".format(index, file_date)
        destination = file_path.with_name(new_name + file_path.suffix)
        if destination.exists() and destination.resolve() != resolved_path:
            raise FileExistsError("Plik docelowy już istnieje: {}".format(destination))
        jobs.append((file_path, new_name, file_date))

    return jobs


def process_test_files():
    jobs = prepare_jobs()
    print("Otwórz folder tych plików w Eksploratorze i ustaw go na wierzchu.")

    for file_path, new_name, file_date in jobs:
        # Select the row, then open its context menu and Properties.
        pyautogui.click(FILE_ROW_POINT)
        pyautogui.rightClick(FILE_ROW_POINT)
        pyautogui.click(PROPERTIES_MENU_POINT)
        sleep(PROPERTIES_WAIT_SECONDS)

        # Read the selected date from filesystem metadata; the Properties dialog
        # is opened for visual confirmation because its date labels aren't copyable.
        print("{} -> data {} -> {}".format(file_path.name, file_date, new_name))
        pyautogui.hotkey("alt", "f4")
        sleep(RENAME_WAIT_SECONDS)

        # Explorer's F2 selects the filename (normally excluding its extension).
        pyautogui.press("f2")
        pyautogui.write(new_name, interval=0.03)
        pyautogui.press("enter")
        sleep(RENAME_WAIT_SECONDS)

        # Scroll after each file; tune SCROLL_AMOUNT to align the next row.
        pyautogui.moveTo(FILE_ROW_POINT)
        pyautogui.scroll(SCROLL_AMOUNT)

    print("Zakończono test dwóch plików.")


def on_press(key):
    if getattr(key, "char", None) == "0":
        if _batch_lock.acquire(blocking=False):
            def run_batch():
                try:
                    process_test_files()
                finally:
                    _batch_lock.release()

            Thread(target=run_batch, daemon=False).start()
    elif key == keyboard.Key.esc:
        print("Zamykanie nasłuchiwania klawiatury.")
        return False


if __name__ == "__main__":
    print("Gotowe. Naciśnij 0, aby przetestować dokładnie dwa pliki; Esc kończy.")
    with keyboard.Listener(on_press=on_press) as listener:
        listener.join()