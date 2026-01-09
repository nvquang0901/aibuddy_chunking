from __future__ import annotations

import unicodedata
import re
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF


_UNI_HEX_RE = re.compile(r"/uni([0-9a-fA-F]{4,6})")


def fix_uni_glyphs(text: str) -> str:
    """Replace occurrences like '/uni1EBF' with the actual character."""
    def repl(m: re.Match) -> str:
        cp = int(m.group(1), 16)
        try:
            return chr(cp)
        except ValueError:
            return m.group(0)

    return _UNI_HEX_RE.sub(repl, text)


def normalize_weird_case(text: str) -> str:
    """Heuristic to reduce casing noise (keep short all-caps acronyms)."""
    import re

    def fix_tok(tok: str) -> str:
        if not tok or tok.isspace():
            return tok
        if tok.isupper() and len(tok) <= 5:
            return tok
        letters = [c for c in tok if c.isalpha()]
        if not letters:
            return tok
        has_upper = any(c.isupper() for c in letters)
        has_lower = any(c.islower() for c in letters)
        if has_upper and has_lower:
            low = tok.lower()
            return low[:1].upper() + low[1:] if len(low) > 1 else low
        return tok

    parts = re.split(r"(\s+)", text)
    return "".join(fix_tok(p) if not p.isspace() else p for p in parts)


def fix_weird_vietnamese_glyph_noise(text: str) -> str:
    """Apply common PDF-to-text glyph fixes (from notebooks).

    Add more mappings as you discover dataset-specific glyphs.
    """
    text = unicodedata.normalize("NFC", text)

    # known mappings from the notebooks
    text = text.replace("𞼜", "ực")
    text = text.replace("𞻺", "ữa")
    text = text.replace("𞼚", "ựa")
    text = text.replace("𞫼", "ắc")
    text = text.replace("", "*")
    text = text.replace("𞼌", "ực")
    # remove stray combining acute accent if left alone
    text = text.replace("\u0301", "")
    return text


def extract_text(pdf_path: str | Path, n_pages: Optional[int] = None) -> str:
    """Extract text from a PDF file using PyMuPDF and apply normalization.

    Args:
      pdf_path: path to PDF file
      n_pages: if provided and >0, extract only the first n_pages pages

    Returns:
      Normalized extracted text as a string.
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    doc = fitz.open(str(pdf_path))
    total = doc.page_count
    if n_pages is None or n_pages <= 0:
        pages = range(total)
    else:
        pages = range(min(n_pages, total))

    parts = []
    for i in pages:
        page = doc.load_page(i)
        parts.append(page.get_text("text"))

    text = "\n\n".join(parts).strip()

    # apply cleaning from notebooks
    text = fix_uni_glyphs(text)
    text = fix_weird_vietnamese_glyph_noise(text)
    text = normalize_weird_case(text)

    return text + "\n"


if __name__ == "__main__":
    import sys
    p = sys.argv[1] if len(sys.argv) > 1 else None
    if not p:
        print("Usage: python extractor.py /path/to/file.pdf")
    else:
        print(extract_text(p))
