import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import main


class FileOrganizationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_file(self, name, timestamp):
        file_path = self.folder / name
        file_path.write_bytes(b"test data")
        file_timestamp = timestamp.timestamp()
        os.utime(file_path, (file_timestamp, file_timestamp))
        return file_path

    def test_build_plan_preserves_existing_numbers_and_sorts_new_files(self):
        self.create_file("1_2026-01-03.jpg", datetime(2026, 1, 3, 12))
        self.create_file("2_2026-01-02.jpg", datetime(2026, 1, 2, 12))
        self.create_file("newest.tar.gz", datetime(2026, 1, 10, 12))
        self.create_file("older.txt", datetime(2025, 12, 31, 12))

        jobs = main.build_plan(self.folder)
        planned = {
            source.name: destination.relative_to(self.folder).as_posix()
            for source, destination in jobs
        }

        self.assertEqual(
            planned,
            {
                "1_2026-01-03.jpg": "January2026/1_03-01-2026.jpg",
                "2_2026-01-02.jpg": "January2026/2_02-01-2026.jpg",
                "newest.tar.gz": "January2026/3_10-01-2026.tar.gz",
                "older.txt": "December2025/4_31-12-2025.txt",
            },
        )

    def test_dry_run_leaves_files_untouched(self):
        source = self.create_file("photo.jpg", datetime(2026, 5, 4, 12))

        with patch("sys.stdout"):
            result = main.main(["--folder", str(self.folder), "--dry-run"])

        self.assertEqual(result, 0)
        self.assertTrue(source.is_file())
        self.assertFalse((self.folder / "May2026").exists())

    def test_destination_conflict_is_detected_before_changes(self):
        source = self.create_file("photo.jpg", datetime(2026, 5, 4, 12))
        month_folder = self.folder / "May2026"
        month_folder.mkdir()
        destination = month_folder / "1_04-05-2026.jpg"
        destination.write_bytes(b"existing file")

        with self.assertRaises(FileExistsError):
            main.build_plan(self.folder)

        self.assertTrue(source.is_file())
        self.assertEqual(destination.read_bytes(), b"existing file")

    def test_failed_move_rolls_back_files_and_created_folders(self):
        first = self.create_file("january.jpg", datetime(2026, 1, 10, 12))
        second = self.create_file("december.jpg", datetime(2025, 12, 10, 12))
        jobs = main.build_plan(self.folder)
        original_rename = Path.rename

        def fail_on_second_file(path, target):
            if path == second:
                raise OSError("simulated move failure")
            return original_rename(path, target)

        with patch.object(Path, "rename", fail_on_second_file):
            with self.assertRaisesRegex(OSError, "simulated move failure"):
                main.apply_plan(jobs)

        self.assertTrue(first.is_file())
        self.assertTrue(second.is_file())
        self.assertFalse((self.folder / "January2026").exists())
        self.assertFalse((self.folder / "December2025").exists())


if __name__ == "__main__":
    unittest.main()
