from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling_core.types.doc import ImageRefMode

from utils.clean_text import (
    IMG_MD_RE,
    fallback_slice_by_chars,
    slice_markdown_first_n_pages,
    md_keep_image_links,
    md_to_raw_text,
)


@dataclass
class DoclingExtractResult:
    pdf_path: str
    md_path: str
    docling_dir: str
    n_pages_requested: Optional[int]
    page_slicing_used_markers: bool
    raw_text: str
    raw_with_images: str
    images: List[Dict[str, Any]]


def _resolve_md_image_path(md_dir: Path, rel_path: str) -> Path:
    p = rel_path.strip().strip('"').strip("'").replace("\\", os.sep).replace("/", os.sep)
    p = os.path.normpath(p)
    return (md_dir / p).resolve()


def extract_pdf_no_ocr(
    pdf_path: Union[str, Path],
    *,
    n_pages: Optional[int] = None,
    out_dir: Union[str, Path],
    test_fast: bool = True,
    keep_docling_dir: bool = True,
) -> DoclingExtractResult:
    """
    Convert PDF -> markdown referenced images (no OCR), slice pages, produce:
      - raw_text (clean)
      - raw_with_images (markdown clean)
      - images (list of referenced images)
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    docling_dir = out_dir / "_docling"
    docling_dir.mkdir(parents=True, exist_ok=True)

    # 1) Docling convert (NO OCR)
    pipeline_options = PdfPipelineOptions()
    pipeline_options.images_scale = 1.2 if test_fast else 2.0
    pipeline_options.generate_page_images = False
    pipeline_options.generate_picture_images = True

    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)}
    )
    res = converter.convert(pdf_path)
    doc = res.document

    # 2) Save markdown referenced assets
    md_path = docling_dir / f"{pdf_path.stem}.md"
    doc.save_as_markdown(md_path, image_mode=ImageRefMode.REFERENCED)
    md_full = md_path.read_text(encoding="utf-8", errors="ignore")

    # 3) Slice pages
    if not n_pages or n_pages <= 0:
        md_slice = md_full
        used_page_markers = False
    else:
        md_slice, used_page_markers = slice_markdown_first_n_pages(md_full, n_pages=n_pages)
        if not used_page_markers:
            md_slice = fallback_slice_by_chars(md_full, n_pages=n_pages)

    # 4) Build text outputs
    raw_text = md_to_raw_text(md_slice)
    raw_with_images = md_keep_image_links(md_slice)

    # 5) Build images list (do not copy images)
    md_dir = md_path.parent
    images: List[Dict[str, Any]] = []
    seen: set[str] = set()

    for m in IMG_MD_RE.finditer(md_slice):
        rel = m.group(1).strip()
        abs_src = _resolve_md_image_path(md_dir, rel)
        key = str(abs_src)
        if key in seen:
            continue
        seen.add(key)
        images.append({
            "image_path_rel_in_md": rel,
            "image_path_abs": str(abs_src),
            "exists": abs_src.exists(),
        })

    if not keep_docling_dir:
        # NOTE: pipeline.py sẽ quyết định xoá hay giữ
        pass

    return DoclingExtractResult(
        pdf_path=str(pdf_path),
        md_path=str(md_path),
        docling_dir=str(docling_dir),
        n_pages_requested=n_pages,
        page_slicing_used_markers=used_page_markers,
        raw_text=raw_text,
        raw_with_images=raw_with_images,
        images=images,
    )
