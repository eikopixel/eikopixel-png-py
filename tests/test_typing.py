"""PEP 561 type information: the stub and py.typed marker ship with the package."""

from __future__ import annotations

import importlib.resources
import re

import eikopixel_png


def test_package_ships_pep561_type_information():
    package = importlib.resources.files("eikopixel_png")
    assert (package / "py.typed").is_file()
    stub = (package / "__init__.pyi").read_text(encoding="utf-8")
    assert "__version__: str" in stub
    assert "SIGNATURE: builtins.bytes" in stub
    for name in eikopixel_png.__all__:
        if name in ("__version__", "SIGNATURE"):
            continue
        if name[0].isupper():
            assert re.search(rf"^class {name}\b", stub, re.M), f"{name} missing from the stub"
        else:
            assert re.search(rf"^def {name}\b", stub, re.M), f"{name} missing from the stub"
