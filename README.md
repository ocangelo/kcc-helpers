# kcc_helpers

> [!WARNING]
> **AI-GENERATED CODE DISCLAIMER**
>
> **All scripts, documentation, and configurations in this repository were 100% AI-generated** to help organize, tag, package, and batch-convert manga archives for Kindle devices using [Kindle Comic Converter (KCC)](https://github.com/ciromattia/kcc).
>
> Please review the code and test on a **copy** of your files before running it on your library—especially when using destructive flags like `--delete-cbz` or `--force`. Provided as-is with no warranty.

---

A lightweight, standard-library-only Python toolkit whose main goal is to batch-merge loose manga chapters (individual image files, `.zip`, or `.cbz` archives) into single volume `.cbz` files with `ComicInfo.xml` metadata, and then batch-convert those `.cbz` volumes into a Kindle-compatible format (default `.mobi`) via the KCC CLI.

## Features

- **Automated `ComicInfo.xml` generation** — injects `<Series>`, `<Title>`, `<Writer>`, and `<Volume>` / `<Number>` tags based on folder or `.cbz` filename conventions.
- **Mixed input support** — extracts nested `.zip` and `.cbz` archives while copying loose image/folder files cleanly into the volume structure, or tags existing `.cbz` files directly with `--tag-existing`.
- **Automatic KCC cropping fallback** — detects KCC's `cropPageNumber` division-by-zero crash under `--cropping 2` and automatically retries with `--cropping 1` (and `--cropping 0` if needed).
- **Incremental & resumable** — automatically skips already-packaged `.cbz` and already-converted `.mobi` files unless `--force` is passed.
- **Optional cleanup** — delete intermediate `.cbz` files automatically after successful MOBI conversion with `--delete-cbz`.
- **Progress tracking** — terminal progress bars and step-by-step timestamped logging across extraction, packaging, and conversion.

---

## Repository Structure

| Script | Purpose |
| :--- | :--- |
| `generate_cbz.py` | Extracts `.zip`/`.cbz` archives and copies loose files from valid folders, generates `ComicInfo.xml`, and packages each folder into a separate `.cbz` volume (or tags existing `.cbz` files with `--tag-existing`). |
| `cbz_to_kcc.py` | Converts a single `.cbz` file or batch-converts all `.cbz` files in a folder into `.mobi` using the KCC CLI. |
| `files_to_kcc.py` | End-to-end pipeline that runs `generate_cbz.py` followed by `cbz_to_kcc.py`. |

> **Note:** Keep all three `.py` files in the same directory so `files_to_kcc.py` can import the other two modules.

---

## Prerequisites

1. **Python 3.10+** (uses union type hints and `Path.is_relative_to`).
2. **Kindle Comic Converter (KCC) CLI** (`kcc_cli_c2e_*.exe`) installed locally.
   - By default, `cbz_to_kcc.py` points to:
     ```python
     KCC_EXE = r"c:\kcc\kcc_cli_c2e_13.0.4.exe"
     ```
   - Update `KCC_EXE` at the top of `cbz_to_kcc.py` if your executable is in a different location or version.

---

## Expected Folder Structure & Metadata Rules

`generate_cbz.py` scans the **top-level subfolders** of your input directory (ignoring the output directory) using case-insensitive pattern matching:

```text
Your Manga Folder/
├── Volume 01/
│   ├── Chapter 001.cbz
│   └── Chapter 002.zip
├── Ao Ashi - Volume 2/
│   └── loose_pages/
│       ├── 001.jpg
│       └── 002.jpg
├── Ao Ashi - Chapter 350/
│   └── ...
├── Chapters 100-110/
│   ├── Chapter 100.cbz
│   └── ...
├── Chapters/
│   └── Chapter 111.cbz
└── Extras/                  <-- Skipped (does not match naming convention)
```

### `ComicInfo.xml` & Output Naming Rules

These same patterns are also used to parse existing `.cbz` filenames when running `generate_cbz.py --tag-existing`:

| Folder / `.cbz` Name Pattern (Case-Insensitive) | Output `.cbz` Filename *(package mode)* | `<Volume>` | `<Number>` | `<Title>` |
| :--- | :--- | :--- | :--- | :--- |
| `Volume XXX` | `SeriesName - Volume X.cbz` | `X` | *Omitted* | `SeriesName - Volume X` |
| `<string> - Volume X` | `SeriesName - Volume X.cbz` | `X` | *Omitted* | `SeriesName - Volume X` |
| `<string> - Chapter X` | `SeriesName - Chapter X.cbz` | *Omitted* | `X` | `SeriesName - Chapter X` |
| `Chapter x-y` / `Chapters x-y` | `SeriesName - Chapters x-y.cbz` | *Omitted* | `y` | `SeriesName - Chapters x-y` |
| `Chapter` / `Chapters` | `SeriesName - Chapters.cbz` | *Omitted* | *Omitted* | `SeriesName - Chapters` |
| *Anything else* | *Folder skipped* *(or fallback to filename stem in `--tag-existing` mode)* | — | — | — |

---

## Usage

### 1. Full Pipeline (`files_to_kcc.py`)

Runs extraction, XML tagging, `.cbz` packaging, and KCC `.mobi` conversion in one command:

```bash
python files_to_kcc.py "C:\Manga\Ao Ashi" --SeriesName "Ao Ashi" --AuthorName "Yugo Kobayashi"
```

With intermediate `.cbz` cleanup and upscaling enabled:

```bash
python files_to_kcc.py "C:\Manga\Ao Ashi" --SeriesName "Ao Ashi" --AuthorName "Yugo Kobayashi" --delete-cbz --upscale
```

#### Arguments (`files_to_kcc.py`)

| Flag | Description | Default |
| :--- | :--- | :--- |
| `input_folder` | Path to the manga root folder containing valid subfolders | *(Required)* |
| `-o`, `--output` | Output folder for intermediate `.cbz` files | `<input_folder>/output` |
| `--kcc-output` | Output folder for converted `.mobi` files | `<cbz_output>/kindle_scribe_mobis` |
| `--SeriesName` | Series name written to `ComicInfo.xml` | `"Your Series Name"` |
| `--AuthorName` | Writer/author name written to `ComicInfo.xml` | `"AuthorName"` |
| `--upscale` | Enable KCC's `--upscale` flag | Disabled |
| `--delete-cbz` | Delete each `.cbz` after its `.mobi` is converted (or already exists) | Disabled |
| `--force` | Overwrite existing `.cbz` and `.mobi` files | Disabled |

---

### 2. Packaging or Tagging Only (`generate_cbz.py`)

Creates tagged `.cbz` files from folders without running KCC:

```bash
python generate_cbz.py "C:\Manga\Ao Ashi" --SeriesName "Ao Ashi" --AuthorName "Yugo Kobayashi"
```

Or inject `ComicInfo.xml` into already-packaged `.cbz` files in a folder:

```bash
python generate_cbz.py "C:\Manga\Ao Ashi\existing_cbzs" --SeriesName "Ao Ashi" --AuthorName "Yugo Kobayashi" --tag-existing
```

#### Arguments (`generate_cbz.py`)

| Flag | Description | Default |
| :--- | :--- | :--- |
| `input_folder` | Path to the manga root folder (or folder of `.cbz` files with `--tag-existing`) | *(Required)* |
| `-o`, `--output` | Output folder for `.cbz` files | `<input_folder>/output` |
| `--SeriesName` | Series name written to `ComicInfo.xml` | `"Your Series Name"` |
| `--AuthorName` | Writer/author name written to `ComicInfo.xml` | `"AuthorName"` |
| `--tag-existing` | Add/update `ComicInfo.xml` on existing `.cbz` files instead of packaging folders | Disabled |
| `--force` | Overwrite existing `.cbz` files in the output folder | Disabled |

> **Script Config:** You can also change `FLATTEN_TO_MAIN_FOLDER = True` in `generate_cbz.py` if you want nested archives extracted directly under the volume folder instead of preserving subfolder nesting.

---

### 3. KCC Conversion Only (`cbz_to_kcc.py`)

Converts a single `.cbz` file or an existing folder of `.cbz` files using KCC CLI:

```bash
python cbz_to_kcc.py "C:\Manga\Ao Ashi\output"
```

Or target a single volume:

```bash
python cbz_to_kcc.py "C:\Manga\Ao Ashi\output\Ao Ashi - Volume 30.cbz"
```

#### Default KCC Settings & Cropping Fallback

By default, `cbz_to_kcc.py` runs KCC with these parameters (tuned for **Kindle Scribe** manga):

```text
--profile KS --format MOBI --manga-style --splitter 2 --cropping 2
```

If KCC crashes with the known `cropPageNumber` division-by-zero error under `--cropping 2`, the script automatically retries the file with `--cropping 1`, and falls back to `--cropping 0` if `--cropping 1` also fails.

Edit `KCC_ARGS` in `cbz_to_kcc.py` to change the Kindle profile (e.g., `KPW5`, `KO`) or output format (e.g., `EPUB`, `KFX`).

#### Arguments (`cbz_to_kcc.py`)

| Flag | Description | Default |
| :--- | :--- | :--- |
| `input_path` | Path to a `.cbz` file or a folder containing `.cbz` files | *(Required)* |
| `-o`, `--output` | Output folder for converted `.mobi` files | `<input_dir>/kindle_scribe_mobis` |
| `--upscale` | Enable KCC's `--upscale` flag | Disabled |
| `--delete-cbz` | Delete each `.cbz` after its `.mobi` is converted (or already exists) | Disabled |
| `--force` | Overwrite existing `.mobi` files | Disabled |
