import argparse
import logging
import subprocess
import sys
from pathlib import Path

KCC_EXE = r"c:\kcc\kcc_cli_c2e_13.0.4.exe"
DEFAULT_OUTPUT_NAME = "kindle_scribe_mobis"
KCC_ARGS = [
    "--profile", "KS",
    "--manga-style",
    "--splitter", "2",
    "--cropping", "2",
    "--format", "MOBI",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)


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


def convert_folder_to_mobi(
    input_dir: Path,
    output_dir: Path | None = None,
    delete_cbz: bool = False,
    upscale: bool = False,
    force: bool = False,
) -> Path:
    """Run KCC CLI on every .cbz file in input_dir, skipping existing .mobi files unless force=True."""
    if not input_dir.is_dir():
        logging.error("Input path is not a valid directory: %s", input_dir)
        sys.exit(1)

    if output_dir is None:
        output_dir = input_dir / DEFAULT_OUTPUT_NAME

    output_dir.mkdir(parents=True, exist_ok=True)
    logging.info("KCC output folder ready: %s", output_dir.resolve())

    cbz_files = sorted(
        p for p in input_dir.iterdir()
        if p.is_file() and p.suffix.lower() == ".cbz"
    )

    if not cbz_files:
        logging.warning("No .cbz files found in '%s'.", input_dir.resolve())
        return output_dir

    total = len(cbz_files)
    logging.info("Found %d .cbz file(s) in '%s'. Starting KCC conversion...", total, input_dir.resolve())
    print_progress_bar(0, total)

    succeeded = 0
    skipped = 0
    failed = 0
    deleted = 0

    for idx, cbz_path in enumerate(cbz_files, start=1):
        expected_mobi = output_dir / f"{cbz_path.stem}.mobi"

        if not force and expected_mobi.exists():
            skipped += 1
            logging.info("[%d/%d] Skipping '%s' ('%s' already exists).", idx, total, cbz_path.name, expected_mobi.name)
            if delete_cbz:
                cbz_path.unlink()
                deleted += 1
                logging.info("Deleted intermediate CBZ: %s", cbz_path.name)
            print_progress_bar(idx, total)
            continue

        if force and expected_mobi.exists():
            logging.info("[%d/%d] Overwriting existing '%s' (--force enabled).", idx, total, expected_mobi.name)

        cmd = [KCC_EXE, *KCC_ARGS]
        if upscale:
            cmd.append("--upscale")
        cmd.extend(["--output", str(output_dir), str(cbz_path)])

        logging.info("[%d/%d] Running KCC on '%s'", idx, total, cbz_path.name)
        try:
            subprocess.run(cmd, check=True)
            succeeded += 1
            if delete_cbz:
                cbz_path.unlink()
                deleted += 1
                logging.info("Deleted intermediate CBZ: %s", cbz_path.name)
        except FileNotFoundError:
            print()  # Newline before exiting
            logging.error("Executable not found: '%s'. Aborting.", KCC_EXE)
            sys.exit(1)
        except subprocess.CalledProcessError as exc:
            failed += 1
            logging.error("KCC failed on '%s' (exit code %d). Keeping CBZ.", cbz_path.name, exc.returncode)

        print_progress_bar(idx, total)

    print()  # Newline after progress bar

    logging.info(
        "KCC conversion finished! Converted: %d | Skipped: %d | Failed: %d | Deleted CBZs: %d",
        succeeded,
        skipped,
        failed,
        deleted,
    )
    return output_dir


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run KCC CLI on all .cbz files in a given folder."
    )
    parser.add_argument("input_folder", type=Path, help="Folder containing .cbz files")
    parser.add_argument(
        "-o", "--output",
        dest="output_dir",
        type=Path,
        default=None,
        help=f"Output folder for converted MOBI files (default: <input_folder>/{DEFAULT_OUTPUT_NAME})",
    )
    parser.add_argument(
        "--delete-cbz",
        action="store_true",
        help="Delete each .cbz file after its .mobi is converted (or already exists)",
    )
    parser.add_argument(
        "--upscale",
        action="store_true",
        help="Enable KCC --upscale option (disabled by default)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing .mobi files in the output folder",
    )
    args = parser.parse_args()

    convert_folder_to_mobi(
        args.input_folder,
        output_dir=args.output_dir,
        delete_cbz=args.delete_cbz,
        upscale=args.upscale,
        force=args.force,
    )
