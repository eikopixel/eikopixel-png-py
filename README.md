# eikopixel-png (Python)

Python bindings for the Eikogram PNG chunk-tree model: strict decode into the
model, the RGBA-8 pixel surface, and a serializer that emits bytes — built
with [PyO3](https://github.com/PyO3/pyo3) + [maturin](https://github.com/PyO3/maturin).

The engine lives in the `eikopixel-png` crate (crates.io 0.2.x) and lands
here as a Cargo dependency; this repository owns only the Python surface and
the packaging. The model — not raw bytes — is the artifact: every chunk is
retained in file order with its kind and data, and the header fields are
parsed into a typed `Ihdr`.

## Install

```sh
pip install eikopixel-png
```

## Usage

```python
import eikopixel_png

model = eikopixel_png.decode(png_bytes)   # Png

model.ihdr.width, model.ihdr.height       # parsed IHDR fields
model.ihdr.bit_depth                      # 8
model.ihdr.color_type                     # 6 (RGBA)
model.ihdr.serialize()                    # 13-byte IHDR payload

for chunk in model.chunks:                # file order
    chunk.kind                            # "IHDR", "IDAT", "IEND", ...
    chunk.data                            # bytes
    chunk.crc()                           # CRC-32 of kind + data

model.serialize()                         # bytes; byte-identical round trip
model.idat()                              # concatenated IDAT payload
```

`decode(data)` (also `Png.decode(data)`) strictly verifies the signature,
chunk framing (length bounds, kind characters, CRCs), IHDR validity and
position, IEND position, and IDAT contiguity. The model is byte-stable:
`decode(data).serialize() == data` for any stream that strictly decodes.

### Pixel surface

```python
surface = eikopixel_png.surface(model)    # Surface
surface.width, surface.height             # 13, 9 (pixels)
surface.rgba                              # width * height * 4 bytes, row-major
```

`surface(png)` (also `model.to_surface()`) decodes the IDAT stream to
RGBA-8: every color type (0/2/3/4/6) at its legal bit depths, with or
without Adam7 interlacing, plus tRNS transparency.

```python
surface = eikopixel_png.Surface(2, 2, bytes([255, 0, 0, 255] * 4))
model = eikopixel_png.Png.from_surface(surface)   # encode → decode → Png
```

### Encoding

```python
data = eikopixel_png.encode_rgba8(width, height, rgba)
data = eikopixel_png.encode_rgba8_level(width, height, rgba, level=9)
```

`encode_rgba8(width, height, rgba)` emits an 8-bit RGBA PNG byte stream
matching libpng 1.6's default write path byte for byte (MAD row-filter
heuristic, zlib level 6, the small-image window reduction and IDAT chunking
at libpng's 8 KiB buffer boundaries). `rgba` is `width * height * 4` bytes,
row-major — given as `bytes`, `bytearray` or a sequence of integers 0–255.
`encode_rgba8_level` takes an explicit zlib compression level (default 6).

### The model

```python
ihdr = eikopixel_png.Ihdr(
    width=2,
    height=2,
    bit_depth=8,
    color_type=6,
)
ihdr.serialize()                                  # 13-byte IHDR payload

chunk = eikopixel_png.Chunk("IEND", b"")          # kind: str or 4 bytes
chunk.kind, chunk.kind_bytes, chunk.data, chunk.crc()

model = eikopixel_png.Png(chunks, ihdr)           # build from parts
model.serialize()                                 # PNG byte stream
```

`Ihdr` defaults to the standard 8-bit RGBA stream (`bit_depth=8`,
`color_type=6`, zero compression/filter/interlace methods); pass the fields
explicitly for any other header. `Chunk.kind` is the 4 ASCII letters as a
`str`; `kind_bytes` is the same value as `bytes`.

### Errors

Every failure — a bad signature, a CRC mismatch, a malformed chunk stream,
a malformed zlib pixel stream, invalid dimensions or a short pixel buffer —
raises `eikopixel_png.PngError`, a subclass of `ValueError`:

```python
import eikopixel_png

try:
    eikopixel_png.decode(b"not a png")
except eikopixel_png.PngError as exc:             # also a ValueError
    print(exc)                                    # PNG signature missing or invalid
```

## Python API

| Member | Description |
|---|---|
| `decode(data)` | Strictly decode a PNG stream into a `Png` model |
| `surface(png)` | Decode the model's pixels to an RGBA-8 `Surface` |
| `encode_rgba8(width, height, rgba)` | Encode RGBA-8 pixels as a PNG byte stream (libpng 1.6 default profile) |
| `encode_rgba8_level(width, height, rgba, level=6)` | Same, with an explicit zlib compression level |
| `SIGNATURE` | The 8-byte PNG stream signature |
| `Png.decode(data)` | Same as `decode(data)` |
| `Png.from_surface(surface)` | Encode an RGBA-8 `Surface` and decode it back to a `Png` |
| `Png.ihdr` | The parsed `Ihdr` fields |
| `Png.chunks` | The `Chunk` list in file order |
| `Png.serialize()` | Emit the chunk tree as a PNG byte stream (recomputed CRCs) |
| `Png.idat()` | The concatenated IDAT payload |
| `Png.to_surface()` | Decode the pixels to an RGBA-8 `Surface` |
| `Ihdr.width`, `.height`, `.bit_depth`, `.color_type` | IHDR fields |
| `Ihdr.compression_method`, `.filter_method`, `.interlace_method` | IHDR fields |
| `Ihdr.serialize()` | 13-byte IHDR payload (big-endian) |
| `Chunk.kind`, `.kind_bytes`, `.data`, `.crc()` | Chunk kind (`str` / `bytes`), data and CRC-32 |
| `Surface.width`, `.height`, `.rgba` | RGBA-8 pixels: `width * height * 4` bytes, row-major |
| `PngError` | Exception raised for model/decoder/encoder failures (subclass of `ValueError`) |

`Ihdr`, `Chunk`, `Png` and `Surface` instances are immutable and compare by
value. `decode`, `encode_rgba8` and `encode_rgba8_level` accept `bytes`,
`bytearray` or a sequence of integers in 0–255.

## Typing

The package ships PEP 561 type information (`python/eikopixel_png/py.typed`
and `__init__.pyi`), so mypy and pyright see the full API.

```sh
mypy --strict your_script.py
```

## Development

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install maturin pytest mypy
maturin develop            # builds the extension into the venv
python -m pytest -q
mypy --strict tests/typecheck_usage.py   # checks the shipped stub

cargo fmt --check
cargo clippy --all-targets -- -D warnings
```

`tests/test_testsuite.py` replays the shared
[eikopixel-png-testsuite](https://github.com/eikopixel/eikopixel-png-testsuite)
corpus and its `expectations/manifest.json` when a checkout sits next to this
repository (or is named by `$EIKOPIXEL_PNG_TESTSUITE`): valid fixtures decode
to the manifest's IHDR, chunk and frame facts, and invalid fixtures raise
`PngError`. CI checks the testsuite out alongside this repository.

Layout: the Rust extension crate is `src/lib.rs`; `python/eikopixel_png/`
holds the package `__init__.py`, the type stub `__init__.pyi` and the
`py.typed` marker (maturin's mixed source layout, `python-source =
"python"`), and the compiled extension is placed inside the package at
build time.

`eikopixel-png` is a crates.io dependency in `Cargo.toml`. To pick up a newer
engine release, bump the version there (and refresh `Cargo.lock`).

## License

BSD-2-Clause. Same as the engine.
