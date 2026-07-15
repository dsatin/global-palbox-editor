#!/usr/bin/env python3
"""Converts a Palworld storage save to JSON.

Supports PlZ (zlib, through Palworld 0.5) and PlM (Oodle, Palworld 0.6+)
save files.
"""

import argparse
import json
import sys
from pathlib import Path

import ooz
from palworld_save_tools.gvas import GvasFile
from palworld_save_tools.json_tools import CustomEncoder
from palworld_save_tools.palsav import decompress_sav_to_gvas as decompress_plz_sav
from palworld_save_tools.paltypes import PALWORLD_CUSTOM_PROPERTIES, PALWORLD_TYPE_HINTS


PROJECT_ROOT = Path(__file__).resolve().parent
OUTPUT_DIRECTORY = PROJECT_ROOT / "converted"


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Converts a Palworld .sav file to JSON."
    )
    parser.add_argument(
        "input_file",
        nargs="?",
        type=Path,
        default=PROJECT_ROOT / "GlobalPalBox.sav",
        help="SAV file to convert (default: GlobalPalBox.sav in the project root).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrites the destination JSON when it already exists.",
    )
    return parser.parse_args()


def decompress_sav_to_gvas(data: bytes) -> bytes:
    """Decompresses PlZ (zlib) and PlM (Oodle) saves into a GVAS payload."""
    if len(data) < 12:
        raise ValueError("incomplete .sav file: header is shorter than 12 bytes")

    uncompressed_size = int.from_bytes(data[0:4], byteorder="little")
    compressed_size = int.from_bytes(data[4:8], byteorder="little")
    magic = data[8:11]
    save_type = data[11]

    if magic == b"PlM":
        if save_type != 0x31:
            raise ValueError(f"invalid PlM header: save type {save_type:#x}")
        if compressed_size != len(data) - 12:
            raise ValueError(
                "invalid compressed size: "
                f"expected {compressed_size}, found {len(data) - 12}"
            )
        raw_gvas = ooz.decompress(data[12:], uncompressed_size)
        if len(raw_gvas) != uncompressed_size:
            raise ValueError(
                "invalid decompressed size: "
                f"expected {uncompressed_size}, found {len(raw_gvas)}"
            )
        return raw_gvas

    raw_gvas, _ = decompress_plz_sav(data)
    return raw_gvas


def convert_sav_to_json(input_file: Path, output_file: Path) -> None:
    print(f"Converting {input_file} to JSON, saving to {output_file}")
    print("Decompressing sav file")
    raw_gvas = decompress_sav_to_gvas(input_file.read_bytes())
    print("Loading GVAS file")
    gvas_file = GvasFile.read(raw_gvas, PALWORLD_TYPE_HINTS, PALWORLD_CUSTOM_PROPERTIES)
    print(f"Writing JSON to {output_file}")
    with output_file.open("w", encoding="utf-8") as file:
        json.dump(gvas_file.dump(), file, indent="\t", cls=CustomEncoder, allow_nan=True)


def main() -> int:
    args = parse_arguments()
    input_file = args.input_file.resolve()

    if input_file.suffix.lower() != ".sav":
        print("Error: the input file must use the .sav extension.", file=sys.stderr)
        return 2
    if not input_file.is_file():
        print(f"Error: file not found: {input_file}", file=sys.stderr)
        return 2

    OUTPUT_DIRECTORY.mkdir(exist_ok=True)
    output_file = OUTPUT_DIRECTORY / f"{input_file.stem}.json"

    if output_file.exists() and not args.force:
        print(
            f"Error: output file already exists: {output_file}. "
            "Use --force to overwrite it.",
            file=sys.stderr,
        )
        return 2

    try:
        convert_sav_to_json(input_file, output_file)
    except Exception as error:
        print(f"Error converting save: {error}", file=sys.stderr)
        return 1

    print(f"Conversion completed: {output_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
