from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional, Union

from docling_extract import extract_pdf_no_ocr

# ✅ CLIP detect
from clip_detect import ClipHeadingDetector
from utils.clip_label_embedding import load_prototypes

# ✅ NEW: inject headings
from heading_inject import inject_headings_from_labels_tsv, write_injected_text


def _export_hits_tsv(hits, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        f.write("image_path\tlabel\tscore\n")
        for h in hits:
            f.write(f"{h.image_path}\t{h.label}\t{h.score:.6f}\n")


def run_extract(
    pdf_path: Union[str, Path],
    *,
    out_dir: Union[str, Path] = "outputs/out",
    n_pages: Optional[int] = None,
    test_fast: bool = True,
    keep_docling_dir: bool = True,

    # ✅ CLIP detect options
    enable_clip_detect: bool = True,
    prototypes_path: Union[str, Path] = "assets/prototypes.pt",
    clip_score_threshold: float = 0.9,
    clip_device: Optional[str] = None,

    # ✅ optional: label artifacts folder instead of referenced images
    label_artifacts_folder: bool = False,

    # ✅ NEW: inject heading options
    enable_heading_inject: bool = True,
    drop_unlabeled_images: bool = True,
) -> dict:
    """
    Orchestrator:
      - Extract text/images via docling (no OCR)
      - (Optional) Detect heading icons via CLIP prototypes
      - (Optional) Inject headings into raw_with_images.txt -> raw_with_headings.txt

    Outputs in out_dir:
      raw_text.txt
      raw_with_images.txt
      images.json
      meta.json
      clip_hits.json      (if enable_clip_detect)
      labels.tsv          (if enable_clip_detect)
      raw_with_headings.txt (if enable_heading_inject and enable_clip_detect)
      _docling/           (optional)
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1) Docling extract
    result = extract_pdf_no_ocr(
        pdf_path,
        n_pages=n_pages,
        out_dir=out_dir,
        test_fast=test_fast,
        keep_docling_dir=keep_docling_dir,
    )

    # 2) Write extract outputs
    raw_text_path = out_dir / "raw_text.txt"
    raw_with_images_path = out_dir / "raw_with_images.txt"
    images_json_path = out_dir / "images.json"
    meta_path = out_dir / "meta.json"

    raw_text_path.write_text(result.raw_text, encoding="utf-8")
    raw_with_images_path.write_text(result.raw_with_images, encoding="utf-8")
    images_json_path.write_text(
        json.dumps(result.images, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    meta = {
        "pdf": result.pdf_path,
        "n_pages_requested": result.n_pages_requested,
        "page_slicing_used_markers": result.page_slicing_used_markers,
        "docling_markdown_path": result.md_path,
        "docling_dir": result.docling_dir,
        "raw_text_path": str(raw_text_path),
        "raw_with_images_path": str(raw_with_images_path),
        "images_json_path": str(images_json_path),
        "test_fast": test_fast,
    }

    # 3) CLIP detect
    clip_hits = None
    labels_tsv_path = out_dir / "labels.tsv"

    if enable_clip_detect:
        prototypes = load_prototypes(prototypes_path)
        detector = ClipHeadingDetector(prototypes=prototypes, device=clip_device)

        if label_artifacts_folder:
            artifacts_dir = None
            docling_dir = Path(result.docling_dir)
            candidates = [p for p in docling_dir.glob("*_artifacts") if p.is_dir()]
            if candidates:
                artifacts_dir = sorted(candidates, key=lambda p: p.name)[-1]

            if artifacts_dir is None:
                clip_hits = []
            else:
                from clip_detect import collect_images
                img_paths = collect_images(artifacts_dir, recursive=False)
                clip_hits = detector.label_images(
                    img_paths,
                    score_threshold=clip_score_threshold,
                )
            meta["clip_mode"] = "artifacts_folder"
        else:
            img_paths = [
                Path(x["image_path_abs"])
                for x in result.images
                if x.get("exists") and x.get("image_path_abs")
            ]
            clip_hits = detector.label_images(
                img_paths,
                score_threshold=clip_score_threshold,
            )
            meta["clip_mode"] = "referenced_images"

        # write clip outputs
        clip_hits_path = out_dir / "clip_hits.json"

        clip_hits_path.write_text(
            json.dumps([h.__dict__ for h in clip_hits], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        _export_hits_tsv(clip_hits, labels_tsv_path)

        meta["clip_enabled"] = True
        meta["clip_score_threshold"] = clip_score_threshold
        meta["clip_hits_path"] = str(clip_hits_path)
        meta["labels_tsv_path"] = str(labels_tsv_path)
        meta["clip_prototypes_path"] = str(prototypes_path)
        meta["clip_num_hits"] = len(clip_hits)
    else:
        meta["clip_enabled"] = False

    # 4) ✅ Inject headings (replace image links -> "## Heading: ...")
    if enable_heading_inject and enable_clip_detect:
        injected = inject_headings_from_labels_tsv(
            label_tsv_path=str(labels_tsv_path),
            text_with_image_path=str(raw_with_images_path),
            drop_unlabeled_images=drop_unlabeled_images,
        )

        raw_with_headings_path = out_dir / "raw_with_headings.txt"
        write_injected_text(str(raw_with_headings_path), injected)

        meta["heading_inject_enabled"] = True
        meta["raw_with_headings_path"] = str(raw_with_headings_path)
        meta["num_headings_inserted"] = injected.num_headings_inserted
        meta["num_images_dropped"] = injected.num_images_dropped
        meta["drop_unlabeled_images"] = drop_unlabeled_images
    else:
        meta["heading_inject_enabled"] = False

    # 5) Write meta
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if not keep_docling_dir:
        shutil.rmtree(out_dir / "_docling", ignore_errors=True)

    return meta


if __name__ == "__main__":
    meta = run_extract(
        pdf_path=r"E:\QuangNV\Chunking\data_book_pdf\htlt\LT\Hanh trinh li tuong lop 4 RUOT 26-8.pdf",
        out_dir="outputs/out_test_htlt_class_4_all",
        n_pages=None,
        test_fast=True,
        keep_docling_dir=True,

        enable_clip_detect=True,
        prototypes_path="assets/prototypes.pt",
        clip_score_threshold=0.9,
        clip_device=None,
        label_artifacts_folder=False,

        enable_heading_inject=True,
        drop_unlabeled_images=True,
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
