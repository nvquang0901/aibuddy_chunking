# =========================
# 1) DOCling parse PDF -> Markdown (image refs)
# =========================
import os
import re
import json
from pathlib import Path
from typing import List, Optional, Tuple, Dict

from docling_core.types.doc import ImageRefMode
from docling_core.types.doc import PictureItem, TableItem
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from vision_image import describe_image_for_chunk

# =========================
# 2) Chunking helpers
# =========================
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")

def infer_bai_title(md: str) -> Optional[str]:
    """Lấy title bài từ heading có chứa 'BÀI' (ưu tiên level 1-3)."""
    for line in md.splitlines():
        m = HEADING_RE.match(line.strip())
        if not m:
            continue
        level = len(m.group(1))
        title = m.group(2).strip()
        if level <= 3 and re.search(r"\bBÀI\b|\bBai\b|\bBài\b", title, flags=re.IGNORECASE):
            return title
    return None

def infer_bai_number_from_title(title: Optional[str]) -> Optional[int]:
    if not title:
        return None
    m = re.search(r"\bBÀI\b\s*(\d+)", title, flags=re.IGNORECASE)
    if m:
        return int(m.group(1))
    return None

def chunk_by_level(md: str, level: int = 2) -> List[str]:
    """
    Chunk theo heading đúng cấp (mặc định: '##' => level=2).
    Mỗi chunk giữ nguyên markdown từ heading đó đến trước heading '##' tiếp theo.
    """
    lines = md.splitlines(keepends=True)
    chunks: List[str] = []
    current: List[str] = []
    started = False

    for line in lines:
        m = HEADING_RE.match(line.rstrip("\n").rstrip("\r"))
        if m and len(m.group(1)) == level:
            if started and current:
                chunks.append("".join(current).strip("\n"))
                current = []
            started = True

        if started:
            current.append(line)

    if started and current:
        chunks.append("".join(current).strip("\n"))
    return chunks

def get_chunk_heading(chunk_md: str) -> Optional[str]:
    """Lấy heading đầu tiên trong chunk (thường là '## ...')."""
    for line in chunk_md.splitlines():
        m = HEADING_RE.match(line.strip())
        if m:
            return m.group(2).strip()
    return None

def find_last_heading(lines: List[str], idx: int) -> Optional[str]:
    """Tìm heading gần nhất phía trên dòng idx."""
    for j in range(idx, -1, -1):
        m = HEADING_RE.match(lines[j].strip())
        if m:
            return m.group(2).strip()
    return None


# =========================
# 3) Vision: bạn giữ nguyên phần model + load_image + describe_image_for_chunk
#    (mình chỉ dùng lại hàm describe_image_for_chunk đã có của bạn)
# =========================
# NOTE: assume bạn đã có:
# - load_image(image_file, input_size=448, max_num=12)
# - describe_image_for_chunk(image_path, model, tokenizer, ...)
# - model, tokenizer đã load

IMAGE_MD_PATTERN = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')

def build_image_index_and_rewrite_md(
    md_text: str,
    md_path: str,
    model,
    tokenizer,
    lop: int,
    bai: Optional[int],
) -> Tuple[str, List[Dict]]:
    """
    - Thay tất cả ![](...) => 'Ảnh i'
    - Trả về:
        rewritten_md (string)
        image_chunks (list dict) -> để ghi jsonl
    """
    base_dir = os.path.dirname(md_path)

    def resolve_path(rel: str) -> str:
        """
        Fix bug scratch\\scratch\\...:
        - Normalize rel path
        - Nếu tồn tại ngay (relative to CWD) => dùng luôn
        - Nếu không => join base_dir (dir của md)
        """
        p = rel.strip().strip('"').strip("'")
        p = p.replace("\\", os.sep).replace("/", os.sep)
        p_norm = os.path.normpath(p)

        # absolute
        if os.path.isabs(p_norm):
            return p_norm

        # exists as-is (relative to current working dir)
        if os.path.exists(p_norm):
            return p_norm

        # fallback: relative to md dir
        return os.path.normpath(os.path.join(base_dir, p_norm))

    lines = md_text.splitlines()
    rewritten_lines: List[str] = []
    image_chunks: List[Dict] = []
    img_counter = 0

    for i, line in enumerate(lines):
        if not IMAGE_MD_PATTERN.search(line):
            rewritten_lines.append(line)
            continue

        def repl(match: re.Match) -> str:
            nonlocal img_counter
            img_counter += 1

            rel_path = match.group(1)
            abs_path = resolve_path(rel_path)

            heading = find_last_heading(lines, i)
            description = describe_image_for_chunk(abs_path, model, tokenizer)

            image_chunks.append({
                "bai": bai,
                "lop": lop,
                "image_id": img_counter,
                "ref": f"Ảnh {img_counter}",
                "source_md": os.path.normpath(md_path),
                "line_number": i + 1,
                "section_heading": heading,
                "image_path_rel": rel_path,
                "image_path_abs": abs_path,
                "description": description,
            })

            return f"Ảnh {img_counter}"

        new_line = IMAGE_MD_PATTERN.sub(repl, line)
        rewritten_lines.append(new_line)

    rewritten_md = "\n".join(rewritten_lines)
    return rewritten_md, image_chunks


