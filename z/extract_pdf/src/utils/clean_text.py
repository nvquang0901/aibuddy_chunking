from __future__ import annotations

import unicodedata
import re
from pathlib import Path
from typing import Dict

IMG_MD_RE = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')
DOCLING_IMG_COMMENT_RE = re.compile(r"<!--\s*Image\s*-->\s*", flags=re.IGNORECASE)
DOCLING_IMG_MISSING_RE = re.compile(r"<!--\s*🖼️❌\s*Image not available\..*?-->", flags=re.DOTALL)
_UNI_HEX_RE = re.compile(r"/uni([0-9a-fA-F]{4,6})")


def fix_uni_glyphs(text: str) -> str:
    def repl(m: re.Match) -> str:
        cp = int(m.group(1), 16)
        try:
            return chr(cp)
        except ValueError:
            return m.group(0)

    return _UNI_HEX_RE.sub(repl, text)


def normalize_weird_case(text: str) -> str:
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
    text = unicodedata.normalize("NFC", text)
    text = text.replace("𞼜", "ực")
    text = text.replace("𞻺", "ữa")
    text = text.replace("𞼚", "ựa")
    text = text.replace("𞫼", "ắc")
    text = text.replace("", "*")
    text = text.replace("𞼌", "ực")
    text = text.replace("\u0301", "")
    return text


def md_to_raw_text(md: str) -> str:
    md = DOCLING_IMG_MISSING_RE.sub("", md)
    md = DOCLING_IMG_COMMENT_RE.sub("", md)
    md = re.sub(r"```.*?```", "", md, flags=re.DOTALL)
    md = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", md)
    md = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    md = re.sub(r"^\s*#{1,6}\s+", "", md, flags=re.MULTILINE)
    md = md.replace("**", "").replace("__", "").replace("*", "").replace("_", "")
    md = re.sub(r"^\s*[-*]\s+", "", md, flags=re.MULTILINE)
    md = re.sub(r"\n{3,}", "\n\n", md).strip()
    md = fix_uni_glyphs(md)
    md = fix_weird_vietnamese_glyph_noise(md)
    md = normalize_weird_case(md)
    return md


def md_keep_image_links(md: str) -> str:
    md = DOCLING_IMG_MISSING_RE.sub("", md)
    md = DOCLING_IMG_COMMENT_RE.sub("", md)
    md = re.sub(r"\n{3,}", "\n\n", md).strip()
    md = fix_uni_glyphs(md)
    md = fix_weird_vietnamese_glyph_noise(md)
    md = normalize_weird_case(md)
    return md


def resolve_md_image_path(md_dir: Path, rel_path: str) -> Path:
    p = rel_path.strip().strip('"').strip("'").replace("\\", "/")
    p = p.replace("/", "/")
    return (md_dir / Path(p)).resolve()


def load_label_tsv(label_path: str) -> Dict[str, str]:
    p = Path(label_path)
    mapping: Dict[str, str] = {}
    if not p.exists():
        return mapping
    for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines()):
        line = line.strip()
        if not line:
            continue
        if i == 0 and line.lower().startswith("filename"):
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        filename = parts[0].strip()
        label = parts[1].strip()
        if filename and label:
            mapping[filename] = label
    return mapping
