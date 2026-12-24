"""The pixel surface: surface(), Png.to_surface(), Png.from_surface() and color types."""

from __future__ import annotations

import struct
import zlib

import pytest

import eikopixel_png


def png_chunk(kind: str, data: bytes) -> bytes:
    raw_kind = kind.encode("ascii")
    crc = zlib.crc32(raw_kind + data) & 0xFFFFFFFF
    return (
        struct.pack(">I", len(data))
        + raw_kind
        + data
        + struct.pack(">I", crc)
    )


def build_png(
    width: int,
    height: int,
    bit_depth: int,
    color_type: int,
    raw: bytes,
    extra: list[tuple[str, bytes]] | tuple[()] = (),
) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    body = png_chunk("IHDR", ihdr)
    for kind, data in extra:
        body += png_chunk(kind, data)
    body += png_chunk("IDAT", zlib.compress(raw))
    body += png_chunk("IEND", b"")
    return eikopixel_png.SIGNATURE + body


def sample_rgba(width: int, height: int) -> bytes:
    out = bytearray()
    for y in range(height):
        for x in range(width):
            out.extend((x * 17 % 256, y * 23 % 256, x ^ y, 255))
    return bytes(out)


def test_surface_round_trips_encoded_pixels():
    rgba = sample_rgba(13, 9)
    model = eikopixel_png.decode(eikopixel_png.encode_rgba8(13, 9, rgba))
    surface = eikopixel_png.surface(model)
    assert isinstance(surface, eikopixel_png.Surface)
    assert (surface.width, surface.height) == (13, 9)
    assert surface.rgba == rgba
    assert len(surface.rgba) == 13 * 9 * 4


def test_to_surface_is_the_same_projection():
    model = eikopixel_png.decode(eikopixel_png.encode_rgba8(13, 9, sample_rgba(13, 9)))
    assert model.to_surface() == eikopixel_png.surface(model)


def test_from_surface_reproduces_the_encoded_bytes():
    rgba = sample_rgba(13, 9)
    data = eikopixel_png.encode_rgba8(13, 9, rgba)
    surface = eikopixel_png.surface(eikopixel_png.decode(data))
    rebuilt = eikopixel_png.Png.from_surface(surface)
    assert rebuilt.serialize() == data


def test_from_surface_rejects_an_empty_surface():
    with pytest.raises(eikopixel_png.PngError, match="zero image dimension"):
        eikopixel_png.Png.from_surface(eikopixel_png.Surface(0, 0, b""))


def test_surface_decodes_grayscale():
    # Filter None; rows [0, 127] and [255, 128].
    raw = bytes([0, 0, 127, 0, 255, 128])
    surface = eikopixel_png.surface(eikopixel_png.decode(build_png(2, 2, 8, 0, raw)))
    assert surface.rgba == bytes(
        [
            0, 0, 0, 255,
            127, 127, 127, 255,
            255, 255, 255, 255,
            128, 128, 128, 255,
        ]
    )


def test_surface_applies_trns_key_for_grayscale():
    raw = bytes([0, 0, 7])
    data = build_png(2, 1, 8, 0, raw, extra=[("tRNS", b"\x00\x07")])
    surface = eikopixel_png.surface(eikopixel_png.decode(data))
    assert surface.rgba == bytes([0, 0, 0, 255, 7, 7, 7, 0])


def test_surface_decodes_a_palette_with_trns():
    plte = bytes([255, 0, 0, 0, 0, 255])
    raw = bytes([0, 0, 1])  # filter None; palette indices 0 and 1
    data = build_png(
        2, 1, 8, 3, raw, extra=[("PLTE", plte), ("tRNS", bytes([128]))]
    )
    surface = eikopixel_png.surface(eikopixel_png.decode(data))
    assert surface.rgba == bytes([255, 0, 0, 128, 0, 0, 255, 255])


def test_surface_decodes_16_bit_rgba_to_its_high_bytes():
    # One 16-bit RGBA pixel: 0x1234 0x5678 0x9abc 0xdef0 -> high bytes 12 56 9a de.
    raw = bytes([0]) + struct.pack(">HHHH", 0x1234, 0x5678, 0x9ABC, 0xDEF0)
    surface = eikopixel_png.surface(eikopixel_png.decode(build_png(1, 1, 16, 6, raw)))
    assert surface.rgba == bytes([0x12, 0x56, 0x9A, 0xDE])


def test_surface_rejects_a_malformed_idat_payload():
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    data = (
        eikopixel_png.SIGNATURE
        + png_chunk("IHDR", ihdr)
        + png_chunk("IDAT", b"not a zlib stream")
        + png_chunk("IEND", b"")
    )
    model = eikopixel_png.decode(data)  # structurally valid: it decodes
    with pytest.raises(eikopixel_png.PngError, match="zlib"):
        eikopixel_png.surface(model)
    with pytest.raises(eikopixel_png.PngError, match="zlib"):
        model.to_surface()
