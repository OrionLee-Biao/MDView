"""Local resources shared by the desktop reader and the HTML renderer."""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
PAGE = PACKAGE / 'page'
ASSETS = PACKAGE.parent / 'assets'
