import json
import re
import hashlib
from pathlib import Path
from typing import List, Dict, Optional

# =========================
# CONFIG
# =========================
MIN_TOKENS = 200
TARGET_TOKENS = 350
MAX_TOKENS = 650
OVERLAP_TOKENS = 80

CHUNK_VERSION = "v1"

USE_EMBEDDING_SEMANTIC = False
SEMANTIC_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
SIM_THRESHOLD = 0.60

MAIN_HEADINGS = {
    "Mở đầu", "Khởi động", "Mục tiêu", "Khám phá", "Thực hành", "Vận dụng", "Ghi nhớ",
    "Tóm tắt kiến thức", "Nhận biết", "Trải nghiệm", "Câu hỏi và bài tập"
}

# =========================
# Token counting
# =========================
WORD_TOKEN_RE = re.compile(r"\w+", re.UNICODE)

def count_tokens(text: str) -> int:
    text = (text or "").strip()
    if not text:
        return 0
    try:
        import tiktoken  # type: ignore
        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:
        return len(WORD_TOKEN_RE.findall(text))

def normalize_text(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip() for ln in text.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines).strip()

def sha1_id(*parts: str) -> str:
    raw = "|".join([p for p in parts if p is not None]).encode("utf-8", errors="ignore")
    return hashlib.sha1(raw).hexdigest()

# =========================
# Sentence splitting (safe)
# =========================
SENT_SPLIT_RE = re.compile(r"(?<=[\.\!\?\。\…])\s+")
BULLET_LINE_RE = re.compile(r"^\s*([-+*•]|\d+[.)]|[a-zA-Z][.)])\s+", re.UNICODE)

def split_into_sentences(text: str) -> List[str]:
    """
    Trả về units để pack chunk:
    - Nếu có bullet/đánh số: mỗi dòng là 1 unit (giữ cấu trúc bài tập)
    - Nếu không: split theo dấu kết câu . ! ? … (an toàn cho "cắt theo câu")
    - Nếu văn bản ít dấu chấm nhưng có nhiều dòng: fallback theo dòng
    """
    text = normalize_text(text)
    if not text:
        return []
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]

    if any(BULLET_LINE_RE.match(ln) for ln in lines):
        return lines

    sents = SENT_SPLIT_RE.split(text)
    sents = [s.strip() for s in sents if s.strip()]

    if len(sents) <= 1 and len(lines) > 1:
        return lines

    return sents

# =========================
# Split large text (pack by sentence, overlap by sentence)
# =========================
def split_large_text(text: str,
                     target_tokens: int,
                     max_tokens: int,
                     overlap_tokens: int) -> List[str]:
    """
    - Units = sentence/bullet-line
    - Pack đến gần target, không vượt max
    - Overlap theo câu (lấy vài câu cuối chunk trước, đủ ~overlap_tokens)
    => không bao giờ cắt ngang câu/ngang từ
    """
    text = normalize_text(text)
    if count_tokens(text) <= max_tokens:
        return [text]

    units = split_into_sentences(text)
    if not units:
        return [text]

    chunks: List[str] = []
    buf: List[str] = []
    buf_tokens = 0

    def flush():
        nonlocal buf, buf_tokens
        if buf:
            chunks.append(normalize_text(" ".join(buf)))
            buf = []
            buf_tokens = 0

    for u in units:
        t = count_tokens(u)

        # 1 unit quá dài (hiếm): fallback cắt theo từ nhưng KHÔNG cắt ngang từ
        if t > max_tokens:
            flush()
            words = u.split()
            tmp: List[str] = []
            tmp_t = 0
            for w in words:
                wt = count_tokens(w)
                if tmp and tmp_t + wt > max_tokens:
                    chunks.append(normalize_text(" ".join(tmp)))
                    tmp = [w]
                    tmp_t = wt
                else:
                    tmp.append(w)
                    tmp_t += wt
            if tmp:
                chunks.append(normalize_text(" ".join(tmp)))
            continue

        if buf and buf_tokens + t > max_tokens:
            flush()

        buf.append(u)
        buf_tokens += t

        if buf_tokens >= target_tokens:
            flush()

    flush()

    # ===== overlap theo CÂU =====
    if len(chunks) <= 1 or overlap_tokens <= 0:
        return chunks

    def overlap_sentence_count(prev_chunk: str, overlap_tokens: int) -> int:
        """
        Chọn số câu cuối sao cho tổng token xấp xỉ >= overlap_tokens.
        Clamp để tránh overlap quá dài.
        """
        sents = split_into_sentences(prev_chunk)
        acc = 0
        k = 0
        for s in reversed(sents):
            acc += count_tokens(s)
            k += 1
            if acc >= overlap_tokens:
                break
        return max(1, min(k, 6))

    out = [chunks[0]]
    for i in range(1, len(chunks)):
        prev = out[-1]
        cur = chunks[i]

        k = overlap_sentence_count(prev, overlap_tokens)
        prev_sents = split_into_sentences(prev)
        tail = prev_sents[-k:] if len(prev_sents) > k else prev_sents
        tail_text = normalize_text(" ".join(tail))

        # dedup: nếu chunk sau đã bắt đầu bằng tail thì không prepend nữa
        if tail_text and cur.startswith(tail_text):
            out.append(cur)
        elif tail_text:
            out.append(normalize_text(tail_text + "\n" + cur))
        else:
            out.append(cur)

    return out

