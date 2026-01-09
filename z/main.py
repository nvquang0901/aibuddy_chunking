from __future__ import annotations
import unicodedata
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union, Optional

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling_core.types.doc import ImageRefMode

from __future__ import annotations
import unicodedata
import re
from pathlib import Path
from typing import Dict


from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Tuple

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Tuple

import torch
import torch.nn.functional as F
from PIL import Image
from transformers import CLIPProcessor, CLIPModel

# -------------------------
# Markdown helpers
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
    - Token có cả hoa + thường => đưa về Title-case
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


def fallback_slice_by_chars(md_text: str, n_pages: Optional[int]) -> str:
    """
    Nếu markdown không có marker trang -> cắt nhanh theo ký tự để test.
    Nếu n_pages=None/<=0 => lấy toàn bộ.
    """
    if not n_pages or n_pages <= 0:
        return md_text

    approx_chars_per_page = 6000  # chỉnh nếu cần
    return md_text[: n_pages * approx_chars_per_page]


def md_keep_image_links(md: str) -> str:
    """
    Giữ nguyên markdown (bao gồm ![](...)), nhưng:
    - remove comment rác
    - fix /uniXXXX
    - normalize casing
    """
    md = DOCLING_IMG_MISSING_RE.sub("", md)
    md = DOCLING_IMG_COMMENT_RE.sub("", md)
    md = re.sub(r"\n{3,}", "\n\n", md).strip()

    md = fix_uni_glyphs(md)
    md = fix_weird_vietnamese_glyph_noise(md)
    md = normalize_weird_case(md)
    return md

def fix_weird_vietnamese_glyph_noise(text: str) -> str:
    """
    Fix các ký tự unicode lạ do decode PDF lỗi -> tiếng Việt đúng.
    Mapping theo dataset bạn scan được.
    """

    # --- 1) Normalize Unicode để ghép dấu kiểu NHO + ́ -> NHÓ (NFC) ---
    # U+0301 (combining acute accent) sẽ được gắn đúng vào chữ trước nó nếu có thể
    text = unicodedata.normalize("NFC", text)

    # --- 2) Các mapping bạn đã có ---
    text = text.replace("𞼜", "ực")  # th𞼜 -> thực
    text = text.replace("𞻺", "ữa")  # b𞻺 -> bữa
    text = text.replace("𞼚", "ựa")  # nh𞼚 -> nhựa
    text = text.replace("𞫼", "ắc")  # kh𞫼 -> khắc

    # --- 3) Mapping mới bạn detect ---
    # U+F0AB: '' thường là ký tự "star/bullet" từ font Wingdings/Private Use
    # Ít rủi ro nhất: thay bằng '*'
    text = text.replace("", "*")

    # U+1EF0C: '𞼌' xuất hiện trong "Th𞼌 HÀNH" / "th𞼌 hiện" -> thực
    # Nó đại diện cho cụm "ực" giống case 𞼜 ở trên (nhưng khác codepoint)
    text = text.replace("𞼌", "ực")

    # --- 4) Dọn ký tự combining accent còn sót (hiếm) ---
    # Nếu còn U+0301 đứng lẻ (không ghép được) thì bỏ
    text = text.replace("\u0301", "")


def md_to_raw_text(md: str) -> str:
    """
    Text raw (no OCR):
    - bỏ ảnh markdown
    - bỏ markdown formatting cơ bản
    - fix /uniXXXX
    - normalize casing
    """
    md = DOCLING_IMG_MISSING_RE.sub("", md)
    md = DOCLING_IMG_COMMENT_RE.sub("", md)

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


def resolve_md_image_path(md_dir: Path, rel_path: str) -> Path:
    """Resolve image rel path in MD to absolute path."""
    p = rel_path.strip().strip('"').strip("'").replace("\\", os.sep).replace("/", os.sep)
    p = os.path.normpath(p)
    return (md_dir / p).resolve()


