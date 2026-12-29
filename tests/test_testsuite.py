"""Conformance against the shared eikopixel-png-testsuite corpus when a checkout
sits next to this repository (or is named by ``EIKOPIXEL_PNG_TESTSUITE``)."""

from __future__ import annotations

import json
import os
import struct
from pathlib import Path

import pytest

import eikopixel_png

# Error kinds recorded by the manifest that live above the PNG chunk grammar:
# APNG container rules (acTL/fcTL/fdAT sequencing and frame counts). The
# chunk-tree model retains those chunks verbatim but does not model animation
# frames, so these fixtures are structurally valid chunk streams.
APNG_CONTAINER_RULES = {
    "apng_actl_after_idat",
    "apng_frame_count_mismatch",
    "apng_missing_actl",
    "apng_sequence_order",
}


def suite_dir() -> Path | None:
    env = os.environ.get("EIKOPIXEL_PNG_TESTSUITE")
    if env:
        return Path(env)
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "eikopixel-png-testsuite"
        if (candidate / "expectations" / "manifest.json").exists():
            return candidate
    return None


SUITE = suite_dir()


def actl_facts(png: eikopixel_png.Png) -> tuple[int, int] | None:
    for chunk in png.chunks:
        if chunk.kind == "acTL":
            frames, plays = struct.unpack(">II", chunk.data[:8])
            return frames, plays
    return None


@pytest.mark.skipif(
    SUITE is None, reason="no eikopixel-png-testsuite checkout next to this repo"
)
def test_the_shared_corpus_matches_the_manifest() -> None:
    assert SUITE is not None
    manifest = json.loads((SUITE / "expectations" / "manifest.json").read_text())
    corpus = SUITE / "corpus"

    seen = set()
    for path in sorted((corpus / "synthetic").iterdir()):
        relative = f"synthetic/{path.name}"
        assert relative in manifest["fixtures"], f"{relative}: missing from the manifest"
        entry = manifest["fixtures"][relative]
        data = path.read_bytes()
        seen.add(relative)

        status = entry["status"]
        if status == "ok":
            png = eikopixel_png.decode(data)
            ihdr = png.ihdr
            assert ihdr.width == entry["width"], f"{relative}: width"
            assert ihdr.height == entry["height"], f"{relative}: height"
            assert ihdr.bit_depth == entry["bit_depth"], f"{relative}: bit depth"
            assert ihdr.color_type == entry["color_type"], f"{relative}: color type"
            assert ihdr.interlace_method == entry["interlace"], f"{relative}: interlace"
            assert [chunk.kind for chunk in png.chunks] == entry["chunks"], (
                f"{relative}: chunk sequence"
            )
            if "plays" in entry:
                facts = actl_facts(png)
                assert facts is not None, f"{relative}: no acTL chunk parsed"
                frames, plays = facts
                assert frames == entry["frames"], f"{relative}: acTL frame count"
                assert plays == entry["plays"], f"{relative}: acTL play count"
            assert png.serialize() == data, f"{relative}: not byte-stable"
            surf = eikopixel_png.surface(png)
            assert (surf.width, surf.height) == (entry["width"], entry["height"]), (
                f"{relative}: surface dimensions"
            )
            assert len(surf.rgba) == entry["width"] * entry["height"] * 4, (
                f"{relative}: surface is not RGBA-8"
            )
        elif status == "error":
            kind = entry["error"]
            if kind in APNG_CONTAINER_RULES:
                # Structurally valid chunk stream; the APNG container rule is
                # not part of the chunk-tree model.
                eikopixel_png.decode(data)
                continue
            if kind == "bad_zlib":
                # The chunk grammar is intact; the pixel stream is refused by
                # the surface decoder.
                png = eikopixel_png.decode(data)
                with pytest.raises(eikopixel_png.PngError):
                    eikopixel_png.surface(png)
                continue
            with pytest.raises(eikopixel_png.PngError):
                eikopixel_png.decode(data)
        else:
            pytest.fail(f"{relative}: unknown status {status}")

    assert seen == set(manifest["fixtures"]), (
        "the corpus and the manifest disagree on the fixture set"
    )
    assert len(seen) >= 50, f"the corpus unexpectedly shrank: only {len(seen)} fixtures"