# =========================
# Merge small items (by token) - keep heading as LIST
# =========================
def merge_small_items(items: List[Dict],
                      min_tokens: int,
                      target_tokens: int) -> List[Dict]:
    """
    Merge consecutive items until reach ~target_tokens.
    - Không merge xuyên qua MAIN_HEADINGS khác nhau.
    - page_content giữ format:
        ### Heading
        content

    OUTPUT:
    - metadata["heading"] là LIST các heading đã merge (kể cả 1 phần tử).
    - KHÔNG còn merged_headings, merged_from.
    """
    merged: List[Dict] = []

    def is_main_heading(h: str) -> bool:
        return (h or "").strip() in MAIN_HEADINGS

    def format_block(heading: str, content: str) -> str:
        heading = (heading or "UNKNOWN").strip()
        content = normalize_text(content)
        return normalize_text(f"### {heading}\n{content}")

    buf_meta = None
    buf_blocks: List[str] = []
    buf_headings: List[str] = []
    buf_tokens = 0
    buf_main_heading: Optional[str] = None

    def flush():
        nonlocal buf_meta, buf_blocks, buf_headings, buf_tokens, buf_main_heading
        if not buf_meta:
            return

        merged_content = normalize_text("\n\n".join(buf_blocks))

        out_meta = dict(buf_meta)
        out_meta["heading"] = buf_headings[:]  # LIST heading

        merged.append({"metadata": out_meta, "page_content": merged_content})

        buf_meta = None
        buf_blocks = []
        buf_headings = []
        buf_tokens = 0
        buf_main_heading = None

    for it in items:
        meta = it.get("metadata", {}) or {}
        heading = (meta.get("heading") or "UNKNOWN").strip()
        content = normalize_text(it.get("page_content", "") or "")
        if not content:
            continue

        block = format_block(heading, content)
        t = count_tokens(content)

        if buf_meta is None:
            buf_meta = dict(meta)
            buf_blocks = [block]
            buf_headings = [heading]
            buf_tokens = t
            buf_main_heading = heading if is_main_heading(heading) else None
            continue

        cur_is_main = is_main_heading(heading)
        buf_is_main = buf_main_heading is not None

        # HARD boundary: main heading khác nhau -> flush
        if cur_is_main:
            if buf_is_main and heading != buf_main_heading:
                flush()
                buf_meta = dict(meta)
                buf_blocks = [block]
                buf_headings = [heading]
                buf_tokens = t
                buf_main_heading = heading
                continue
            if not buf_is_main:
                buf_main_heading = heading

        # merge until reach target
        if buf_tokens < target_tokens:
            buf_blocks.append(block)
            buf_headings.append(heading)
            buf_tokens += t
        else:
            flush()
            buf_meta = dict(meta)
            buf_blocks = [block]
            buf_headings = [heading]
            buf_tokens = t
            buf_main_heading = heading if is_main_heading(heading) else None

    flush()

    # pass2: nếu chunk vẫn < min, merge với next (nếu không vi phạm boundary)
    if len(merged) <= 1:
        return merged

    def main_of_heading_list(hlist: List[str]) -> Optional[str]:
        for h in hlist:
            if h in MAIN_HEADINGS:
                return h
        return None

    out2: List[Dict] = []
    i = 0
    while i < len(merged):
        cur = merged[i]
        cur_t = count_tokens(cur["page_content"])

        if cur_t >= min_tokens or i == len(merged) - 1:
            out2.append(cur)
            i += 1
            continue

        nxt = merged[i + 1]

        cur_hlist = cur["metadata"].get("heading", []) or []
        nxt_hlist = nxt["metadata"].get("heading", []) or []

        cur_main = main_of_heading_list(cur_hlist)
        nxt_main = main_of_heading_list(nxt_hlist)

        allow = (cur_main is None) or (nxt_main is None) or (cur_main == nxt_main)

        if allow:
            nxt["page_content"] = normalize_text(cur["page_content"] + "\n\n" + nxt["page_content"])
            nxt["metadata"]["heading"] = (cur_hlist + nxt_hlist)  # LIST gộp lại
            i += 1  # skip cur
        else:
            out2.append(cur)
            i += 1

    return out2


