//! Python bindings for the `eikopixel-png` PNG chunk-tree model.
//!
//! The extension module is a thin PyO3 shell over `eikopixel-png`: every
//! behavior (strict decode into the model, chunk CRC verification, IHDR
//! parsing, the RGBA-8 pixel surface, the libpng-faithful encoder and the
//! `eikopixel` surface projection) comes from the Rust core; this crate only
//! converts between Python objects and the core's data model.
//!
//! ```python
//! import eikopixel_png
//!
//! model = eikopixel_png.decode(png_bytes)
//! model.ihdr.width, model.ihdr.height   # parsed IHDR fields
//! model.serialize()                      # byte-identical round trip
//! pixels = eikopixel_png.surface(model)  # RGBA-8 Surface
//! encoded = eikopixel_png.encode_rgba8(2, 2, rgba)
//! ```

use pyo3::create_exception;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;

use ::eikopixel_png::surface::Surface as CoreSurface;
use ::eikopixel_png::{
    encode, encode_rgba8 as core_encode_rgba8, surface as core_surface, Chunk as CoreChunk,
    Error as CoreError, Ihdr as CoreIhdr, Png as CorePng, SIGNATURE as PNG_SIGNATURE,
};
use eikopixel::{FromSurface, ToSurface};

create_exception!(
    eikopixel_png,
    PngError,
    PyValueError,
    "An error from the eikopixel-png model, decoder, encoder or projection. Subclasses ValueError."
);

fn png_error(error: CoreError) -> PyErr {
    PngError::new_err(error.to_string())
}

fn to_u32(value: i64, name: &str) -> PyResult<u32> {
    u32::try_from(value).map_err(|_| {
        PngError::new_err(format!("invalid {name} {value}: expected 0..={}", u32::MAX))
    })
}

fn to_u8(value: i64, name: &str) -> PyResult<u8> {
    u8::try_from(value)
        .map_err(|_| PngError::new_err(format!("invalid {name} {value}: expected 0..=255")))
}

fn to_i32(value: i64, name: &str) -> PyResult<i32> {
    i32::try_from(value).map_err(|_| {
        PngError::new_err(format!(
            "invalid {name} {value}: expected {}..={}",
            i32::MIN,
            i32::MAX
        ))
    })
}

/// Accept `bytes`, `bytearray` or a sequence of integers in 0..255.
fn data_bytes(value: &Bound<'_, PyAny>, name: &str) -> PyResult<Vec<u8>> {
    if let Ok(bytes) = value.extract::<Vec<u8>>() {
        return Ok(bytes);
    }
    if let Ok(numbers) = value.extract::<Vec<i64>>() {
        return numbers
            .iter()
            .map(|&number| {
                u8::try_from(number).map_err(|_| {
                    PngError::new_err(format!("{name} must contain integers in 0..255"))
                })
            })
            .collect();
    }
    Err(PngError::new_err(format!(
        "{name} must be bytes or a sequence of integers in 0..255"
    )))
}

/// A chunk kind is 4 ASCII letters; accept a str or 4 bytes.
fn parse_chunk_kind(value: &Bound<'_, PyAny>) -> PyResult<[u8; 4]> {
    if let Ok(text) = value.extract::<String>() {
        let bytes = text.as_bytes();
        if bytes.len() == 4 && bytes.iter().all(|byte| byte.is_ascii_alphabetic()) {
            return Ok([bytes[0], bytes[1], bytes[2], bytes[3]]);
        }
        return Err(PngError::new_err(format!(
            "invalid chunk kind {text:?}: expected 4 ASCII letters"
        )));
    }
    if let Ok(kind) = value.extract::<Vec<u8>>() {
        if kind.len() == 4 && kind.iter().all(|byte| byte.is_ascii_alphabetic()) {
            return Ok([kind[0], kind[1], kind[2], kind[3]]);
        }
        return Err(PngError::new_err(format!(
            "invalid chunk kind {kind:?}: expected 4 ASCII letters"
        )));
    }
    Err(PngError::new_err(
        "chunk kind must be a 4-letter str or 4 bytes",
    ))
}

/// The parsed IHDR fields of a PNG stream.
///
/// Obtain one from `Png.ihdr` after decoding, or construct one directly.
/// The default `bit_depth` (8) and `color_type` (6) describe the standard
/// 8-bit RGBA stream.
#[pyclass(name = "Ihdr", module = "eikopixel_png", frozen)]
#[derive(Clone)]
pub struct Ihdr {
    inner: CoreIhdr,
}

impl Ihdr {
    fn from_core(inner: CoreIhdr) -> Self {
        Self { inner }
    }
}

