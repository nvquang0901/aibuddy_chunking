from __future__ import annotations

import json
import hashlib
import logging
import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Union

from tqdm import tqdm

from extract_text_and_heading import run_one_pdf


# -------------------------
# Logging control
# -------------------------
def suppress_third_party_logs() -> None:
    """
    Reduce noisy logs from docling / rapidocr / transformers.
    Call early (before docling import runs heavy stuff).
    """
    # Common noisy loggers
    for name in [
        "docling",
        "docling_core",
        "docling_defaults",
        "rapidocr",
        "RapidOCR",
        "onnxruntime",
        "transformers",
        "PIL",
    ]:
        logging.getLogger(name).setLevel(logging.ERROR)

    # Root logger default
    logging.getLogger().setLevel(logging.WARNING)

    # Transformers also respects this env
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def safe_flat_output_name(pdf_path: Path, rel_path: Path) -> str:
    """
    Create a flat txt filename that is stable and avoids collisions.
    Example: "Hanh trinh li tuong lop 4 RUOT 26-8.txt"
    If collision risk: append short hash of relative path.
    """
    stem = pdf_path.stem
    rel_str = str(rel_path).replace("\\", "/")
    h = hashlib.md5(rel_str.encode("utf-8")).hexdigest()[:8]
    return f"{stem}__{h}.txt"


def run_folder_pdfs_flat_txt(
    input_pdf_dir: Union[str, Path],
    *,
    output_text_dir: Union[str, Path],
    prototypes_path: Union[str, Path],
    labels_heading_json: Union[str, Path],
    # pass-through options
    n_pages: Optional[int] = None,
    test_fast: bool = True,
    clip_score_threshold: float = 0.9,
    clip_device: Optional[str] = None,
    drop_unlabeled_images: bool = True,
    label_mode: str = "artifacts",   # "artifacts" or "referenced"
    recursive: bool = True,
    overwrite: bool = False,
    # always cleanup
    cleanup_work: bool = True,
    # where temp work happens (auto, will be deleted per file)
    work_root: Optional[Union[str, Path]] = None,
) -> Dict[str, int]:
    """
    Run pipeline for all PDFs in a folder and output ONLY flat .txt files.

    Output:
      - output_text_dir/*.txt  (one txt per pdf)

    Work:
      - creates a per-pdf work folder under work_root (or output_text_dir/_work_tmp),
        then deletes it after producing txt (cleanup_work=True).
    """
    suppress_third_party_logs()

    input_pdf_dir = Path(input_pdf_dir).resolve()
    output_text_dir = Path(output_text_dir).resolve()

    if not input_pdf_dir.exists():
        raise FileNotFoundError(f"input_pdf_dir not found: {input_pdf_dir}")

    output_text_dir.mkdir(parents=True, exist_ok=True)

    if work_root is None:
        work_root = output_text_dir / "_work_tmp"
    work_root = Path(work_root).resolve()
    work_root.mkdir(parents=True, exist_ok=True)

    pdf_paths = list(input_pdf_dir.rglob("*.pdf")) if recursive else list(input_pdf_dir.glob("*.pdf"))
    pdf_paths = [p for p in pdf_paths if p.is_file()]
    pdf_paths.sort(key=lambda p: str(p).lower())

    stats = {"total": len(pdf_paths), "ok": 0, "skipped": 0, "failed": 0}
    failures: List[Dict[str, str]] = []

    pbar = tqdm(pdf_paths, desc="Processing PDFs", unit="pdf")

    for pdf_path in pbar:
        rel = pdf_path.relative_to(input_pdf_dir)

        # flat output name
        out_name = safe_flat_output_name(pdf_path, rel)
        out_txt_path = output_text_dir / out_name

        if out_txt_path.exists() and not overwrite:
            stats["skipped"] += 1
            pbar.set_postfix({"ok": stats["ok"], "skip": stats["skipped"], "fail": stats["failed"]})
            continue

        # per-file work dir
        per_pdf_work_dir = work_root / rel.with_suffix("")  # keep sub-structure in temp to avoid collisions
        per_pdf_work_dir.mkdir(parents=True, exist_ok=True)

        try:
            meta = run_one_pdf(
                pdf_path=pdf_path,
                out_dir=per_pdf_work_dir,
                prototypes_path=prototypes_path,
                n_pages=n_pages,
                test_fast=test_fast,
                keep_docling_dir=True,  # keep during run; we will delete whole per_pdf_work_dir after
                clip_score_threshold=clip_score_threshold,
                path_labels_heading=labels_heading_json,
                clip_device=clip_device,
                drop_unlabeled_images=drop_unlabeled_images,
                label_mode=label_mode,
            )

            produced_txt = per_pdf_work_dir / "raw_with_headings.txt"
            if not produced_txt.exists():
                raise FileNotFoundError(f"Pipeline did not produce: {produced_txt}")

            out_txt_path.write_text(
                produced_txt.read_text(encoding="utf-8", errors="ignore"),
                encoding="utf-8",
            )

            stats["ok"] += 1
            pbar.set_postfix({"ok": stats["ok"], "skip": stats["skipped"], "fail": stats["failed"]})

        except Exception as e:
            stats["failed"] += 1
            failures.append({"pdf": str(pdf_path), "error": repr(e)})
            pbar.set_postfix({"ok": stats["ok"], "skip": stats["skipped"], "fail": stats["failed"]})

        finally:
            if cleanup_work:
                shutil.rmtree(per_pdf_work_dir, ignore_errors=True)

    # remove global tmp root if empty (or always remove)
    if cleanup_work:
        shutil.rmtree(work_root, ignore_errors=True)

    (output_text_dir / "_failures.json").write_text(
        json.dumps(failures, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (output_text_dir / "_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return stats


if __name__ == "__main__":
    stats = run_folder_pdfs_flat_txt(
        input_pdf_dir=r"E:\QuangNV\dataset_lession\documents_splits\htlt\Lop2\general",
        output_text_dir=r"E:\QuangNV\Chunking_Final\z\chunking_super_hybrid\outputs\htlt\Class_2",
        prototypes_path=r".\assets\prototypes_heading.pt",
        labels_heading_json=r".\labels_heading.json",
        n_pages=None,
        test_fast=True,
        clip_score_threshold=0.9,
        clip_device=None,
        drop_unlabeled_images=True,
        label_mode="artifacts",
        recursive=True,
        overwrite=False,
        cleanup_work=True,
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))