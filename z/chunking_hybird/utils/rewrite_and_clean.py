from __future__ import annotations

import re
import unicodedata
from typing import Optional, Tuple

# -------------------------
# Regex helpers
# -------------------------
IMG_MD_RE = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')

DOCLING_IMG_COMMENT_RE = re.compile(r"<!--\s*Image\s*-->\s*", flags=re.IGNORECASE)
DOCLING_IMG_MISSING_RE = re.compile(
    r"<!--\s*🖼️❌\s*Image not available\..*?-->",
    flags=re.DOTALL
)

PAGE_MARKERS = [
    re.compile(r"^\s*---\s*Page\s+(\d+)\s*---\s*$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*<!--\s*Page\s+(\d+)\s*-->\s*$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*#\s*Page\s+(\d+)\s*$", re.IGNORECASE | re.MULTILINE),
]

_UNI_HEX_RE = re.compile(r"/uni([0-9a-fA-F]{4,6})")


def fix_uni_glyphs(text: str) -> str:
    """'/uni1EBF' -> 'ế'."""
    def repl(m: re.Match) -> str:
        cp = int(m.group(1), 16)
        try:
            return chr(cp)
        except ValueError:
            return m.group(0)

    return _UNI_HEX_RE.sub(repl, text)


def normalize_weird_case(text: str) -> str:
    """
    Heuristic giảm loạn hoa/thường.
    - Giữ acronym ngắn viết hoa (QR, GDP...)
    - Token có cả hoa + thường => Title-case
    """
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
    """
    Fix các ký tự unicode lạ do decode PDF lỗi -> tiếng Việt đúng.
    Mapping theo dataset bạn scan được.
    """
    # 1) Normalize NFC để ghép dấu
    text = unicodedata.normalize("NFC", text)

    # 2) Mapping bạn có
    text = text.replace("𞼜", "ực")  # th𞼜 -> thực
    text = text.replace("𞻺", "ữa")  # b𞻺 -> bữa
    text = text.replace("𞼚", "ựa")  # nh𞼚 -> nhựa
    text = text.replace("𞫼", "ắc")  # kh𞫼 -> khắc

    # 3) Mapping mới bạn detect
    text = text.replace("", "*")   # ký tự star/bullet
    text = text.replace("𞼌", "ực")  # Th𞼌 -> Thực

    # 4) dọn combining accent lẻ
    text = text.replace("\u0301", "")

    return text  # ✅ FIX BUG: phải return


def strip_docling_comments(md: str) -> str:
    md = DOCLING_IMG_MISSING_RE.sub("", md)
    md = DOCLING_IMG_COMMENT_RE.sub("", md)
    return md


def md_keep_image_links(md: str) -> str:
    """
    Giữ markdown (bao gồm ![](...)), nhưng:
    - remove comment rác
    - fix glyph
    - normalize casing
    """
    md = strip_docling_comments(md)
    md = re.sub(r"\n{3,}", "\n\n", md).strip()

    md = fix_uni_glyphs(md)
    md = fix_weird_vietnamese_glyph_noise(md)
    md = normalize_weird_case(md)
    return md


def md_to_raw_text(md: str) -> str:
    """
    Text raw:
    - bỏ ảnh markdown
    - bỏ markdown formatting cơ bản
    - fix glyph
    - normalize casing
    """
    md = strip_docling_comments(md)

    md = re.sub(r"```.*?```", "", md, flags=re.DOTALL)          # code fences
    md = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", md)               # images
    md = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)           # links -> text
    md = re.sub(r"^\s*#{1,6}\s+", "", md, flags=re.MULTILINE)  # headings
    md = md.replace("**", "").replace("__", "").replace("*", "").replace("_", "")
    md = re.sub(r"^\s*[-*]\s+", "", md, flags=re.MULTILINE)    # bullets
    md = re.sub(r"\n{3,}", "\n\n", md).strip()

    md = fix_uni_glyphs(md)
    md = fix_weird_vietnamese_glyph_noise(md)
    md = normalize_weird_case(md)
    return md


def slice_markdown_first_n_pages(md_text: str, n_pages: int) -> Tuple[str, bool]:
    """Slice markdown theo marker trang nếu có."""
    matches = []
    for pat in PAGE_MARKERS:
        for m in pat.finditer(md_text):
            page = int(m.group(1))
            matches.append((m.start(), m.end(), page))

    if not matches:
        return md_text, False

    matches.sort(key=lambda x: x[0])

    start_pos = None
    for s, e, p in matches:
        if p == 1:
            start_pos = s
            break
    if start_pos is None:
        start_pos = matches[0][0]

    end_pos = None
    for i, (s, e, p) in enumerate(matches):
        if p == n_pages:
            end_pos = matches[i + 1][0] if i + 1 < len(matches) else len(md_text)
            break

    if end_pos is None:
        end_pos = len(md_text)

    return md_text[start_pos:end_pos], True


def fallback_slice_by_chars(md_text: str, n_pages: Optional[int]) -> str:
    """Nếu markdown không có marker trang -> cắt nhanh theo ký tự để test."""
    if not n_pages or n_pages <= 0:
        return md_text

    approx_chars_per_page = 6000
    return md_text[: n_pages * approx_chars_per_page]