#[pymethods]
impl Ihdr {
    /// Construct an IHDR header from its fields.
    #[new]
    #[pyo3(signature = (width, height, bit_depth = 8, color_type = 6, compression_method = 0, filter_method = 0, interlace_method = 0))]
    fn new(
        width: i64,
        height: i64,
        bit_depth: i64,
        color_type: i64,
        compression_method: i64,
        filter_method: i64,
        interlace_method: i64,
    ) -> PyResult<Self> {
        Ok(Self {
            inner: CoreIhdr {
                width: to_u32(width, "width")?,
                height: to_u32(height, "height")?,
                bit_depth: to_u8(bit_depth, "bit_depth")?,
                color_type: to_u8(color_type, "color_type")?,
                compression_method: to_u8(compression_method, "compression_method")?,
                filter_method: to_u8(filter_method, "filter_method")?,
                interlace_method: to_u8(interlace_method, "interlace_method")?,
            },
        })
    }

    /// Image width in pixels.
    #[getter]
    fn width(&self) -> u32 {
        self.inner.width
    }

    /// Image height in pixels.
    #[getter]
    fn height(&self) -> u32 {
        self.inner.height
    }

    /// Bit depth (1, 2, 4, 8 or 16, depending on the color type).
    #[getter]
    fn bit_depth(&self) -> u8 {
        self.inner.bit_depth
    }

    /// Color type: 0 grayscale, 2 RGB, 3 palette, 4 grayscale+alpha, 6 RGBA.
    #[getter]
    fn color_type(&self) -> u8 {
        self.inner.color_type
    }

    /// Compression method (always 0: deflate/inflate).
    #[getter]
    fn compression_method(&self) -> u8 {
        self.inner.compression_method
    }

    /// Filter method (always 0: adaptive filtering).
    #[getter]
    fn filter_method(&self) -> u8 {
        self.inner.filter_method
    }

    /// Interlace method: 0 (none) or 1 (Adam7).
    #[getter]
    fn interlace_method(&self) -> u8 {
        self.inner.interlace_method
    }

    /// The 13-byte IHDR payload (big-endian).
    fn serialize<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        PyBytes::new(py, &self.inner.serialize())
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        match other.cast::<Ihdr>() {
            Ok(other) => self.inner == other.get().inner,
            Err(_) => false,
        }
    }

    fn __repr__(&self) -> String {
        format!(
            "Ihdr(width={}, height={}, bit_depth={}, color_type={}, compression_method={}, filter_method={}, interlace_method={})",
            self.inner.width,
            self.inner.height,
            self.inner.bit_depth,
            self.inner.color_type,
            self.inner.compression_method,
            self.inner.filter_method,
            self.inner.interlace_method
        )
    }
}

/// A retained chunk: kind, raw data and its computed CRC.
#[pyclass(name = "Chunk", module = "eikopixel_png", frozen)]
#[derive(Clone)]
pub struct Chunk {
    inner: CoreChunk,
}

impl Chunk {
    fn from_core(inner: CoreChunk) -> Self {
        Self { inner }
    }
}

#[pymethods]
impl Chunk {
    /// Construct a chunk; `kind` is 4 ASCII letters (a str or 4 bytes).
    #[new]
    fn new(kind: &Bound<'_, PyAny>, data: &Bound<'_, PyAny>) -> PyResult<Self> {
        let kind = parse_chunk_kind(kind)?;
        let data = data_bytes(data, "data")?;
        if data.len() > 0x7fff_ffff {
            return Err(PngError::new_err(format!(
                "chunk data of {} bytes exceeds the PNG 2^31-1 length limit",
                data.len()
            )));
        }
        Ok(Self {
            inner: CoreChunk { kind, data },
        })
    }

    /// The chunk kind as a 4-character string (e.g. `"IHDR"`).
    #[getter]
    fn kind(&self) -> String {
        self.inner
            .kind
            .iter()
            .map(|&byte| char::from(byte))
            .collect()
    }

    /// The chunk kind as its 4 raw bytes (e.g. `b"IHDR"`).
    #[getter]
    fn kind_bytes<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        PyBytes::new(py, &self.inner.kind)
    }

    /// The chunk data bytes.
    #[getter]
    fn data<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        PyBytes::new(py, &self.inner.data)
    }

    /// The CRC-32 over the chunk kind followed by the data.
    fn crc(&self) -> u32 {
        self.inner.crc()
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        match other.cast::<Chunk>() {
            Ok(other) => self.inner == other.get().inner,
            Err(_) => false,
        }
    }

    fn __repr__(&self) -> String {
        format!(
            "Chunk(kind='{}', data=<{} bytes>)",
            self.kind(),
            self.inner.data.len()
        )
    }
}

/// A decoded RGBA-8 image surface.
///
/// `rgba` holds `width * height * 4` bytes, row-major: red, green, blue and
/// alpha for each pixel in turn.
#[pyclass(name = "Surface", module = "eikopixel_png", frozen)]
#[derive(Clone)]
pub struct Surface {
    inner: CoreSurface,
}

