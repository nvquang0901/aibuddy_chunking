from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Optional, Union

try:
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling_core.types.doc import ImageRefMode
except Exception:
    # docling not installed; functions will raise if used.
    InputFormat = None


def extract_pdf_text_and_images_no_ocr(
    pdf_path: Union[str, Path],
    n_pages: Optional[int],
    out_dir: Union[str, Path],
    test_fast: bool = True,
    keep_docling_dir: bool = True,
) -> dict[str, Any]:
    """Extract using docling (if installed). This mirrors the notebook implementation.

    If docling is not installed, this raises ImportError.
    """
    if InputFormat is None:
        raise ImportError("docling is not installed in this environment")

    pdf_path = Path(pdf_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    pipeline_options = PdfPipelineOptions()
    pipeline_options.images_scale = 1.2 if test_fast else 2.0
    pipeline_options.generate_page_images = False
    pipeline_options.generate_picture_images = True

    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)}
    )
    res = converter.convert(pdf_path)
    doc = res.document

    docling_dir = out_dir / "_docling"
    docling_dir.mkdir(parents=True, exist_ok=True)

    md_path = docling_dir / f"{pdf_path.stem}.md"
    doc.save_as_markdown(md_path, image_mode=ImageRefMode.REFERENCED)
    md_full = md_path.read_text(encoding="utf-8", errors="ignore")

    # We preserve markdown with image references and also produce a cleaned
    # raw text (images removed) using utilities in this package.
    try:
        from .utils.clean_text import md_to_raw_text, md_keep_image_links, IMG_MD_RE, resolve_md_image_path
    except Exception:
        # If utils not available, fall back to naive behavior
        def md_to_raw_text(x):
            return x
        def md_keep_image_links(x):
            return x
        IMG_MD_RE = None
        def resolve_md_image_path(md_dir, rel):
            return Path(rel)

    md_with_images = md_keep_image_links(md_full)
    raw_text = md_to_raw_text(md_full)

    raw_text_path = out_dir / "raw_text.txt"
    md_with_images_path = out_dir / "raw_with_images.txt"

    md_with_images_path.write_text(md_with_images, encoding="utf-8")
    raw_text_path.write_text(raw_text, encoding="utf-8")

    # Build images.json by scanning image links in the markdown and resolving paths
    images = []
    if IMG_MD_RE is not None:
        md_dir = md_path.parent
        for m in IMG_MD_RE.finditer(md_with_images):
            rel = m.group(1).strip()
            abs_src = resolve_md_image_path(md_dir, rel)
            images.append({
                "image_path_rel_in_md": rel,
                "image_path_abs": str(abs_src),
                "exists": abs_src.exists(),
            })

    images_json_path = out_dir / "images.json"
    images_json_path.write_text(json.dumps(images, ensure_ascii=False, indent=2), encoding="utf-8")

    meta = {
        "pdf": str(pdf_path),
        "n_pages_requested": n_pages,
        "page_slicing_used_markers": False,
        "docling_markdown_path": str(md_path),
        "raw_text_path": str(raw_text_path),
        "raw_with_images_path": str(md_with_images_path),
        "images_json_path": str(images_json_path),
        "docling_dir": str(docling_dir),
    }

    if not keep_docling_dir:
        shutil.rmtree(docling_dir, ignore_errors=True)

    return meta