def extract_pdf_text_and_images_no_ocr(
    pdf_path: Union[str, Path],
    n_pages: Optional[int],
    out_dir: Union[str, Path],
    test_fast: bool = True,
    keep_docling_dir: bool = True,  # giữ _docling vì bạn cần ảnh ở đó
) -> Dict[str, Any]:
    """
    Output:
      - raw_text.txt (text sạch)
      - raw_with_images.txt (markdown giữ link ảnh + đã fix uni/casing)
      - images.json (list ảnh tham chiếu trong slice)
      - meta.json
      - _docling/ (md + artifacts ảnh của docling)  [giữ hoặc xoá tuỳ flag]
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

    # 2) Save markdown referenced assets to disk
    md_path = docling_dir / f"{pdf_path.stem}.md"
    doc.save_as_markdown(md_path, image_mode=ImageRefMode.REFERENCED)
    md_full = md_path.read_text(encoding="utf-8", errors="ignore")

    # 3) Slice pages
    if not n_pages or n_pages <= 0:
        # ✅ all pages
        md_slice = md_full
        used_page_markers = False
    else:
        # try marker-based slice first
        md_slice, used_page_markers = slice_markdown_first_n_pages(md_full, n_pages=n_pages)
        if not used_page_markers:
            # fallback quick slice by chars
            md_slice = fallback_slice_by_chars(md_full, n_pages=n_pages)

    # 4) Build outputs
    raw_text = md_to_raw_text(md_slice)
    md_with_images = md_keep_image_links(md_slice)

    # 5) Build images.json (NO copy folder images/)
    md_dir = md_path.parent
    images: List[Dict[str, Any]] = []
    seen: set[str] = set()

    for m in IMG_MD_RE.finditer(md_slice):
        rel = m.group(1).strip()
        abs_src = resolve_md_image_path(md_dir, rel)
        key = str(abs_src)

        if key in seen:
            continue
        seen.add(key)

        images.append({
            "image_path_rel_in_md": rel,
            "image_path_abs": str(abs_src),
            "exists": abs_src.exists(),
        })

    # 6) Write files
    raw_text_path = out_dir / "raw_text.txt"
    md_with_images_path = out_dir / "raw_with_images.txt"
    images_json_path = out_dir / "images.json"
    meta_path = out_dir / "meta.json"

    raw_text_path.write_text(raw_text, encoding="utf-8")
    md_with_images_path.write_text(md_with_images, encoding="utf-8")
    images_json_path.write_text(json.dumps(images, ensure_ascii=False, indent=2), encoding="utf-8")

    meta = {
        "pdf": str(pdf_path),
        "n_pages_requested": n_pages,
        "page_slicing_used_markers": used_page_markers,
        "docling_markdown_path": str(md_path),
        "raw_text_path": str(raw_text_path),
        "raw_with_images_path": str(md_with_images_path),
        "images_json_path": str(images_json_path),
        "docling_dir": str(docling_dir),
        "test_fast": test_fast,
        "note": "If page markers not found, fallback to char-based slicing for quick evaluation."
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if not keep_docling_dir:
        shutil.rmtree(docling_dir, ignore_errors=True)

    return meta



def pad_to_square(img: Image.Image, fill=(255, 255, 255)) -> Image.Image:
    w, h = img.size
    if w == h:
        return img
    s = max(w, h)
    canvas = Image.new("RGB", (s, s), fill)
    canvas.paste(img, ((s - w) // 2, (s - h) // 2))
    return canvas


def _load_prototypes(prototypes_path: str) -> Tuple[List[str], torch.Tensor]:
    """
    Returns:
      labels: list[str]
      mat: Tensor [C, D] on CPU
    """
    prototypes: Dict[str, torch.Tensor] = torch.load(prototypes_path)  # label -> [D] CPU
    labels = list(prototypes.keys())
    mat = torch.stack([prototypes[l] for l in labels], dim=0)  # [C, D]
    return labels, mat


@torch.inference_mode()
def _predict_best_label_for_image(
    image_path: Path,
    model: CLIPModel,
    processor: CLIPProcessor,
    labels: List[str],
    proto_mat_cpu: torch.Tensor,
    device: str,
) -> Tuple[str, float]:
    """
    Predict best label + best_score for 1 image.
    """
    img = Image.open(image_path).convert("RGB")
    img = pad_to_square(img)

    inputs = processor(images=[img], return_tensors="pt")
    inputs = {k: v.to(device) for k, v in inputs.items()}

    feat = model.get_image_features(**inputs)
    feat = F.normalize(feat, dim=1)[0].cpu()  # [D] on CPU

    sims = proto_mat_cpu @ feat  # [C]
    best_idx = int(torch.argmax(sims).item())
    best_score = float(sims[best_idx].item())
    return labels[best_idx], best_score


def label_images_in_folder_to_txt(
    images_dir: str,
    output_txt_path: str,
    prototypes_path: str = "prototypes.pt",
    score_threshold: float = 0.9,
    device: str | None = None,
    exts: Tuple[str, ...] = (".png", ".jpg", ".jpeg", ".webp"),
) -> int:
    """
    Read images in a folder, label them with CLIP+prototype cosine, and write results to txt.

    Output format (TSV):
      filename<TAB>label<TAB>score

    Only write rows where best_score >= score_threshold.

    Returns:
      number of rows written
    """
    images_dir_p = Path(images_dir)
    if not images_dir_p.exists():
        raise FileNotFoundError(f"images_dir not found: {images_dir}")

    if device is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"

    # Load prototypes once
    labels, proto_mat_cpu = _load_prototypes(prototypes_path)

    # Load CLIP once
    model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").to(device).eval()
    processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")

    # Collect images (non-recursive). If you want recursive, change to rglob.
    image_paths = [
        p for p in images_dir_p.iterdir()
        if p.is_file() and p.suffix.lower() in exts
    ]
    image_paths.sort(key=lambda p: p.name.lower())

    out_path = Path(output_txt_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    written = 0
    with out_path.open("w", encoding="utf-8") as f:
        # header (optional) - comment this line if you don't want header
        f.write("filename\tlabel\tscore\n")

        for img_path in image_paths:
            try:
                best_label, best_score = _predict_best_label_for_image(
                    image_path=img_path,
                    model=model,
                    processor=processor,
                    labels=labels,
                    proto_mat_cpu=proto_mat_cpu,
                    device=device,
                )

                if best_score >= score_threshold:
                    f.write(f"{img_path.name}\t{best_label}\t{best_score:.6f}\n")
                    written += 1

            except Exception as e:
                # skip broken images but keep going
                # you can log it if needed:
                # print(f"Skip {img_path.name}: {e}")
                continue

    return written



IMG_MD_RE = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')  # capture path inside (...)


def load_label_tsv(label_path: str) -> Dict[str, str]:
    """
    Read TSV:
      filename<TAB>label<TAB>score
    Return: { filename: label }
    """
    p = Path(label_path)
    if not p.exists():
        raise FileNotFoundError(f"label file not found: {label_path}")

    mapping: Dict[str, str] = {}
    lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()

    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue

        # skip header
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


def rewrite_text_with_image_by_labels(
    label_tsv_path: str,
    text_with_image_path: str,
    out_path: str,
    replace_as_heading: bool = True,
) -> None:
    """
    - Replace each markdown image ![](path) by label (based on image filename)
    - If filename not in label mapping: remove the whole image tag

    replace_as_heading:
      True  -> replace with '\n## <label>\n'
      False -> replace with '<label>'
    """
    label_map = load_label_tsv(label_tsv_path)

    src_path = Path(text_with_image_path)
    if not src_path.exists():
        raise FileNotFoundError(f"text file not found: {text_with_image_path}")

    text = src_path.read_text(encoding="utf-8", errors="ignore")

    def repl(m: re.Match) -> str:
        img_path = m.group(1).strip()
        filename = Path(img_path).name  # just the basename: image_000000_xxx.png

        label = label_map.get(filename)
        if not label:
            # not in label file -> remove image tag
            return ""

        if replace_as_heading:
            return f"\n## HEADING(NVQ): {label}\n"
        return label

    out_text = IMG_MD_RE.sub(repl, text)

    # cleanup: remove excessive blank lines
    out_text = re.sub(r"\n{3,}", "\n\n", out_text).strip() + "\n"

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(out_text, encoding="utf-8")
    print("✅ Wrote:", out_p)

IMG_MD_RE = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')  # ![...](path)

# Remove ALL markdown headings in source (##, ###, #...) EXCEPT your inserted "## Heading:"
OTHER_MD_HEADING_RE = re.compile(r"^\s*#{1,6}\s+(?!Heading:)", re.MULTILINE)

# Normalize your heading lines
MY_HEADING_RE = re.compile(r"^\s*##\s*Heading:\s*(.+?)\s*$", re.MULTILINE)


def label_to_display(label: str) -> str:
    label = label.strip().lower()

    prefixes = ["htlt_", "vhnt_", "ttnt_", "sd_"]
    for p in prefixes:
        if label.startswith(p):
            label = label[len(p):]
            break

    if label.startswith("lt_"):
        label = label[len("lt_"):]
    if label.startswith("th_"):
        label = label[len("th_"):]

    special = {
        "khoi_dong": "Khởi động",
        "kham_pha": "Khám phá",
        "thuc_hanh": "Thực hành",
        "van_dung": "Vận dụng",
        "ghi_nho": "Ghi nhớ",
        "muc_tieu": "Mục tiêu",
        "cau_hoi": "Câu hỏi",
        "cau_lenh": "Câu lệnh",
        "mo_dau": "Mở đầu",
        "mo_rong": "Mở rộng",
        "nhan_biet": "Nhận biết",
        "tim_hieu": "Tìm hiểu",
        "trai_nghiem": "Trải nghiệm",
        "tuong_tac_voi_ai": "Tương tác với AI",
        "luyen_tap": "Luyện tập",
        "tom_tat_kien_thuc": "Tóm tắt kiến thức",
        "cau_hoi_va_bai_tap": "Câu hỏi và bài tập",
        "cau_hoi_va_bai_tap_text": "Câu hỏi và bài tập",
        "muc_tieu_text": "Mục tiêu",
        "thuc_hanh_text": "Thực hành",
        "tom_tat_kien_thuc_text": "Tóm tắt kiến thức",
    }
    if label in special:
        return special[label]

    words = label.split("_")
    return " ".join(w.capitalize() for w in words if w)


def load_label_tsv(label_path: str) -> Dict[str, str]:
    p = Path(label_path)
    if not p.exists():
        raise FileNotFoundError(f"label file not found: {label_path}")

    mapping: Dict[str, str] = {}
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


def compact_newlines(text: str) -> str:
    """
    Make text compact:
    - normalize line endings
    - collapse 3+ newlines -> 2 newlines
    - trim trailing spaces
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join([ln.rstrip() for ln in text.split("\n")])
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def normalize_my_headings(text: str) -> str:
    """
    Ensure your headings have exactly:
      blank line before + blank line after
    and normalize format to: "## Heading: X"
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out = []

    for line in lines:
        m = re.match(r"^\s*##\s*Heading:\s*(.+?)\s*$", line)
        if m:
            heading = m.group(1).strip()

            # ensure 1 blank line before
            if out and out[-1].strip() != "":
                out.append("")

            out.append(f"## Heading: {heading}")

            # ensure 1 blank line after
            out.append("")
        else:
            out.append(line)

    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)  # keep at most 1 blank line
    return text.strip() + "\n"

def compact_paragraphs_keep_lists_and_headings(text: str) -> str:
    """
    - Không cho phép dòng trống giữa:
        + dòng thường ↔ dòng thường
        + dòng thường ↔ bullet / numbered
        + bullet ↔ bullet
        + numbered ↔ bullet
    - CHỈ giữ dòng trống:
        + trước/sau '## Heading: ...'
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    def is_heading(line: str) -> bool:
        return line.startswith("## Heading:")

    def is_list(line: str) -> bool:
        return bool(re.match(r"\s*(-|\d+\.)\s+", line))

    out = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        if is_heading(line):
            # ensure exactly 1 blank line before
            if out and out[-1].strip() != "":
                out.append("")
            out.append(line)
            out.append("")  # one blank after
            i += 1
            continue

        if line.strip() == "":
            # lookahead: nếu dòng trống này nằm giữa text/bullet/list → bỏ
            prev = out[-1] if out else ""
            nxt = lines[i + 1] if i + 1 < len(lines) else ""

            if (
                prev.strip() != ""
                and not is_heading(prev)
                and nxt.strip() != ""
                and not is_heading(nxt)
            ):
                i += 1
                continue  # ❌ bỏ dòng trống
            else:
                out.append("")
                i += 1
                continue

        out.append(line)
        i += 1

    # cleanup cuối
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"