impl Surface {
    fn from_core(inner: CoreSurface) -> Self {
        Self { inner }
    }
}

#[pymethods]
impl Surface {
    /// Construct a surface; `rgba` is `width * height * 4` bytes.
    #[new]
    fn new(width: i64, height: i64, rgba: &Bound<'_, PyAny>) -> PyResult<Self> {
        let width = to_u32(width, "width")?;
        let height = to_u32(height, "height")?;
        let rgba = data_bytes(rgba, "rgba")?;
        let expected = u64::from(width)
            .checked_mul(u64::from(height))
            .and_then(|count| count.checked_mul(4))
            .ok_or_else(|| PngError::new_err("surface size out of range"))?;
        if rgba.len() as u64 != expected {
            return Err(PngError::new_err(format!(
                "RGBA-8 surface of {width}x{height} expects {expected} bytes, got {}",
                rgba.len()
            )));
        }
        Ok(Self {
            inner: CoreSurface {
                width,
                height,
                rgba,
            },
        })
    }

    /// Image width in pixels.
    #[getter]
    fn width(&self) -> u32 {
        self.inner.width
    }

    /// Image height in pixels.
    #[getter]
    fn height(&self) -> u32 {
        self.inner.height
    }

    /// The row-major RGBA-8 pixels: `width * height * 4` bytes.
    #[getter]
    fn rgba<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        PyBytes::new(py, &self.inner.rgba)
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        match other.cast::<Surface>() {
            Ok(other) => self.inner == other.get().inner,
            Err(_) => false,
        }
    }

    fn __repr__(&self) -> String {
        format!(
            "Surface(width={}, height={}, rgba=<{} bytes>)",
            self.inner.width,
            self.inner.height,
            self.inner.rgba.len()
        )
    }
}

/// The decoded PNG: the chunk tree in file order, plus the parsed header.
///
/// The model is byte-stable: `decode(data).serialize() == data` for any
/// stream that strictly decodes.
#[pyclass(name = "Png", module = "eikopixel_png", frozen)]
#[derive(Clone)]
pub struct Png {
    inner: CorePng,
}

impl Png {
    fn from_core(inner: CorePng) -> Self {
        Self { inner }
    }
}

#[pymethods]
impl Png {
    /// Build a model from its chunks and IHDR fields.
    #[new]
    fn new(chunks: Vec<PyRef<'_, Chunk>>, ihdr: PyRef<'_, Ihdr>) -> Self {
        Self {
            inner: CorePng {
                chunks: chunks.iter().map(|chunk| chunk.inner.clone()).collect(),
                ihdr: ihdr.inner,
            },
        }
    }

    /// Strictly decode a PNG stream into the model.
    ///
    /// Verifies the signature, chunk framing (length bounds, kind characters,
    /// CRCs), IHDR validity and position, IEND position, and IDAT contiguity.
    /// Raises `PngError` when the stream is not a valid PNG.
    #[staticmethod]
    fn decode(data: &Bound<'_, PyAny>) -> PyResult<Self> {
        let bytes = data_bytes(data, "data")?;
        CorePng::decode(&bytes)
            .map(Self::from_core)
            .map_err(png_error)
    }

    /// Encode an RGBA-8 `Surface` as a PNG model.
    ///
    /// The pixels are encoded with the libpng-faithful RGBA-8 encoder and
    /// decoded back into a `Png` model.
    #[staticmethod]
    fn from_surface(surface: PyRef<'_, Surface>) -> PyResult<Self> {
        let core_surface = eikopixel::Surface::from_rgba8(
            surface.inner.width,
            surface.inner.height,
            surface.inner.rgba.clone(),
        )
        .map_err(|report| PngError::new_err(report.to_string()))?;
        let png = CorePng::from_surface(&core_surface)
            .map_err(|report| PngError::new_err(report.to_string()))?;
        Ok(Self::from_core(png))
    }

    /// The parsed IHDR header fields.
    #[getter]
    fn ihdr(&self) -> Ihdr {
        Ihdr::from_core(self.inner.ihdr)
    }

    /// The chunks in file order.
    #[getter]
    fn chunks(&self) -> Vec<Chunk> {
        self.inner
            .chunks
            .iter()
            .cloned()
            .map(Chunk::from_core)
            .collect()
    }

