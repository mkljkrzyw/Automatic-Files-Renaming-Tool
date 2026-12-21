# Automatic File Renaming Tool

A small command-line utility that renames files from their timestamps and organizes them into month-and-year folders.

## Features

- Builds a preview before changing anything.
- Supports a dry run with `--dry-run`.
- Uses modification time by default, or creation time with `--date-source created`.
- Sorts new files from newest to oldest and assigns sequential numbers.
- Names files in `number_DD-MM-YYYY` format while preserving their extensions.
- Creates folders such as `January2026` and moves files into the matching month.
- Recognizes files already named as `number_YYYY-MM-DD` or `number_DD-MM-YYYY`, preserving their numbers while normalizing their dates and moving them.
- Checks for destination conflicts before making changes and attempts to roll back if a move fails.
- Processes files in the selected folder only; it does not search recursively.

## Requirements

- Python 3.8 or newer
- No third-party Python packages

## Usage

Preview the planned changes without modifying files:

```powershell
py main.py --folder "C:\path\to\your\files" --dry-run
```

Run the tool and review the plan:

```powershell
py main.py --folder "C:\path\to\your\files"
```

Type `YES` when prompted to apply the changes. Any other response cancels the operation.

Use creation time instead of modification time:

```powershell
py main.py --folder "C:\path\to\your\files" --date-source created
```

Run `py main.py --help` to see all command-line options.

## Running tests

The test suite uses Python's standard library:

```powershell
py -m unittest discover -s tests -v
```

## Naming and organization

For example, a file with the index `3`, timestamp date `21 December 2026`, and extension `.jpg` becomes:

```text
December2026/3_21-12-2026.jpg
```

Files with multiple extensions, such as `.tar.gz`, keep the full extension chain. New files are ordered by the selected timestamp (newest first); ties are resolved by filename. Existing numbered files keep their indexes, and new indexes start after the highest existing one.

The tool reads only files directly inside the selected folder. It skips subfolders, including month folders. The `created` timestamp reflects the value provided by the operating system and may have platform-specific meaning.

## Safety notes

- Make a backup before organizing important files.
- The tool never intentionally overwrites an existing destination; a conflict stops the operation before changes are made.
- If an operation fails after some files have moved, the tool attempts to restore their original paths. A filesystem or permissions error can also prevent rollback, so check the reported paths if that happens.
- Files whose names match the supported numbered-date formats are treated as already indexed, even if they were not originally renamed by this tool.