def repair_small_chunks(parts: List[str], min_tokens: int) -> List[str]:
    """
    Sau split, chunk con < min_tokens thì nhập với chunk lân cận.
    """
    parts = [normalize_text(p) for p in parts if normalize_text(p)]
    if len(parts) <= 1:
        return parts

    out: List[str] = []
    i = 0
    while i < len(parts):
        cur = parts[i]
        cur_t = count_tokens(cur)

        if cur_t >= min_tokens:
            out.append(cur)
            i += 1
            continue

        if out:
            out[-1] = normalize_text(out[-1] + "\n\n" + cur)
            i += 1
        elif i + 1 < len(parts):
            parts[i + 1] = normalize_text(cur + "\n\n" + parts[i + 1])
            i += 1
        else:
            out.append(cur)
            i += 1

    return out

# =========================
# Process one lesson file
# =========================
def postprocess_lesson_items(items: List[Dict],
                             min_tokens: int = MIN_TOKENS,
                             target_tokens: int = TARGET_TOKENS,
                             max_tokens: int = MAX_TOKENS,
                             overlap_tokens: int = OVERLAP_TOKENS,
                             chunk_version: str = CHUNK_VERSION) -> List[Dict]:
    # 1) merge
    merged_items = merge_small_items(items, min_tokens=min_tokens, target_tokens=target_tokens)

    # 2) split large (overlap theo câu nằm trong split_large_text)
    final_items: List[Dict] = []
    heading_counters: Dict[str, int] = {}

    for it in merged_items:
        meta = it.get("metadata", {}) or {}
        base_content = normalize_text(it.get("page_content", "") or "")
        if not base_content:
            continue

        # heading giờ là LIST
        heading_list = meta.get("heading", []) or []
        # key để đếm order: dùng tuple headings
        heading_key = " | ".join(heading_list) if heading_list else "UNKNOWN"

        base_key = f"{meta.get('subject','')}|{meta.get('kb_id','')}|{meta.get('types','')}|{meta.get('lesson','')}|{heading_key}"

        parts = split_large_text(
            base_content,
            target_tokens=target_tokens,
            max_tokens=max_tokens,
            overlap_tokens=overlap_tokens
        )
        parts = repair_small_chunks(parts, min_tokens=min_tokens)

        parent_id = meta.get("chunk_id") or sha1_id(base_key, "PARENT", base_content[:200])

        for idx, part in enumerate(parts, start=1):
            heading_counters[heading_key] = heading_counters.get(heading_key, 0) + 1
            chunk_order = heading_counters[heading_key]

            part_tokens = count_tokens(part)
            chunk_id = sha1_id(
                str(meta.get("subject","")),
                str(meta.get("kb_id","")),
                str(meta.get("types","")),
                str(meta.get("lesson","")),
                str(heading_key),
                str(chunk_version),
                str(chunk_order),
                part[:200],
            )

            new_meta = dict(meta)
            new_meta["chunk_version"] = chunk_version
            new_meta["chunk_order"] = chunk_order
            new_meta["length"] = len(part)
            new_meta["length_token"] = part_tokens
            new_meta["chunk_id"] = chunk_id

            # bỏ overlap_tokens theo yêu cầu
            if len(parts) > 1:
                new_meta["parent_chunk_id"] = parent_id
                new_meta["subchunk_index"] = idx
                new_meta["subchunk_total"] = len(parts)

            final_items.append({"metadata": new_meta, "page_content": part})

    return final_items

# =========================
# Folder processing
# =========================
def process_json_folder(input_root: str,
                        output_root: str,
                        min_tokens: int = MIN_TOKENS,
                        target_tokens: int = TARGET_TOKENS,
                        max_tokens: int = MAX_TOKENS,
                        overlap_tokens: int = OVERLAP_TOKENS,
                        chunk_version: str = CHUNK_VERSION) -> None:
    in_root = Path(input_root).resolve()
    out_root = Path(output_root).resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    json_files = list(in_root.rglob("*.json"))
    if not json_files:
        print(f"No .json found under: {in_root}")
        return

    processed = 0
    for in_path in json_files:
        rel = in_path.relative_to(in_root)
        out_path = out_root / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            data = json.loads(in_path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[SKIP] Cannot read JSON: {in_path} ({e})")
            continue

        if not isinstance(data, list):
            print(f"[SKIP] Not a list JSON: {in_path}")
            continue

        new_items = postprocess_lesson_items(
            data,
            min_tokens=min_tokens,
            target_tokens=target_tokens,
            max_tokens=max_tokens,
            overlap_tokens=overlap_tokens,
            chunk_version=chunk_version
        )

        out_path.write_text(json.dumps(new_items, ensure_ascii=False, indent=2), encoding="utf-8")
        processed += 1

    print(f"Done. Processed {processed}/{len(json_files)} files.")
    print(f"Output root: {out_root}")

if __name__ == "__main__":
    process_json_folder(
        input_root=r"E:\QuangNV\Chunking_Final\z\chunking_super_hybrid\outputs\results_filnal_v1_json",   # folder chứa nhiều sách/lớp/lesson.json
        output_root=r"E:\QuangNV\Chunking_Final\z\chunking_super_hybrid\outputs\results_filnal_v1_json_post",     # output mirror structure
        min_tokens=200,
        target_tokens=350,
        max_tokens=650,
        overlap_tokens=80,
        chunk_version="v1"
    )

