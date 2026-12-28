"""Caelestia ControlCenter — Hardware control suite for ASUS laptops on Caelestia Shell."""

from __future__ import annotations

from pathlib import Path


def get_version() -> str:
    """Return the package semantic version from the repository VERSION file."""
    for parent in Path(__file__).resolve().parents:
        version_file = parent / "VERSION"
        if version_file.is_file():
            return version_file.read_text(encoding="utf-8").strip()
    return "1.0.0"


__version__ = get_version()