def fix_weird_vietnamese_glyph_noise(text: str) -> str:
    """
    Fix các ký tự unicode lạ do decode PDF lỗi -> tiếng Việt đúng.
    Mapping theo dataset bạn scan được.
    """

    # --- 1) Normalize Unicode để ghép dấu kiểu NHO + ́ -> NHÓ (NFC) ---
    # U+0301 (combining acute accent) sẽ được gắn đúng vào chữ trước nó nếu có thể
    text = unicodedata.normalize("NFC", text)

    # --- 2) Các mapping bạn đã có ---
    text = text.replace("𞼜", "ực")  # th𞼜 -> thực
    text = text.replace("𞻺", "ữa")  # b𞻺 -> bữa
    text = text.replace("𞼚", "ựa")  # nh𞼚 -> nhựa
    text = text.replace("𞫼", "ắc")  # kh𞫼 -> khắc

    # --- 3) Mapping mới bạn detect ---
    # U+F0AB: '' thường là ký tự "star/bullet" từ font Wingdings/Private Use
    # Ít rủi ro nhất: thay bằng '*'
    text = text.replace("", "*")

    # U+1EF0C: '𞼌' xuất hiện trong "Th𞼌 HÀNH" / "th𞼌 hiện" -> thực
    # Nó đại diện cho cụm "ực" giống case 𞼜 ở trên (nhưng khác codepoint)
    text = text.replace("𞼌", "ực")

    # --- 4) Dọn ký tự combining accent còn sót (hiếm) ---
    # Nếu còn U+0301 đứng lẻ (không ghép được) thì bỏ
    text = text.replace("\u0301", "")
    return text

    
