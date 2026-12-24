"""Type stubs for the ``eikopixel_png`` extension module.

Eikogram PNG chunk-tree model: strict decode, RGBA-8 pixel surface, and a
serializer that emits bytes.

Exported names are also available as attributes of ``eikopixel_png``.
"""

import builtins
from typing import Sequence

__version__: str
__all__: list[str]

SIGNATURE: builtins.bytes
"""The 8-byte PNG stream signature."""

class PngError(ValueError):
    """An error from the eikopixel-png model, decoder, encoder or projection."""

class Ihdr:
    """The parsed IHDR fields of a PNG stream.

    Obtain one from ``Png.ihdr`` after decoding, or construct one directly.
    The default ``bit_depth`` (8) and ``color_type`` (6) describe the
    standard 8-bit RGBA stream.
    """

    def __init__(
        self,
        width: int,
        height: int,
        bit_depth: int = 8,
        color_type: int = 6,
        compression_method: int = 0,
        filter_method: int = 0,
        interlace_method: int = 0,
    ) -> None:
        """Construct an IHDR header from its fields."""

    @property
    def width(self) -> int:
        """Image width in pixels."""

    @property
    def height(self) -> int:
        """Image height in pixels."""

    @property
    def bit_depth(self) -> int:
        """Bit depth (1, 2, 4, 8 or 16, depending on the color type)."""

    @property
    def color_type(self) -> int:
        """Color type: 0 grayscale, 2 RGB, 3 palette, 4 grayscale+alpha, 6 RGBA."""

    @property
    def compression_method(self) -> int:
        """Compression method (always 0: deflate/inflate)."""

    @property
    def filter_method(self) -> int:
        """Filter method (always 0: adaptive filtering)."""

    @property
    def interlace_method(self) -> int:
        """Interlace method: 0 (none) or 1 (Adam7)."""

    def serialize(self) -> builtins.bytes:
        """The 13-byte IHDR payload (big-endian)."""

class Chunk:
    """A retained chunk: kind, raw data and its computed CRC."""

    def __init__(
        self,
        kind: str | builtins.bytes | Sequence[int],
        data: builtins.bytes | Sequence[int],
    ) -> None:
        """Construct a chunk; ``kind`` is 4 ASCII letters (a str or 4 bytes)."""

    @property
    def kind(self) -> str:
        """The chunk kind as a 4-character string (e.g. ``"IHDR"``)."""

    @property
    def kind_bytes(self) -> builtins.bytes:
        """The chunk kind as its 4 raw bytes (e.g. ``b"IHDR"``)."""

    @property
    def data(self) -> builtins.bytes:
        """The chunk data bytes."""

    def crc(self) -> int:
        """The CRC-32 over the chunk kind followed by the data."""

class Surface:
    """A decoded RGBA-8 image surface (row-major, 4 bytes per pixel)."""

    def __init__(
        self, width: int, height: int, rgba: builtins.bytes | Sequence[int]
    ) -> None:
        """Construct a surface; ``rgba`` is ``width * height * 4`` bytes."""

    @property
    def width(self) -> int:
        """Image width in pixels."""

    @property
    def height(self) -> int:
        """Image height in pixels."""

    @property
    def rgba(self) -> builtins.bytes:
        """The row-major RGBA-8 pixels: ``width * height * 4`` bytes."""

class Png:
    """The decoded PNG: the chunk tree in file order, plus the parsed header.

    The model is byte-stable: ``decode(data).serialize() == data`` for any
    stream that strictly decodes.
    """

    def __init__(self, chunks: Sequence[Chunk], ihdr: Ihdr) -> None:
        """Build a model from its chunks and IHDR fields."""

    @staticmethod
    def decode(data: builtins.bytes | Sequence[int]) -> Png:
        """Strictly decode a PNG stream into the model."""

    @staticmethod
    def from_surface(surface: Surface) -> Png:
        """Encode an RGBA-8 Surface as a PNG model (libpng-faithful encoder)."""

    @property
    def ihdr(self) -> Ihdr:
        """The parsed IHDR header fields."""

    @property
    def chunks(self) -> list[Chunk]:
        """The chunks in file order."""

    def serialize(self) -> builtins.bytes:
        """Emit the chunk tree as a PNG byte stream (recomputed CRCs)."""

    def idat(self) -> builtins.bytes:
        """The concatenated IDAT payload (the zlib-compressed pixel stream)."""

    def to_surface(self) -> Surface:
        """Decode the pixels to an RGBA-8 Surface."""

def decode(data: builtins.bytes | Sequence[int]) -> Png:
    """Strictly decode a PNG stream into the ``Png`` model."""

def surface(png: Png) -> Surface:
    """Decode the model's pixels to an RGBA-8 ``Surface``."""

def encode_rgba8(
    width: int, height: int, rgba: builtins.bytes | Sequence[int]
) -> builtins.bytes:
    """Encode RGBA-8 pixels as a PNG byte stream (libpng 1.6 default profile)."""

def encode_rgba8_level(
    width: int,
    height: int,
    rgba: builtins.bytes | Sequence[int],
    level: int = 6,
) -> builtins.bytes:
    """Encode RGBA-8 pixels as a PNG byte stream with an explicit zlib level."""