    /// Emit the chunk tree as a PNG byte stream (recomputed CRCs).
    fn serialize<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        PyBytes::new(py, &self.inner.serialize())
    }

    /// The concatenated IDAT payload (the zlib-compressed pixel stream).
    fn idat<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        PyBytes::new(py, &self.inner.idat())
    }

    /// Decode the pixels to an RGBA-8 `Surface`.
    ///
    /// Same as the module-level `surface(png)`.
    fn to_surface(&self) -> PyResult<Surface> {
        let surface = self
            .inner
            .to_surface()
            .map_err(|report| PngError::new_err(report.to_string()))?;
        let rgba = surface
            .rgba8_pixels()
            .map_err(|report| PngError::new_err(report.to_string()))?
            .to_vec();
        Ok(Surface::from_core(CoreSurface {
            width: surface.width,
            height: surface.height,
            rgba,
        }))
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        match other.cast::<Png>() {
            Ok(other) => self.inner == other.get().inner,
            Err(_) => false,
        }
    }

    fn __repr__(&self) -> String {
        format!(
            "Png(width={}, height={}, bit_depth={}, color_type={}, chunks={})",
            self.inner.ihdr.width,
            self.inner.ihdr.height,
            self.inner.ihdr.bit_depth,
            self.inner.ihdr.color_type,
            self.inner.chunks.len()
        )
    }
}

/// Strictly decode a PNG stream into the `Png` model.
///
/// Verifies the signature, chunk framing (length bounds, kind characters,
/// CRCs), IHDR validity and position, IEND position, and IDAT contiguity.
/// Raises `PngError` when the stream is not a valid PNG.
#[pyfunction]
fn decode(data: &Bound<'_, PyAny>) -> PyResult<Png> {
    Png::decode(data)
}

/// Decode the model's pixels to an RGBA-8 `Surface`.
///
/// Supports every PNG color type (0/2/3/4/6) at its legal bit depths, with
/// or without Adam7 interlacing, plus tRNS transparency. Raises `PngError`
/// when the IDAT pixel stream is malformed.
#[pyfunction]
fn surface(png: PyRef<'_, Png>) -> PyResult<Surface> {
    core_surface::surface(&png.inner)
        .map(Surface::from_core)
        .map_err(png_error)
}

/// Encode RGBA-8 pixels (`width * height * 4` bytes, row-major) as a PNG
/// byte stream using libpng 1.6's default write profile.
///
/// `rgba` is bytes or a sequence of integers in 0..255. Raises `PngError`
/// when a dimension is zero or the pixel buffer is too short.
#[pyfunction]
fn encode_rgba8<'py>(
    py: Python<'py>,
    width: i64,
    height: i64,
    rgba: &Bound<'py, PyAny>,
) -> PyResult<Bound<'py, PyBytes>> {
    let width = to_u32(width, "width")?;
    let height = to_u32(height, "height")?;
    let rgba = data_bytes(rgba, "rgba")?;
    let bytes = core_encode_rgba8(width, height, &rgba).map_err(png_error)?;
    Ok(PyBytes::new(py, &bytes))
}

/// Encode RGBA-8 pixels as a PNG byte stream with an explicit zlib level.
///
/// `level` is the zlib compression level (libpng's
/// `png_set_compression_level`; default 6). Validation and chunk layout are
/// as for `encode_rgba8()`.
#[pyfunction]
#[pyo3(signature = (width, height, rgba, level = 6))]
fn encode_rgba8_level<'py>(
    py: Python<'py>,
    width: i64,
    height: i64,
    rgba: &Bound<'py, PyAny>,
    level: i64,
) -> PyResult<Bound<'py, PyBytes>> {
    let width = to_u32(width, "width")?;
    let height = to_u32(height, "height")?;
    let rgba = data_bytes(rgba, "rgba")?;
    let level = to_i32(level, "level")?;
    let bytes = encode::encode_rgba8_level(width, height, &rgba, level).map_err(png_error)?;
    Ok(PyBytes::new(py, &bytes))
}

/// Python bindings for the eikopixel-png PNG chunk-tree model.
#[pymodule]
fn eikopixel_png(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("__version__", env!("CARGO_PKG_VERSION"))?;
    module.add("SIGNATURE", PyBytes::new(module.py(), &PNG_SIGNATURE))?;
    module.add("PngError", module.py().get_type::<PngError>())?;
    module.add_class::<Ihdr>()?;
    module.add_class::<Chunk>()?;
    module.add_class::<Surface>()?;
    module.add_class::<Png>()?;
    module.add_function(wrap_pyfunction!(decode, module)?)?;
    module.add_function(wrap_pyfunction!(surface, module)?)?;
    module.add_function(wrap_pyfunction!(encode_rgba8, module)?)?;
    module.add_function(wrap_pyfunction!(encode_rgba8_level, module)?)?;
    // maturin's generated package wrapper re-exports through `import *`,
    // which follows `__all__` — keep `__version__` in it so
    // `eikopixel_png.__version__` is visible. Set it last: PyO3 appends every
    // name added through `PyModule::add` to an existing list-valued `__all__`.
    module.add(
        "__all__",
        vec![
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
        ],
    )?;
    Ok(())
}