def rewrite_text_with_image_by_labels(
    label_tsv_path: str,
    text_with_image_path: str,
    out_path: str,
) -> None:
    label_map = load_label_tsv(label_tsv_path)

    src_path = Path(text_with_image_path)
    if not src_path.exists():
        raise FileNotFoundError(f"text file not found: {text_with_image_path}")

    text = src_path.read_text(encoding="utf-8", errors="ignore")

    # 1) Replace images
    def repl(m: re.Match) -> str:
        img_path = m.group(1).strip()
        filename = Path(img_path).name

        label = label_map.get(filename)
        if not label:
            return ""  # drop non-heading images

        display = label_to_display(label)
        return f"\n\n## Heading: {display}\n\n"

    text = IMG_MD_RE.sub(repl, text)

    # 2) Remove ALL other markdown heading markers (## BÀI..., ## 1...., ## Gợi ý...)
    #    Keep your inserted "## Heading:" intact
    text = OTHER_MD_HEADING_RE.sub("", text)

    # 3) Compact newlines globally
    text = compact_newlines(text)
    text = compact_paragraphs_keep_lists_and_headings(text)
    # 4) Enforce heading blocks spacing (only your headings)
    
    text = normalize_my_headings(text)
    text = fix_weird_vietnamese_glyph_noise(text)
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(text, encoding="utf-8")
    print("✅ Wrote:", out_p)


