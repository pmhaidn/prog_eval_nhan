"""Register a Unicode TTF font for reportlab so Vietnamese diacritics render.

Lookup order: PDF_FONT_REGULAR / PDF_FONT_BOLD env vars, ./fonts/ in the project,
DejaVu / Noto / Liberation on Linux (``apt-get install fonts-dejavu-core``),
Arial / Segoe UI on Windows, Arial Unicode on macOS. Falls back to Helvetica
(with a warning) only when nothing is found.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional, Tuple

log = logging.getLogger(__name__)

_CANDIDATES = [
    ("fonts/DejaVuSans.ttf", "fonts/DejaVuSans-Bold.ttf"),
    ("fonts/NotoSans-Regular.ttf", "fonts/NotoSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
    ("/Library/Fonts/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf"),
]

_registered: Optional[Tuple[str, str]] = None


def register_unicode_font(project_root: Optional[str] = None) -> Tuple[str, str]:
    """Return (regular_font_name, bold_font_name) usable in reportlab styles."""
    global _registered
    if _registered:
        return _registered
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    root = Path(project_root or os.getcwd())
    candidates = []
    if os.getenv("PDF_FONT_REGULAR"):
        candidates.append((os.getenv("PDF_FONT_REGULAR"), os.getenv("PDF_FONT_BOLD") or os.getenv("PDF_FONT_REGULAR")))
    candidates += _CANDIDATES
    for reg, bold in candidates:
        reg_p = Path(reg) if Path(reg).is_absolute() else root / reg
        bold_p = Path(bold) if Path(bold).is_absolute() else root / bold
        if reg_p.exists():
            try:
                pdfmetrics.registerFont(TTFont("AppSans", str(reg_p)))
                pdfmetrics.registerFont(TTFont("AppSans-Bold", str(bold_p if bold_p.exists() else reg_p)))
                from reportlab.lib.fonts import addMapping
                addMapping("AppSans", 0, 0, "AppSans")
                addMapping("AppSans", 1, 0, "AppSans-Bold")
                addMapping("AppSans", 0, 1, "AppSans")
                addMapping("AppSans", 1, 1, "AppSans-Bold")
                _registered = ("AppSans", "AppSans-Bold")
                return _registered
            except Exception as e:  # pragma: no cover
                log.warning("Cannot register font %s: %s", reg_p, e)
    log.warning("No Unicode TTF font found; Vietnamese text in PDFs will not render. "
                "Install fonts-dejavu-core or set PDF_FONT_REGULAR.")
    _registered = ("Helvetica", "Helvetica-Bold")
    return _registered


def escape_para(text) -> str:
    """Escape text for reportlab Paragraph mini-markup."""
    from xml.sax.saxutils import escape
    return escape("" if text is None else str(text))
