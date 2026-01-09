from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from utils.clean_text import fix_weird_vietnamese_glyph_noise

IMG_MD_RE = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')  # ![...](path)

# Remove ALL markdown headings in source (##, ###, #...) EXCEPT inserted "## Heading:"
OTHER_MD_HEADING_RE = re.compile(r"^\s*#{1,6}\s+(?!Heading:)", re.MULTILINE)


def load_label_tsv(label_path: str) -> Dict[str, str]:
    """
    labels.tsv format:
      image_path<TAB>label<TAB>score
    or your older format:
      filename<TAB>label<TAB>score

    Returns: {basename(filename): label}
    """
    p = Path(label_path)
    if not p.exists():
        raise FileNotFoundError(f"label file not found: {label_path}")

    mapping: Dict[str, str] = {}
    for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines()):
        line = line.strip()
        if not line:
            continue
        if i == 0 and ("label" in line.lower()) and ("\t" in line):
            # header
            continue

        parts = line.split("\t")
        if len(parts) < 2:
            continue

        filename_or_path = parts[0].strip()
        label = parts[1].strip()
        if filename_or_path and label:
            mapping[Path(filename_or_path).name] = label

    return mapping


def label_to_display(label: str) -> str:
    """
    Map label id -> display heading.
    (Nếu sau này bạn muốn dùng configs/labels.json thì mình sẽ thay bằng load json.)
    """
    label = label.strip().lower()

    # remove dataset prefixes
    prefixes = ["htlt_", "vhnt_", "ttnt_", "sđ_"]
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

    # fallback Title Case
    words = label.split("_")
    return " ".join(w.capitalize() for w in words if w)


def compact_newlines(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join([ln.rstrip() for ln in text.split("\n")])
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def normalize_my_headings(text: str) -> str:
    """
    Ensure headings are exactly:
      blank line before + blank line after
    and normalize to: "## Heading: X"
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out = []

    for line in lines:
        m = re.match(r"^\s*##\s*Heading:\s*(.+?)\s*$", line)
        if m:
            heading = m.group(1).strip()
            if out and out[-1].strip() != "":
                out.append("")
            out.append(f"## Heading: {heading}")
            out.append("")
        else:
            out.append(line)

    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def compact_paragraphs_keep_lists_and_headings(text: str) -> str:
    """
    Giữ dòng trống CHỈ quanh '## Heading: ...'.
    Không giữ dòng trống giữa text/bullet/numbered.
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
            if out and out[-1].strip() != "":
                out.append("")
            out.append(line)
            out.append("")
            i += 1
            continue

        if line.strip() == "":
            prev = out[-1] if out else ""
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if (prev.strip() != "" and not is_heading(prev) and nxt.strip() != "" and not is_heading(nxt)):
                i += 1
                continue
            out.append("")
            i += 1
            continue

        out.append(line)
        i += 1

    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


@dataclass(frozen=True)
class InjectResult:
    text: str
    num_headings_inserted: int
    num_images_dropped: int


def inject_headings_from_labels_tsv(
    *,
    label_tsv_path: str,
    text_with_image_path: str,
    drop_unlabeled_images: bool = True,
) -> InjectResult:
    """
    Replace markdown image links with "## Heading: <display>" if image is labeled.
    Unlabeled images:
      - drop (default) OR keep original markdown
    """
    label_map = load_label_tsv(label_tsv_path)

    src_path = Path(text_with_image_path)
    if not src_path.exists():
        raise FileNotFoundError(f"text file not found: {text_with_image_path}")

    text = src_path.read_text(encoding="utf-8", errors="ignore")

    inserted = 0
    dropped = 0

    def repl(m: re.Match) -> str:
        nonlocal inserted, dropped

        img_path = m.group(1).strip()
        filename = Path(img_path).name
        label = label_map.get(filename)

        if not label:
            dropped += 1
            return "" if drop_unlabeled_images else m.group(0)

        display = label_to_display(label)
        inserted += 1
        return f"\n\n## Heading: {display}\n\n"

    # 1) Replace images -> headings
    text = IMG_MD_RE.sub(repl, text)

    # 2) Remove other markdown headings (keep "## Heading:")
    text = OTHER_MD_HEADING_RE.sub("", text)

    # 3) Compact formatting + normalize headings
    text = compact_newlines(text)
    text = compact_paragraphs_keep_lists_and_headings(text)
    text = normalize_my_headings(text)

    # 4) Fix unicode noise one more time
    text = fix_weird_vietnamese_glyph_noise(text)

    return InjectResult(text=text, num_headings_inserted=inserted, num_images_dropped=dropped)


def write_injected_text(out_path: str, injected: InjectResult) -> None:
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(injected.text, encoding="utf-8")
