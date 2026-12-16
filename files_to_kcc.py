import argparse
from pathlib import Path

from cbz_to_kcc import DEFAULT_OUTPUT_NAME as KCC_DEFAULT_OUTPUT_NAME
from cbz_to_kcc import convert_folder_to_mobi
from generate_cbz import DEFAULT_OUTPUT_NAME as CBZ_DEFAULT_OUTPUT_NAME
from generate_cbz import AuthorName, SeriesName, process_input_folder


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run CBZ packaging and then convert all generated .cbz files with KCC."
    )
    parser.add_argument("input_folder", type=Path, help="Path to the input folder")
    parser.add_argument(
        "-o", "--output",
        dest="output_dir",
        type=Path,
        default=None,
        help=f"Output folder for generated .cbz files (default: <input_folder>/{CBZ_DEFAULT_OUTPUT_NAME})",
    )
    parser.add_argument(
        "--kcc-output",
        dest="kcc_output_dir",
        type=Path,
        default=None,
        help=f"Output folder for converted MOBI files (default: <cbz_output>/{KCC_DEFAULT_OUTPUT_NAME})",
    )
    parser.add_argument(
        "--delete-cbz",
        action="store_true",
        help="Delete intermediate .cbz files after KCC conversion",
    )
    parser.add_argument(
        "--upscale",
        action="store_true",
        help="Enable KCC --upscale option (disabled by default)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing .cbz and .mobi files",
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
    args = parser.parse_args()

    output_folder = process_input_folder(
        input_dir=args.input_folder,
        output_dir=args.output_dir,
        series_name=args.SeriesName,
        author_name=args.AuthorName,
        force=args.force,
    )
    convert_folder_to_mobi(
        output_folder,
        output_dir=args.kcc_output_dir,
        delete_cbz=args.delete_cbz,
        upscale=args.upscale,
        force=args.force,
    )


if __name__ == "__main__":
    main()