if __name__ == "__main__":
    meta = extract_pdf_text_and_images_no_ocr(
        pdf_path=r"E:\QuangNV\Chunking\data_book_pdf\htlt\LT\Hanh trinh li tuong lop 4 RUOT 26-8.pdf",
        n_pages=None,  # None/0 => all pages
        out_dir=r"./output_extract/out_test_htlt_class_4_all",
        test_fast=True,
        keep_docling_dir=True,
    )
    print("Done. Outputs:")
    print(json.dumps(meta, ensure_ascii=False, indent=2))


    n = label_images_in_folder_to_txt(
        images_dir=r"E:\QuangNV\Chunking_Final\z\output_extract\out_test_htlt_class_4_all\_docling\output_extract\out_test_htlt_class_4_all\_docling\Hanh trinh li tuong lop 4 RUOT 26-8_artifacts",
        output_txt_path=r"E:\QuangNV\Chunking_Final\z\labels_result_htlt_class_4.txt",
        prototypes_path="prototypes.pt",
        score_threshold=0.9,
        device="cuda" if torch.cuda.is_available() else "cpu",
    )
    print("Wrote rows:", n)


    rewrite_text_with_image_by_labels(
        label_tsv_path=r"E:\QuangNV\Chunking_Final\z\labels_result_htlt_class_4.txt",
        text_with_image_path=r"E:\QuangNV\Chunking_Final\z\output_extract\out_test_htlt_class_4_all\raw_with_images.txt",
        out_path=r"E:\QuangNV\Chunking_Final\z\labels_result_htlt_class_4_done.txt",
        replace_as_heading=True,  # đổi False nếu bạn chỉ muốn text label
    )

    rewrite_text_with_image_by_labels(
        label_tsv_path=r"E:\QuangNV\Chunking_Final\z\labels_result_htlt_class_4.txt",
        text_with_image_path=r"E:\QuangNV\Chunking_Final\z\output_extract\out_test_htlt_class_4_all\raw_with_images.txt",
        out_path=r"E:\QuangNV\Chunking_Final\z\labels_result_htlt_class_4_done_clean.txt",
    )
