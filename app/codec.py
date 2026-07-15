"""Conversao entre GlobalPalStorage SAV e JSON."""

import json
import zlib
from pathlib import Path

import ooz
from palworld_save_tools.gvas import GvasFile
from palworld_save_tools.json_tools import CustomEncoder
from palworld_save_tools.paltypes import PALWORLD_CUSTOM_PROPERTIES, PALWORLD_TYPE_HINTS


def _header(data: bytes) -> tuple[int, int, bytes, int]:
    if len(data) < 12:
        raise ValueError("incomplete SAV file")
    return (
        int.from_bytes(data[0:4], "little"),
        int.from_bytes(data[4:8], "little"),
        data[8:11],
        data[11],
    )


def decompress(data: bytes) -> tuple[bytes, int]:
    raw_size, packed_size, magic, save_type = _header(data)
    payload = data[12:]
    if len(payload) != packed_size:
        raise ValueError("invalid compressed size")
    if magic == b"PlM" and save_type == 0x31:
        raw = ooz.decompress(payload, raw_size)
    elif magic == b"PlZ" and save_type in (0x31, 0x32):
        raw = zlib.decompress(payload)
        if save_type == 0x32 and len(raw) != raw_size:
            raw = zlib.decompress(raw)
    else:
        raise ValueError(f"unsupported SAV format: {magic!r}, type {save_type:#x}")
    if len(raw) != raw_size:
        raise ValueError("invalid decompressed size")
    return raw, save_type


def compress(raw: bytes, save_type: int) -> bytes:
    if save_type == 0x31:
        packed = ooz.compress(9, 4, raw, len(raw))
        magic = b"PlM"
    elif save_type == 0x32:
        packed = zlib.compress(raw)
        magic = b"PlZ"
    else:
        raise ValueError(f"unsupported save type: {save_type:#x}")
    return len(raw).to_bytes(4, "little") + len(packed).to_bytes(4, "little") + magic + bytes([save_type]) + packed


def sav_to_document(path: Path) -> tuple[dict, int]:
    raw, save_type = decompress(path.read_bytes())
    gvas = GvasFile.read(raw, PALWORLD_TYPE_HINTS, PALWORLD_CUSTOM_PROPERTIES)
    return gvas.dump(), save_type


def document_to_sav(document: dict, save_type: int, path: Path) -> None:
    gvas = GvasFile.load(document)
    path.write_bytes(compress(gvas.write(PALWORLD_CUSTOM_PROPERTIES), save_type))


def save_document(document: dict, path: Path) -> None:
    with path.open("w", encoding="utf-8") as file:
        json.dump(document, file, indent=2, cls=CustomEncoder, allow_nan=True)
