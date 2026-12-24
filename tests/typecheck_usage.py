"""Typed usage sample for the eikopixel_png stubs; checked with mypy --strict in CI.

Not collected by pytest (the file name does not match the test pattern).
"""

import eikopixel_png

data: bytes = eikopixel_png.encode_rgba8(2, 2, b"\x00" * 16)
data = eikopixel_png.encode_rgba8_level(2, 2, [0, 0, 0, 255], level=9)
data = eikopixel_png.encode_rgba8_level(width=2, height=2, rgba=bytearray(16))

png: eikopixel_png.Png = eikopixel_png.decode(data)
png = eikopixel_png.Png.decode(bytearray(data))

ihdr: eikopixel_png.Ihdr = png.ihdr
ihdr = eikopixel_png.Ihdr(2, 2, bit_depth=8, color_type=6)
ihdr = eikopixel_png.Ihdr(width=2, height=2, interlace_method=0)
width: int = ihdr.width
height: int = ihdr.height
depth: int = ihdr.bit_depth
color_type: int = ihdr.color_type
compression: int = ihdr.compression_method
filter_method: int = ihdr.filter_method
interlace: int = ihdr.interlace_method
ihdr_bytes: bytes = ihdr.serialize()

chunks: list[eikopixel_png.Chunk] = png.chunks
chunk: eikopixel_png.Chunk = chunks[0]
chunk = eikopixel_png.Chunk("IHDR", ihdr_bytes)
chunk = eikopixel_png.Chunk(b"IHDR", [0, 1])
chunk = eikopixel_png.Chunk(kind="IDAT", data=bytearray(2))
kind: str = chunk.kind
kind_bytes: bytes = chunk.kind_bytes
chunk_data: bytes = chunk.data
crc: int = chunk.crc()

png = eikopixel_png.Png(chunks, ihdr)
serialized: bytes = png.serialize()
idat: bytes = png.idat()

surface: eikopixel_png.Surface = eikopixel_png.surface(png)
surface = png.to_surface()
surface = eikopixel_png.Surface(2, 2, b"\x00" * 16)
surface = eikopixel_png.Surface(width=2, height=2, rgba=[0] * 16)
surface_width: int = surface.width
surface_height: int = surface.height
rgba: bytes = surface.rgba
png = eikopixel_png.Png.from_surface(surface)

signature: bytes = eikopixel_png.SIGNATURE
version: str = eikopixel_png.__version__

try:
    eikopixel_png.decode(b"")
except eikopixel_png.PngError as exc:
    message: str = str(exc)
