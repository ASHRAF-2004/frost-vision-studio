"""Release metadata must agree, and brand artwork must render without fonts."""
from pathlib import Path
import re

from PIL import Image

from frostvision import __version__

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def test_every_versioned_file_matches_the_application():
    comma = ", ".join(__version__.split(".")) + ", 0"
    expected = {
        "pyproject.toml": [f'version = "{__version__}"'],
        "packaging/windows.iss": [f'#define AppVersion "{__version__}"', "VersionInfoVersion={#AppVersion}"],
        "packaging/version-info.txt": [f"filevers=({comma})", f"prodvers=({comma})",
                                       f"'FileVersion', '{__version__}'", f"'ProductVersion', '{__version__}'"],
        "scripts/build.py": [f'VERSION = "{__version__}"'],
        "scripts/fetch_sources.py": [f'VERSION = "{__version__}"', f"Studio {__version__}.", f"tree/v{__version__}"],
        "docs/INSTALLATION.md": [f"FrostVisionStudio-{__version__}-windows-x64-setup.exe"],
        "CHANGELOG.md": [f"## {__version__} "],
    }
    missing = [(name, text) for name, texts in expected.items() for text in texts if text not in read(name)]
    assert not missing


def test_brand_artwork_does_not_depend_on_fonts():
    artwork = list((ROOT / "assets/brand").glob("*.svg"))
    assert artwork
    for path in artwork:
        assert not re.search(r"<text|font-family", path.read_text(encoding="utf-8")), path.name


def test_icon_has_every_windows_size():
    with Image.open(ROOT / "assets/icon.ico") as icon:
        assert {16, 20, 24, 32, 40, 48, 64, 256} <= {width for width, _ in icon.info["sizes"]}
