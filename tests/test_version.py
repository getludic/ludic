"""``ludic.__version__``, which costs nothing until somebody asks for it."""

import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from unittest.mock import patch

import pytest

import ludic


def test_version() -> None:
    assert ludic.__version__ == version("ludic")


def test_an_unknown_name_is_still_an_error() -> None:
    with pytest.raises(AttributeError, match="'ludic' has no attribute 'Compnent'"):
        ludic.Compnent  # type: ignore[attr-defined]  # ty: ignore[missing-attribute]  # noqa: B018
    assert not hasattr(ludic, "__wrapped__")


def test_a_copy_without_a_package_has_no_version() -> None:
    # Tools ask every module for it with ``getattr(module, "__version__", None)``
    error = PackageNotFoundError("ludic")
    with patch("importlib.metadata.version", side_effect=error):
        assert getattr(ludic, "__version__", None) is None


def test_the_import_does_not_read_the_version() -> None:
    code = """
import sys
import ludic
assert "importlib.metadata" not in sys.modules
from ludic import __version__
from ludic import catalog
assert __version__ and catalog.__name__ == "ludic.catalog"
"""
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
