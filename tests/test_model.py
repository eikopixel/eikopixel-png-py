"""The model types: Ihdr, Chunk, Png and Surface construction, equality, repr."""

from __future__ import annotations

import zlib

import pytest

import eikopixel_png


def test_ihdr_defaults_describe_the_rgba8_stream():
    ihdr = eikopixel_png.Ihdr(7, 3)
    assert (ihdr.width, ihdr.height) == (7, 3)
    assert (ihdr.bit_depth, ihdr.color_type) == (8, 6)
    assert (
        ihdr.compression_method,
        ihdr.filter_method,
        ihdr.interlace_method,
    ) == (0, 0, 0)
    payload = ihdr.serialize()
    assert len(payload) == 13
    assert payload.hex() == "00000007000000030806000000"


def test_ihdr_explicit_fields_and_equality():
    ihdr = eikopixel_png.Ihdr(
        width=2,
        height=2,
        bit_depth=4,
        color_type=3,
        compression_method=0,
        filter_method=0,
        interlace_method=1,
    )
    assert ihdr.bit_depth == 4
    assert ihdr.color_type == 3
    assert ihdr.interlace_method == 1
    assert ihdr == eikopixel_png.Ihdr(2, 2, 4, 3, 0, 0, 1)
    assert ihdr != eikopixel_png.Ihdr(2, 2)
    assert ihdr != "not an ihdr"
    assert repr(ihdr) == (
        "Ihdr(width=2, height=2, bit_depth=4, color_type=3, "
        "compression_method=0, filter_method=0, interlace_method=1)"
    )


def test_ihdr_rejects_out_of_range_fields():
    with pytest.raises(eikopixel_png.PngError, match="invalid bit_depth"):
        eikopixel_png.Ihdr(1, 1, bit_depth=256)
    with pytest.raises(eikopixel_png.PngError, match="invalid color_type"):
        eikopixel_png.Ihdr(1, 1, color_type=-1)
    with pytest.raises(eikopixel_png.PngError, match="invalid width"):
        eikopixel_png.Ihdr(-1, 1)


def test_chunk_kind_accepts_str_and_bytes():
    text = eikopixel_png.Chunk("IDAT", b"\x01\x02")
    raw = eikopixel_png.Chunk(b"IDAT", [1, 2])
    assert text == raw
    assert text.kind == "IDAT"
    assert text.kind_bytes == b"IDAT"
    assert text.data == b"\x01\x02"
    assert repr(text) == "Chunk(kind='IDAT', data=<2 bytes>)"


def test_chunk_crc_matches_the_png_crc32():
    chunk = eikopixel_png.Chunk("IHDR", eikopixel_png.Ihdr(1, 1).serialize())
    assert chunk.crc() == zlib.crc32(b"IHDR" + chunk.data) & 0xFFFFFFFF


@pytest.mark.parametrize("kind", ["ABC", "IHDRX", b"IHD", b"IH1R", "IH R", 1234])
def test_chunk_rejects_invalid_kinds(kind):
    with pytest.raises(eikopixel_png.PngError):
        eikopixel_png.Chunk(kind, b"")


def test_png_constructor_assembles_a_serializable_model():
    data = eikopixel_png.encode_rgba8(2, 2, b"\x01\x02\x03\x04" * 4)
    model = eikopixel_png.decode(data)
    rebuilt = eikopixel_png.Png(
        [eikopixel_png.Chunk(chunk.kind, chunk.data) for chunk in model.chunks],
        eikopixel_png.Ihdr(2, 2, 8, 6),
    )
    assert rebuilt == model
    assert rebuilt.serialize() == data


def test_surface_validation():
    surface = eikopixel_png.Surface(2, 1, [1, 2, 3, 4, 5, 6, 7, 8])
    assert (surface.width, surface.height) == (2, 1)
    assert surface.rgba == b"\x01\x02\x03\x04\x05\x06\x07\x08"
    assert surface == eikopixel_png.Surface(2, 1, b"\x01\x02\x03\x04\x05\x06\x07\x08")
    assert surface != eikopixel_png.Surface(2, 1, b"\x00" * 8)
    assert repr(surface) == "Surface(width=2, height=1, rgba=<8 bytes>)"
    with pytest.raises(eikopixel_png.PngError, match="expects 8 bytes"):
        eikopixel_png.Surface(2, 1, b"\x00" * 7)
    with pytest.raises(eikopixel_png.PngError, match="invalid width"):
        eikopixel_png.Surface(-1, 1, b"")
