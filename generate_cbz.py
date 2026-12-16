import argparse
import logging
import re
import shutil
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

# Default metadata variables (can also be overridden via --SeriesName and --AuthorName)
SeriesName = "Your Series Name"
AuthorName = "AuthorName"
DEFAULT_OUTPUT_NAME = "output"

# Set to True to extract all archives directly under <output_dir>/<main_folder>/<archive_name>/
# Set to False to preserve nested subfolder paths: <output_dir>/<main_folder>/<nested>/<archive_name>/
FLATTEN_TO_MAIN_FOLDER = False
SUPPORTED_EXTENSIONS = {".zip", ".cbz"}

VOLUME_PATTERN = re.compile(r"^Volume (\d+)$", re.IGNORECASE)
CHAPTERS_PATTERN = re.compile(r"^Chapters?(?:\s+(\d+)-(\d+))?$", re.IGNORECASE)
PREFIXED_VOLUME_PATTERN = re.compile(r"^.+?\s*-\s*Volume\s+(\d+)$", re.IGNORECASE)
PREFIXED_CHAPTER_PATTERN = re.compile(r"^.+?\s*-\s*Chapter\s+(\d+)$", re.IGNORECASE)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)


def safe_extract(archive_path: Path, dest_dir: Path) -> None:
    """Extract a zip/cbz archive into dest_dir while guarding against path traversal."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    resolved_dest = dest_dir.resolve()

    with zipfile.ZipFile(archive_path, "r") as zf:
        for member in zf.infolist():
            target_path = (resolved_dest / member.filename).resolve()
            if not target_path.is_relative_to(resolved_dest):
                raise ValueError(f"Unsafe path in archive {archive_path}: {member.filename}")
        zf.extractall(resolved_dest)


def build_comic_info_xml(
    series_name: str,
    author_name: str,
    title: str,
    volume_number: int | None = None,
    number: int | None = None,
) -> str:
    """Build ComicInfo.xml content as a string."""
    lines = [
        '<?xml version="1.0"?>',
        "<ComicInfo>",
        f"  <Series>{xml_escape(series_name)}</Series>",
    ]
    if volume_number is not None:
        lines.append(f"  <Volume>{volume_number}</Volume>")
    if number is not None:
        lines.append(f"  <Number>{number}</Number>")
    lines.extend([
        f"  <Title>{xml_escape(title)}</Title>",
        f"  <Writer>{xml_escape(author_name)}</Writer>",
        "</ComicInfo>",
    ])
    return "\n".join(lines) + "\n"


def write_comic_info(
    dest_dir: Path,
    series_name: str,
    author_name: str,
    title: str,
    volume_number: int | None = None,
    number: int | None = None,
) -> None:
    """Create ComicInfo.xml inside the given top-level output folder."""
    xml_content = build_comic_info_xml(
        series_name=series_name,
        author_name=author_name,
        title=title,
        volume_number=volume_number,
        number=number,
    )
    (dest_dir / "ComicInfo.xml").write_text(xml_content, encoding="utf-8")


def sanitize_filename(name: str) -> str:
    """Remove characters that are invalid in Windows filenames."""
    return re.sub(r'[<>:"/\\|?*]', "_", name)


def create_cbz_from_folder(folder_dir: Path, cbz_path: Path) -> None:
    """Zip all contents of folder_dir into a temporary .zip, then rename to .cbz."""
    temp_zip = cbz_path.with_suffix(".zip")
    with zipfile.ZipFile(temp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in sorted(folder_dir.rglob("*")):
            if item.is_file():
                zf.write(item, arcname=item.relative_to(folder_dir))
    if cbz_path.exists():
        cbz_path.unlink()
    temp_zip.rename(cbz_path)


def print_progress_bar(current: int, total: int, bar_length: int = 40) -> None:
    """Render a simple in-place terminal progress bar."""
    if total == 0:
        return
    fraction = current / total
    filled = int(bar_length * fraction)
    bar = "█" * filled + "-" * (bar_length - filled)
    percent = fraction * 100
    sys.stdout.write(f"\rProgress: |{bar}| {percent:5.1f}% ({current}/{total})")
    sys.stdout.flush()


def parse_cbz_metadata(stem: str, series_name: str) -> tuple[str, int | None, int | None]:
    """Infer (title, volume_number, number) from an existing .cbz filename stem."""
    prefixed_vol = PREFIXED_VOLUME_PATTERN.match(stem)
    if prefixed_vol:
        vol_num = int(prefixed_vol.group(1))
        return f"{series_name} - Volume {vol_num}", vol_num, None

    prefixed_chap = PREFIXED_CHAPTER_PATTERN.match(stem)
    if prefixed_chap:
        chap_num = int(prefixed_chap.group(1))
        return f"{series_name} - Chapter {chap_num}", None, chap_num

    vol_match = re.search(r"Volume\s+(\d+)", stem, re.IGNORECASE)
    if vol_match:
        vol_num = int(vol_match.group(1))
        return f"{series_name} - Volume {vol_num}", vol_num, None

    chap_range_match = re.search(r"Chapters?\s+(\d+)-(\d+)", stem, re.IGNORECASE)
    if chap_range_match:
        x_val, y_val = chap_range_match.group(1), chap_range_match.group(2)
        return f"{series_name} - Chapters {x_val}-{y_val}", None, int(y_val)

    if re.search(r"Chapters?\b", stem, re.IGNORECASE):
        return f"{series_name} - Chapters", None, None

    return stem, None, None


def tag_existing_cbz_files(
    input_dir: Path,
    output_dir: Path | None = None,
    series_name: str = SeriesName,
    author_name: str = AuthorName,
    force: bool = False,
) -> Path:
    """Inject ComicInfo.xml into existing .cbz files in input_dir and save to output_dir."""
    if not input_dir.is_dir():
        logging.error("Input path is not a valid directory: %s", input_dir)
        sys.exit(1)

    if output_dir is None:
        output_dir = input_dir / DEFAULT_OUTPUT_NAME

    output_dir.mkdir(parents=True, exist_ok=True)
    logging.info("Output folder ready: %s", output_dir.resolve())

    cbz_files = sorted(
        p for p in input_dir.iterdir()
        if p.is_file() and p.suffix.lower() == ".cbz"
    )

    if not cbz_files:
        logging.warning("No .cbz files found in '%s'.", input_dir.resolve())
        return output_dir

    total = len(cbz_files)
    logging.info("Found %d existing .cbz file(s) to tag.", total)
    print_progress_bar(0, total)

    tagged = 0
    skipped = 0
    failed = 0

    for idx, cbz_path in enumerate(cbz_files, start=1):
        dest_cbz = output_dir / cbz_path.name
        if not force and dest_cbz.exists():
            skipped += 1
            logging.info("Skipping '%s' (already exists in output).", cbz_path.name)
            print_progress_bar(idx, total)
            continue

        title, volume_number, number = parse_cbz_metadata(cbz_path.stem, series_name)
        xml_content = build_comic_info_xml(
            series_name=series_name,
            author_name=author_name,
            title=title,
            volume_number=volume_number,
            number=number,
        )

        temp_zip = dest_cbz.with_suffix(".zip")
        try:
            with zipfile.ZipFile(cbz_path, "r") as zin:
                has_comic_info = any(
                    item.filename.lower() == "comicinfo.xml" for item in zin.infolist()
                )
                if has_comic_info and not force:
                    skipped += 1
                    logging.info(
                        "Skipping '%s' (already contains ComicInfo.xml; use --force to overwrite).",
                        cbz_path.name,
                    )
                    print_progress_bar(idx, total)
                    continue

                with zipfile.ZipFile(temp_zip, "w") as zout:
                    for item in zin.infolist():
                        if item.filename.lower() == "comicinfo.xml":
                            continue
                        zout.writestr(item, zin.read(item.filename))
                    zout.writestr("ComicInfo.xml", xml_content.encode("utf-8"))

            if dest_cbz.exists():
                dest_cbz.unlink()
            temp_zip.rename(dest_cbz)
            tagged += 1
            logging.info("Tagged '%s' (Title='%s')", dest_cbz.name, title)
        except (zipfile.BadZipFile, OSError) as exc:
            failed += 1
            logging.warning("Failed to tag '%s': %s", cbz_path.name, exc)
            if temp_zip.exists():
                temp_zip.unlink()

        print_progress_bar(idx, total)

    print()  # Newline after progress bar
    logging.info("Done! Tagged: %d | Skipped: %d | Failed: %d", tagged, skipped, failed)
    return output_dir


def process_input_folder(
    input_dir: Path,
    output_dir: Path | None = None,
    series_name: str = SeriesName,
    author_name: str = AuthorName,
    flatten: bool = FLATTEN_TO_MAIN_FOLDER,
    force: bool = False,
) -> Path:
    """Extract archives, copy non-archive files, write ComicInfo.xml, package .cbz files, and return output folder."""
    logging.info("Scanning input folder: %s", input_dir.resolve())
    logging.info("Using SeriesName='%s', AuthorName='%s'", series_name, author_name)

    if not input_dir.is_dir():
        logging.error("Input path is not a valid directory: %s", input_dir)
        sys.exit(1)

    if output_dir is None:
        output_dir = input_dir / DEFAULT_OUTPUT_NAME

    output_dir.mkdir(parents=True, exist_ok=True)
    resolved_output = output_dir.resolve()
    logging.info("Output folder ready: %s", resolved_output)

    all_subfolders = [
        p for p in sorted(input_dir.iterdir())
        if p.is_dir() and p.resolve() != resolved_output
    ]

    # Each entry: (folder_path, title, volume_number_or_None, number_or_None)
    valid_folders: list[tuple[Path, str, int | None, int | None]] = []
    skipped_folders: list[str] = []

    for folder in all_subfolders:
        vol_match = VOLUME_PATTERN.match(folder.name)
        prefixed_vol_match = PREFIXED_VOLUME_PATTERN.match(folder.name)
        prefixed_chap_match = PREFIXED_CHAPTER_PATTERN.match(folder.name)
        chap_match = CHAPTERS_PATTERN.match(folder.name)

        if vol_match:
            vol_num = int(vol_match.group(1))
            title = f"{series_name} - Volume {vol_num}"
            valid_folders.append((folder, title, vol_num, None))
        elif prefixed_vol_match:
            vol_num = int(prefixed_vol_match.group(1))
            title = f"{series_name} - Volume {vol_num}"
            valid_folders.append((folder, title, vol_num, None))
        elif prefixed_chap_match:
            chap_num = int(prefixed_chap_match.group(1))
            title = f"{series_name} - Chapter {chap_num}"
            valid_folders.append((folder, title, None, chap_num))
        elif chap_match:
            x_val, y_val = chap_match.group(1), chap_match.group(2)
            if x_val is not None and y_val is not None:
                title = f"{series_name} - Chapters {x_val}-{y_val}"
                number = int(y_val)
            else:
                title = f"{series_name} - Chapters"
                number = None
            valid_folders.append((folder, title, None, number))
        else:
            skipped_folders.append(folder.name)
            logging.warning(
                "Skipping folder '%s' (expected 'Volume XXX', 'Chapter(s)', 'Chapter(s) x-y', '<name> - Volume X', or '<name> - Chapter X').",
                folder.name,
            )

    logging.info("Valid folder(s): %d | Skipped (invalid name): %d", len(valid_folders), len(skipped_folders))

    folders_to_process: list[tuple[Path, str, int | None, int | None]] = []
    skipped_existing_cbz = 0

    for main_folder, title, volume_number, number in valid_folders:
        cbz_name = f"{sanitize_filename(title)}.cbz"
        cbz_path = output_dir / cbz_name
        if not force and cbz_path.exists():
            skipped_existing_cbz += 1
            logging.info("Skipping '%s' ('%s' already exists).", main_folder.name, cbz_name)
            continue
        folders_to_process.append((main_folder, title, volume_number, number))

    extract_tasks: list[tuple[Path, Path]] = []
    copy_tasks: list[tuple[Path, Path]] = []

    for main_folder, title, volume_number, number in folders_to_process:
        target_main_dir = output_dir / main_folder.name
        target_main_dir.mkdir(exist_ok=True)

        write_comic_info(
            dest_dir=target_main_dir,
            series_name=series_name,
            author_name=author_name,
            title=title,
            volume_number=volume_number,
            number=number,
        )
        logging.info("Created ComicInfo.xml in '%s' (Title='%s')", target_main_dir, title)

        for file_path in sorted(main_folder.rglob("*")):
            if not file_path.is_file():
                continue

            if file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                if flatten:
                    extract_dir = target_main_dir / file_path.stem
                else:
                    rel_parent = file_path.parent.relative_to(main_folder)
                    extract_dir = target_main_dir / rel_parent / file_path.stem
                extract_tasks.append((file_path, extract_dir))
            else:
                rel_path = file_path.relative_to(main_folder)
                if rel_path.as_posix().lower() == "comicinfo.xml":
                    logging.info("Skipping existing ComicInfo.xml in '%s' (using generated XML).", main_folder.name)
                    continue
                copy_dest = target_main_dir / rel_path
                copy_tasks.append((file_path, copy_dest))

    total_extract = len(extract_tasks)
    extracted_count = 0
    failed_count = 0

    if total_extract == 0:
        logging.info("No .zip or .cbz files to extract.")
    else:
        logging.info("Found %d archive(s) to extract.", total_extract)
        print_progress_bar(0, total_extract)

        for idx, (archive_path, extract_dir) in enumerate(extract_tasks, start=1):
            try:
                logging.info("Extracting: %s -> %s", archive_path.name, extract_dir)
                safe_extract(archive_path, extract_dir)
                extracted_count += 1
            except (zipfile.BadZipFile, ValueError) as exc:
                failed_count += 1
                logging.warning("Skipped '%s': %s", archive_path, exc)
            print_progress_bar(idx, total_extract)

        print()  # Newline after progress bar

    total_copy = len(copy_tasks)
    copied_count = 0

    if total_copy > 0:
        logging.info("Found %d non-archive file(s) to copy.", total_copy)
        print_progress_bar(0, total_copy)

        for idx, (src_file, dest_file) in enumerate(copy_tasks, start=1):
            try:
                dest_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_file, dest_file)
                copied_count += 1
            except OSError as exc:
                failed_count += 1
                logging.warning("Failed to copy '%s': %s", src_file, exc)
            print_progress_bar(idx, total_copy)

        print()  # Newline after progress bar

    if folders_to_process:
        logging.info("Packaging %d folder(s) into .cbz...", len(folders_to_process))
        print_progress_bar(0, len(folders_to_process))

        for idx, (main_folder, title, _, _) in enumerate(folders_to_process, start=1):
            target_main_dir = output_dir / main_folder.name
            cbz_name = f"{sanitize_filename(title)}.cbz"
            cbz_path = output_dir / cbz_name

            create_cbz_from_folder(target_main_dir, cbz_path)
            logging.info("Created CBZ: %s", cbz_path.name)
            shutil.rmtree(target_main_dir)
            logging.info("Deleted temporary folder: %s", target_main_dir.name)
            print_progress_bar(idx, len(folders_to_process))

        print()  # Newline after progress bar

    logging.info(
        "Done! Extracted %d/%d archive(s), copied %d/%d file(s), skipped %d existing CBZ(s) in '%s'.",
        extracted_count,
        total_extract,
        copied_count,
        total_copy,
        skipped_existing_cbz,
        output_dir,
    )
    if failed_count:
        logging.warning("Encountered %d error(s) during extraction/copying.", failed_count)

    if skipped_folders:
        print(
            "\nSkipped folders (invalid naming convention — expected 'Volume XXX', 'Chapter(s)', "
            "'Chapter(s) x-y', '<name> - Volume X', or '<name> - Chapter X'):"
        )
        for name in skipped_folders:
            print(f"  - {name}")
    else:
        print("\nAll top-level folders matched the naming convention.")

    return output_dir


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Package 'Volume XXX' / 'Chapter(s)' folders into .cbz with ComicInfo.xml, or tag existing .cbz files."
    )
    parser.add_argument("input_folder", type=Path, help="Path to the input folder")
    parser.add_argument(
        "-o", "--output",
        dest="output_dir",
        type=Path,
        default=None,
        help=f"Output folder for generated .cbz files (default: <input_folder>/{DEFAULT_OUTPUT_NAME})",
    )
    parser.add_argument(
        "--SeriesName",
        dest="SeriesName",
        default=SeriesName,
        help="Series name for ComicInfo.xml (overrides script default)",
    )
    parser.add_argument(
        "--AuthorName",
        dest="AuthorName",
        default=AuthorName,
        help="Author/Writer name for ComicInfo.xml (overrides script default)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing .cbz files in the output folder",
    )
    parser.add_argument(
        "--tag-existing",
        action="store_true",
        help="Instead of packaging folders, add ComicInfo.xml to existing .cbz files in input_folder",
    )
    args = parser.parse_args()

    if args.tag_existing:
        tag_existing_cbz_files(
            input_dir=args.input_folder,
            output_dir=args.output_dir,
            series_name=args.SeriesName,
            author_name=args.AuthorName,
            force=args.force,
        )
    else:
        process_input_folder(
            input_dir=args.input_folder,
            output_dir=args.output_dir,
            series_name=args.SeriesName,
            author_name=args.AuthorName,
            force=args.force,
        )