def write_jsonl(path: str, items: List[Dict]):
    with open(path, "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")


def write_sections_json(path: str, sections: List[Dict]):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(sections, f, ensure_ascii=False, indent=2)


def build_sections_payload_json(rewritten_md: str, lop: int) -> List[Dict]:
    """
    Từ rewritten_md (đã thay ảnh thành Ảnh i) => chunk theo ## => ra list JSON:
    [
      {"bai": 1, "lop": 1, "heding": "...", "payload": "...."},
      ...
    ]
    """
    bai_title = infer_bai_title(rewritten_md)
    bai_num = infer_bai_number_from_title(bai_title)

    chunks = chunk_by_level(rewritten_md, level=2)
    out: List[Dict] = []

    for ch in chunks:
        heading = get_chunk_heading(ch) or ""
        out.append({
            "bai": bai_num,
            "lop": lop,
            "heding": heading,
            "payload": ch,
        })
    return out


# =========================
# 4) End-to-end: 1 PDF -> 2 JSON files
# =========================
def process_one_pdf(
    pdf_path: str | Path,
    out_dir: str | Path,
    model,
    tokenizer,
    lop: int = 1,
    images_scale: float = 2.0,
    generate_page_images: bool = True,
    generate_picture_images: bool = True,
) -> Tuple[str, str]:
    """
    Returns:
      sections_json_path, images_jsonl_path
    """
    pdf_path = Path(pdf_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = pdf_path.stem

    # --- docling convert ---
    pipeline_options = PdfPipelineOptions()
    pipeline_options.images_scale = images_scale
    pipeline_options.generate_page_images = generate_page_images
    pipeline_options.generate_picture_images = generate_picture_images

    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)}
    )
    conv_res = converter.convert(pdf_path)
    doc = conv_res.document

    # --- save markdown with referenced images ---
    md_path = out_dir / f"{stem}-with-image-refs.md"
    doc.save_as_markdown(md_path, image_mode=ImageRefMode.REFERENCED)

    # --- read md ---
    md_text = md_path.read_text(encoding="utf-8")

    # infer bai number once from original md (hoặc từ rewritten đều được)
    bai_title = infer_bai_title(md_text)
    bai_num = infer_bai_number_from_title(bai_title)

    # --- rewrite images -> 'Ảnh i' + build image jsonl chunks ---
    rewritten_md, image_chunks = build_image_index_and_rewrite_md(
        md_text=md_text,
        md_path=str(md_path),
        model=model,
        tokenizer=tokenizer,
        lop=lop,
        bai=bai_num,
    )

    # --- build section payload json from rewritten_md ---
    sections = build_sections_payload_json(rewritten_md, lop=lop)

    # --- write outputs ---
    sections_json_path = out_dir / f"{stem}-sections.json"
    images_jsonl_path = out_dir / f"{stem}-images.jsonl"

    write_sections_json(str(sections_json_path), sections)
    write_jsonl(str(images_jsonl_path), image_chunks)

    print(f"✅ Sections JSON: {sections_json_path}")
    print(f"✅ Images JSONL : {images_jsonl_path}")

    return str(sections_json_path), str(images_jsonl_path)
