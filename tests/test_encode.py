"""RGBA-8 PNG encoding: encode_rgba8() and encode_rgba8_level()."""

from __future__ import annotations

import pytest

import eikopixel_png


def sample_rgba(width: int, height: int) -> bytes:
    out = bytearray()
    for y in range(height):
        for x in range(width):
            out.extend((x * 17 % 256, y * 23 % 256, x ^ y, 255))
    return bytes(out)


def test_encode_rgba8_emits_a_valid_png():
    rgba = sample_rgba(13, 9)
    data = eikopixel_png.encode_rgba8(13, 9, rgba)
    assert data.startswith(eikopixel_png.SIGNATURE)
    model = eikopixel_png.decode(data)
    assert (model.ihdr.width, model.ihdr.height) == (13, 9)
    assert (model.ihdr.bit_depth, model.ihdr.color_type) == (8, 6)
    assert (
        model.ihdr.compression_method,
        model.ihdr.filter_method,
        model.ihdr.interlace_method,
    ) == (0, 0, 0)
    assert model.chunks[0].kind == "IHDR"
    assert model.chunks[-1].kind == "IEND"
    assert all(chunk.kind == "IDAT" for chunk in model.chunks[1:-1])


def test_encode_then_surface_returns_the_same_pixels():
    rgba = sample_rgba(13, 9)
    model = eikopixel_png.decode(eikopixel_png.encode_rgba8(13, 9, rgba))
    surface = eikopixel_png.surface(model)
    assert (surface.width, surface.height) == (13, 9)
    assert surface.rgba == rgba


def test_encode_accepts_bytes_like_and_integer_sequences():
    rgba = sample_rgba(3, 2)
    expected = eikopixel_png.encode_rgba8(3, 2, rgba)
    assert eikopixel_png.encode_rgba8(3, 2, bytearray(rgba)) == expected
    assert eikopixel_png.encode_rgba8(3, 2, memoryview(rgba)) == expected
    assert eikopixel_png.encode_rgba8(3, 2, list(rgba)) == expected


def test_encode_rgba8_level_defaults_to_level_6():
    rgba = sample_rgba(7, 5)
    assert eikopixel_png.encode_rgba8_level(7, 5, rgba) == eikopixel_png.encode_rgba8(
        7, 5, rgba
    )
    assert eikopixel_png.encode_rgba8_level(
        7, 5, rgba, 6
    ) == eikopixel_png.encode_rgba8(7, 5, rgba)


def test_encode_rgba8_level_changes_the_deflate_stream_only():
    rgba = sample_rgba(7, 5)
    stored = eikopixel_png.encode_rgba8_level(7, 5, rgba, level=0)
    best = eikopixel_png.encode_rgba8_level(7, 5, rgba, level=9)
    assert stored != best
    assert len(stored) > len(best)
    for data in (stored, best):
        assert eikopixel_png.surface(eikopixel_png.decode(data)).rgba == rgba
    # Signature plus the IHDR chunk (8 + 4 + 4 + 13 + 4 = 33 bytes).
    assert stored[:33] == best[:33]


def test_encode_errors():
    with pytest.raises(eikopixel_png.PngError, match="zero image dimension"):
        eikopixel_png.encode_rgba8(0, 1, b"")
    with pytest.raises(eikopixel_png.PngError, match="pixel buffer too short"):
        eikopixel_png.encode_rgba8(2, 2, b"\x00" * 15)
    with pytest.raises(eikopixel_png.PngError, match="invalid width"):
        eikopixel_png.encode_rgba8(-1, 1, b"")
    with pytest.raises(eikopixel_png.PngError, match="invalid height"):
        eikopixel_png.encode_rgba8(1, 1 << 40, b"")


def test_encode_level_rejects_an_invalid_zlib_level():
    with pytest.raises(eikopixel_png.PngError, match="zlib"):
        eikopixel_png.encode_rgba8_level(1, 1, b"\x01\x02\x03\x04", level=42)
