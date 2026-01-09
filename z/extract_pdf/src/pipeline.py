from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .utils.clean_text import fix_uni_glyphs, fix_weird_vietnamese_glyph_noise, normalize_weird_case

# Prefer docling-based extractor if available; otherwise fallback to PyMuPDF-based extractor
try:
    from .docling_extract import extract_pdf_text_and_images_no_ocr as docling_extract
except Exception:
    docling_extract = None

# Try to load a PyMuPDF-based extractor. We attempt a few strategies so this
# pipeline works when run from a notebook or as a module inside the workspace.
fitz_extract_text = None
try:
    # Common-case: inner package import
    from extract_pdf.extractor import extract_text as fitz_extract_text
except Exception:
    # Fallback: import by file path relative to this file (project layout)
    try:
        import importlib.util
        from pathlib import Path

        this_file = Path(__file__).resolve()
        project_root = this_file.parent.parent  # src/.. -> project root
        extractor_path = project_root / "extract_pdf" / "extractor.py"
        if extractor_path.exists():
            spec = importlib.util.spec_from_file_location("_local_extract_pdf_extractor", str(extractor_path))
            mod = importlib.util.module_from_spec(spec)  # type: ignore
            loader = spec.loader  # type: ignore
            assert loader is not None
            loader.exec_module(mod)  # type: ignore
            fitz_extract_text = getattr(mod, "extract_text")
    except Exception:
        fitz_extract_text = None


def run_pdf_to_text(pdf_path: str | Path, out_dir: str | Path, n_pages: Optional[int] = None, use_docling: bool = False) -> dict:
    """Main pipeline: extract text (and optionally images) from a PDF and write outputs.

    Returns meta dict with paths.
    """
    pdf_path = Path(pdf_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = {"pdf": str(pdf_path), "n_pages_requested": n_pages}

    if use_docling and docling_extract is not None:
        # docling extractor returns meta containing paths and raw text
        meta_res = docling_extract(pdf_path=pdf_path, n_pages=n_pages, out_dir=out_dir, test_fast=True, keep_docling_dir=True)
        return meta_res

    # fallback: extract text using PyMuPDF-based extractor if available
    if fitz_extract_text is None:
        raise RuntimeError("No PDF extractor available: install PyMuPDF or docling.")

    text = fitz_extract_text(pdf_path, n_pages=n_pages)

    # additional normalization (already applied inside extractor, but safe to run)
    text = fix_uni_glyphs(text)
    text = fix_weird_vietnamese_glyph_noise(text)
    text = normalize_weird_case(text)

    raw_text_path = out_dir / "raw_text.txt"
    raw_text_path.write_text(text, encoding="utf-8")

    meta.update({
        "raw_text_path": str(raw_text_path),
        "page_slicing_used_markers": False,
    })

    # write meta.json
    meta_path = out_dir / "meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    return meta


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--pages", type=int, default=0)
    p.add_argument("--docling", action="store_true")
    args = p.parse_args()
    n_pages = args.pages if args.pages and args.pages > 0 else None
    meta = run_pdf_to_text(args.pdf, args.out, n_pages=n_pages, use_docling=args.docling)
    print("Done. meta:")
    print(meta)
