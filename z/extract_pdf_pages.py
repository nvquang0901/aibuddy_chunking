import os
import re
import fitz  # PyMuPDF
import logging
from collections import OrderedDict
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def is_toc_page_v3(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    lower = text.lower()

    has_title = (
        "mục lục" in lower
        or ("nội dung" in lower and "trang" in lower)
        or any("chủ đề" in l.lower() for l in lines[:5])
    )

    bai_lines = [l for l in lines if re.search(r"\b(bài|chủ\s*đề)\b", l, re.IGNORECASE)]
    if len(bai_lines) < 2:
        return False

    page_numbers = [l for l in lines if re.fullmatch(r"\d{1,3}", l)]
    if len(page_numbers) < 2:
        return False

    long_lines = [l for l in lines if len(l.split()) > 25]
    if len(long_lines) > 4:
        return False

    return has_title and (len(bai_lines) + len(page_numbers) > 5)


# --- 2️⃣ Hàm tìm trang mục lục ---
def find_toc_pages(doc):
    toc_pages = []
    for i, page in enumerate(doc):
        text = page.get_text("text")
        if is_toc_page_v3(text):
            toc_pages.append(i)

    # Nếu không liên tiếp, chỉ giữ trang TOC đầu tiên
    if len(toc_pages) <= 1:
        return toc_pages
    else:
        # Kiểm tra xem có phải liên tiếp
        for i in range(1, len(toc_pages)):
            if toc_pages[i] != toc_pages[i-1] + 1:
                # Không liên tiếp → trả trang đầu tiên
                return [toc_pages[0]]
        # Liên tiếp → trả tất cả
        print("Trang mục lục liên tiếp nhau:", toc_pages)
        return toc_pages



def extract_bai_and_pages_general(text):
    """
    Trích xuất các mục 'Bài' hoặc 'Chủ đề' cùng số trang từ nội dung mục lục.
    Hỗ trợ cả các trường hợp:
        - Số trang nằm ở dòng kế tiếp.
        - Số trang nằm cuối dòng.
        - Tiêu đề bài nằm ở dòng riêng ngay sau 'Bài X'.
    """
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    results = []
    i = 0

    while i < len(lines):
        line = lines[i]

        # 🔹 Nhận dạng 'Bài' hoặc 'Chủ đề'
        if re.search(r"\b(bài|chủ\s*đề)\b", line, re.IGNORECASE):
            title = line
            page = None

            # 1️⃣ Nếu dòng kế tiếp là phần tên bài (không phải số)
            if i + 1 < len(lines) and not re.fullmatch(r"\d{1,3}", lines[i + 1]):
                title += " " + lines[i + 1].strip()
                i += 1  # bỏ qua dòng tiêu đề tiếp theo

            # 2️⃣ Nếu dòng sau đó là số trang
            if i + 1 < len(lines) and re.fullmatch(r"\d{1,3}", lines[i + 1]):
                page = int(lines[i + 1])
                i += 1  # bỏ qua dòng số trang
            else:
                # 3️⃣ Hoặc số trang nằm cuối dòng hiện tại
                m = re.search(r"(\d{1,3})$", line)
                if m:
                    page = int(m.group(1))
                    title = re.sub(r"\d{1,3}$", "", line).strip()

            # 4️⃣ Chuẩn hóa tiêu đề
            title = re.sub(r"\s{2,}", " ", title)
            title = title.replace("..", ".").strip(" .:-")

            if page:
                results.append({"title": title, "start_page": page})

        i += 1

    # 🔹 Loại trùng lặp hoặc tiêu đề lỗi
    cleaned = []
    seen = set()
    for r in results:
        if (r["title"], r["start_page"]) not in seen:
            cleaned.append(r)
            seen.add((r["title"], r["start_page"]))

    return cleaned


# --- 4️⃣ Tính trang đầu – cuối cho từng bài ---
def build_bai_page_ranges(bai_pages, total_pages):
    """
    Nhận danh sách [{'title', 'start_page'}] và số trang PDF,
    trả về danh sách [{'title', 'start_page', 'end_page'}].
    """
    bai_ranges = []
    for i, b in enumerate(bai_pages):
        start = b["start_page"]

        # Nếu là bài cuối cùng → lấy đến hết sách
        if i + 1 < len(bai_pages):
            end = bai_pages[i + 1]["start_page"] - 1
        else:
            end = total_pages

        # Bỏ qua nếu trang bị lỗi hoặc quá ngắn
        if end < start:
            continue

        # Nếu là "Chủ đề" và chỉ chiếm 1 trang → bỏ qua
        if re.search(r"chủ\s*đề", b["title"], re.IGNORECASE) and (end - start) <= 0:
            continue

        bai_ranges.append({
            "title": b["title"],
            "start_page": start,
            "end_page": end
        })
    return bai_ranges


# --- 5️⃣ Gọi toàn bộ ---
def extract_bai_from_pdf(pdf_path):
    doc = fitz.open(pdf_path)
    toc_pages = find_toc_pages(doc)

    if not toc_pages:
        logger.error("Không tìm thấy trang mục lục.")
        return []

    toc_text = ""
    for i in toc_pages:
        toc_text += doc[i].get_text("text") + "\n"

    bai_pages = extract_bai_and_pages_general(toc_text)
    if not bai_pages:
        logger.warning("Không tìm thấy dòng 'Bài...' trong trang mục lục.")
        return []

    bai_ranges = build_bai_page_ranges(bai_pages, len(doc))

    return bai_ranges

# --- STRATEGY 1: Sequential Method for simple "LT" files ---
def extract_lessons_sequential(pdf_path, output_dir, skip_first=3, skip_last=1):
    doc = fitz.open(pdf_path)
    toc = extract_bai_from_pdf(pdf_path=pdf_path)
    if not toc:
        logger.error("Không có thông tin mục lục để cắt.")
        return
    for idx, b in enumerate(toc, start=1):
        start = b["start_page"]
        end = b["end_page"]
        lesson_name = f"lesson{idx}"
        output_path = os.path.join(output_dir, f"{lesson_name}.pdf")
        if end - start <= 0:
            logger.warning(
                "Bỏ qua '%s' (chỉ có 1 trang hoặc trang lỗi: %s–%s)",
                b["title"],
                start,
                end,
            )
            continue
        new_doc = fitz.open()
        for p in range(start - 1, end):  # fitz page index bắt đầu từ 0
            new_doc.insert_pdf(doc, from_page=p, to_page=p)
        new_doc.save(output_path, garbage=4, deflate=True)
        new_doc.close()


# --- STRATEGY 2: Pre-scan Method for complex "TH" files ---
def extract_lessons_prescan(pdf_path, output_dir, skip_first=4, skip_last=1):
    """
    Extracts lessons using a pre-scan method. It first finds the start page
    of all lessons and then calculates their page ranges. Ideal for PDFs where
    the lesson title is on the same page as the content (like the "TH" files).
    """
    doc = fitz.open(pdf_path)
    lesson_re = re.compile(r"(BÀI|Bài)\s*(\d+)")
    total_pages = doc.page_count
    lesson_start_pages = OrderedDict()
    logging.info(f"Total pages in {os.path.basename(pdf_path)}: {total_pages}")
    # 1. Pre-scan to find the start page of every lesson.
    for i in range(skip_first, total_pages - skip_last):
        page = doc.load_page(i)
        text = page.get_text()
        match = lesson_re.search(text)
        if match:
            lesson_number = match.group(2)
            if lesson_number not in lesson_start_pages:
                lesson_start_pages[lesson_number] = i

    if not lesson_start_pages:
        logger.warning("No lessons found in %s. Skipping.", os.path.basename(pdf_path))
        doc.close()
        return

    logger.info("Found %d lessons to extract.", len(lesson_start_pages))

    # 2. Determine page ranges and save each lesson.
    lesson_items = list(lesson_start_pages.items())
    logging.info(f"  Lesson start pages: {lesson_start_pages}")
    for i, (lesson_number, start_page) in enumerate(lesson_items):
        if i + 1 < len(lesson_items):
            end_page = lesson_items[i + 1][1] - 1
        else:
            end_page = total_pages - skip_last - 1

        if start_page > end_page:
            end_page = start_page

        page_indices = list(range(start_page, end_page + 1))
        save_lesson_to_pdf(doc, page_indices, lesson_number, output_dir)

    doc.close()

# --- HELPER FUNCTION (Used by both strategies) ---
def save_lesson_to_pdf(source_doc, page_indices, lesson, base_dir):
    """
    Saves a list of pages from a source PDF to a new, compressed PDF file.
    """
    os.makedirs(base_dir, exist_ok=True)
    output_pdf_path = os.path.join(base_dir, f"lesson{lesson}.pdf")
    logging.info(f"  -> Extracting lesson {lesson} to {output_pdf_path}")
    new_pdf = fitz.open()
    for page_index in page_indices:
        new_pdf.insert_pdf(source_doc, from_page=page_index, to_page=page_index)

    new_pdf.save(output_pdf_path, garbage=4, deflate=True)
    new_pdf.close()

    compressed_size_kb = os.path.getsize(output_pdf_path) / 1024
    logger.info(
        "Saved lesson %s (pages %s-%s) -> %s (%.2f KB)",
        lesson,
        page_indices[0] + 1,
        page_indices[-1] + 1,
        output_pdf_path,
        compressed_size_kb,
    )
from __future__ import annotations

from pathlib import Path
from typing import Callable, Iterable


def batch_extract_lessons_folder(
    input_root: str | Path,
    output_root: str | Path,
    extract_fn: Callable[[str, str], None],
    *,
    recursive: bool = True,
    only_under_LT_TH: bool = False,
) -> dict:
    """
    Duyệt tất cả file PDF trong input_root (và subfolders),
    với mỗi PDF sẽ tạo output folder theo cấu trúc tương tự và thêm 1 cấp folder là stem của PDF,
    rồi gọi extract_fn(pdf_path, output_dir).

    - input_root: thư mục gốc chứa htlt/vhnt/sd/ttnt/...
    - output_root: thư mục gốc output
    - extract_fn: hàm extract_lessons_sequential(pdf_path, output_dir)
    - recursive: True -> duyệt sâu toàn bộ
    - only_under_LT_TH: True -> chỉ xử lý PDF nằm trong folder tên LT hoặc TH
    """
    input_root = Path(input_root)
    output_root = Path(output_root)

    if not input_root.exists():
        raise FileNotFoundError(f"Input root không tồn tại: {input_root}")

    pdf_paths: Iterable[Path]
    pdf_paths = input_root.rglob("*.pdf") if recursive else input_root.glob("*.pdf")

    total = 0
    ok = 0
    failed = 0
    errors = []

    for pdf_path in pdf_paths:
        total += 1

        # (tuỳ chọn) chỉ xử lý những PDF nằm dưới thư mục LT/TH
        if only_under_LT_TH:
            parts_lower = {p.lower() for p in pdf_path.parts}
            if ("lt" not in parts_lower) and ("th" not in parts_lower):
                continue

        rel_parent = pdf_path.parent.relative_to(input_root)   # vd: htlt/LT
        out_dir = output_root / rel_parent / pdf_path.stem     # vd: .../htlt/LT/<ten_file_khong_ext>
        out_dir.mkdir(parents=True, exist_ok=True)

        try:
            extract_fn(str(pdf_path), str(out_dir))
            ok += 1
            print(f"[OK] {pdf_path} -> {out_dir}")
        except Exception as e:
            failed += 1
            errors.append((str(pdf_path), repr(e)))
            print(f"[FAIL] {pdf_path} | {e}")

    return {
        "total_found": total,
        "ok": ok,
        "failed": failed,
        "errors": errors,
        "input_root": str(input_root),
        "output_root": str(output_root),
    }

if __name__ == "__main__":
    # pdf_path = r"E:\QuangNV\Chunking\data_book_pdf\htlt\LT\Hanh trinh li tuong lop 2 27-8.pdf"
    # output_dir = r"E:\QuangNV\Chunking_Final\z\data_class\htlt\class_2"
    # extract_lessons_sequential(pdf_path, output_dir)
    # print("Done extracting lessons using sequential method.")

    # Giả sử bạn đã có extract_lessons_sequential ở scope hiện tại
    input_root = r"E:\QuangNV\Chunking\data_book_pdf"
    output_root = r"E:\QuangNV\Chunking_Final\z\data_class"

    stats = batch_extract_lessons_folder(
        input_root=input_root,
        output_root=output_root,
        extract_fn=extract_lessons_sequential,
        recursive=True,
        only_under_LT_TH=False,   # hoặc True nếu bạn muốn chắc chắn chỉ chạy trong LT/TH
    )

    print("DONE:", stats)