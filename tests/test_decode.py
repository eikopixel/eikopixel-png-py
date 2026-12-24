"""Strict decode: decode(), Png.decode(), the Png model and its errors."""

from __future__ import annotations

import random
import struct
import zlib

import pytest

import eikopixel_png


def sample_rgba(width: int, height: int) -> bytes:
    out = bytearray()
    for y in range(height):
        for x in range(width):
            out.extend((x * 17 % 256, y * 23 % 256, x ^ y, 255))
    return bytes(out)


def test_module_surface():
    assert eikopixel_png.__version__ == "0.1.0"
    assert set(eikopixel_png.__all__) == {
        "Chunk",
        "Ihdr",
        "Png",
        "PngError",
        "SIGNATURE",
        "Surface",
        "decode",
        "encode_rgba8",
        "encode_rgba8_level",
        "surface",
        "__version__",
    }
    assert eikopixel_png.SIGNATURE == b"\x89PNG\r\n\x1a\n"
    assert issubclass(eikopixel_png.PngError, ValueError)


def test_decode_returns_the_model():
    data = eikopixel_png.encode_rgba8(7, 3, sample_rgba(7, 3))
    png = eikopixel_png.decode(data)
    assert isinstance(png, eikopixel_png.Png)
    assert isinstance(png.ihdr, eikopixel_png.Ihdr)
    assert png.ihdr.width == 7
    assert png.ihdr.height == 3
    assert png.ihdr.bit_depth == 8
    assert png.ihdr.color_type == 6
    assert png.ihdr.compression_method == 0
    assert png.ihdr.filter_method == 0
    assert png.ihdr.interlace_method == 0
    assert [chunk.kind for chunk in png.chunks] == ["IHDR", "IDAT", "IEND"]
    assert isinstance(png.chunks[0], eikopixel_png.Chunk)


def test_decode_classmethod_is_the_same_call():
    data = eikopixel_png.encode_rgba8(1, 1, b"\x01\x02\x03\x04")
    assert eikopixel_png.Png.decode(data) == eikopixel_png.decode(data)


def test_decode_accepts_bytes_like_and_integer_sequences():
    data = eikopixel_png.encode_rgba8(1, 1, b"\x01\x02\x03\x04")
    model = eikopixel_png.decode(data)
    assert eikopixel_png.decode(bytearray(data)) == model
    assert eikopixel_png.decode(memoryview(data)) == model
    assert eikopixel_png.decode(list(data)) == model


def test_chunk_kind_data_and_crc():
    data = eikopixel_png.encode_rgba8(1, 1, b"\x01\x02\x03\x04")
    png = eikopixel_png.decode(data)
    ihdr, _idat, iend = png.chunks
    assert ihdr.kind == "IHDR"
    assert ihdr.kind_bytes == b"IHDR"
    assert ihdr.data == png.ihdr.serialize()
    assert len(ihdr.data) == 13
    assert ihdr.crc() == 0x1F15C489
    assert iend.kind == "IEND"
    assert iend.kind_bytes == b"IEND"
    assert iend.data == b""
    assert iend.crc() == 0xAE426082


def test_serialize_round_trips_byte_for_byte():
    data = eikopixel_png.encode_rgba8(13, 9, sample_rgba(13, 9))
    assert eikopixel_png.decode(data).serialize() == data


def test_idat_concatenates_every_idat_chunk():
    rng = random.Random(42)
    rgba = bytes(rng.randrange(256) for _ in range(100 * 100 * 4))
    png = eikopixel_png.decode(eikopixel_png.encode_rgba8(100, 100, rgba))
    idats = [chunk.data for chunk in png.chunks if chunk.kind == "IDAT"]
    assert len(idats) > 1
    assert png.idat() == b"".join(idats)


def test_repr_reports_the_header_and_chunk_count():
    png = eikopixel_png.decode(eikopixel_png.encode_rgba8(2, 2, b"\x00" * 16))
    assert repr(png) == "Png(width=2, height=2, bit_depth=8, color_type=6, chunks=3)"


def test_decode_rejects_a_bad_signature():
    data = bytearray(eikopixel_png.encode_rgba8(1, 1, b"\x01\x02\x03\x04"))
    data[0] ^= 0xFF
    with pytest.raises(eikopixel_png.PngError, match="signature"):
        eikopixel_png.decode(bytes(data))


def test_decode_rejects_a_corrupted_crc():
    data = bytearray(eikopixel_png.encode_rgba8(2, 2, b"\x00" * 16))
    data[-1] ^= 0xFF
    with pytest.raises(eikopixel_png.PngError, match="CRC"):
        eikopixel_png.decode(bytes(data))


def test_decode_rejects_a_missing_iend():
    data = eikopixel_png.encode_rgba8(2, 2, b"\x00" * 16)
    with pytest.raises(eikopixel_png.PngError, match="missing IEND"):
        eikopixel_png.decode(data[:-12])


def test_decode_rejects_trailing_data_after_iend():
    data = eikopixel_png.encode_rgba8(2, 2, b"\x00" * 16)
    with pytest.raises(eikopixel_png.PngError, match="after IEND"):
        eikopixel_png.decode(data + b"\x00")


def test_decode_rejects_a_non_letter_chunk_kind():
    payload = b"\x00" * 4
    chunk = struct.pack(">I", len(payload)) + b"IH1R" + payload
    chunk += struct.pack(">I", zlib.crc32(b"IH1R" + payload) & 0xFFFFFFFF)
    with pytest.raises(eikopixel_png.PngError, match="ASCII letters"):
        eikopixel_png.decode(eikopixel_png.SIGNATURE + chunk)


def test_decode_rejects_str_input():
    with pytest.raises(eikopixel_png.PngError):
        eikopixel_png.decode("not png bytes")
