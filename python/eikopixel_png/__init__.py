"""eikopixel_png — Eikogram PNG chunk-tree model: strict decode, pixel surface
and byte-faithful serializer.

The compiled extension module lives in ``eikopixel_png.eikopixel_png``; this
package re-exports its public API (``decode``, ``surface``, ``encode_rgba8``,
``encode_rgba8_level``, ``Ihdr``, ``Chunk``, ``Png``, ``Surface``,
``SIGNATURE`` and ``PngError``).
"""

from .eikopixel_png import *  # noqa: F403
from . import eikopixel_png

__doc__ = eikopixel_png.__doc__
if hasattr(eikopixel_png, "__all__"):
    __all__ = eikopixel_png.__all__
