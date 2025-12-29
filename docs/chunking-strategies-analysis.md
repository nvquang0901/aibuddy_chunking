# Phân tích Chi tiết Các Chiến lược Chunking cho RAG

> Tài liệu tổng hợp kiến thức về chunking strategies cho hệ thống Book Chunking

---

## Mục lục

1. [Tổng quan về Chunking trong RAG](#1-tổng-quan-về-chunking-trong-rag)
2. [Phân tích Chi tiết Từng Strategy](#2-phân-tích-chi-tiết-từng-strategy)
3. [So sánh Tổng hợp](#3-so-sánh-tổng-hợp)
4. [Best Practices](#4-best-practices)
5. [Kết luận cho Bộ sách](#5-kết-luận-cho-bộ-sách)

---

## 1. Tổng quan về Chunking trong RAG

### 1.1 Tại sao Chunking quan trọng?

```
┌─────────────────────────────────────────────────────────────────┐
│                    RAG Pipeline                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Document → Chunking → Embedding → Vector DB → Retrieval → LLM │
│                 ↑                                               │
│                 │                                               │
│    ┌────────────┴────────────┐                                  │
│    │  CHUNKING QUALITY       │                                  │
│    │  ảnh hưởng trực tiếp    │                                  │
│    │  đến RAG Quality        │                                  │
│    └─────────────────────────┘                                  │
└─────────────────────────────────────────────────────────────────┘
```

**Vấn đề cốt lõi:**
- **Chunk quá lớn**: Chứa nhiều topics → embedding "diluted" → retrieval kém chính xác
- **Chunk quá nhỏ**: Thiếu context → LLM không đủ thông tin để trả lời
- **Chunk cắt sai chỗ**: Cắt giữa câu/ý tưởng → mất ngữ nghĩa

### 1.2 Các Metrics đánh giá Chunking Quality

| Metric                   | Mô tả                                   | Đo lường                       |
|:-------------------------|:----------------------------------------|:-------------------------------|
| **Semantic Coherence**   | Chunk có chứa 1 topic rõ ràng không?    | Embedding variance trong chunk |
| **Context Preservation** | Chunk có đủ context để hiểu không?      | Human evaluation               |
| **Retrieval Precision**  | Chunk được retrieve có relevant không?  | Precision@K                    |
| **Answer Quality**       | LLM trả lời chính xác từ chunk không?   | ROUGE, BLEU scores             |
| **Token Efficiency**     | Tỷ lệ tokens hữu ích / tổng tokens      | Manual analysis                |

---

## 2. Phân tích Chi tiết Từng Strategy

### 2.1 Fixed-Size Chunking (Baseline - Không khuyến nghị)

**Cách hoạt động:**
- Cắt văn bản thành các đoạn có độ dài cố định (500-1000 tokens)
- Có overlap để tránh mất context ở ranh giới

**Ưu điểm:**
- ✅ Đơn giản, nhanh (~1000 chunks/s)
- ✅ Dễ implement
- ✅ Predictable output size

**Nhược điểm:**
- ❌ Cắt giữa câu, giữa ý tưởng
- ❌ Không tôn trọng cấu trúc văn bản
- ❌ RAG accuracy thấp
- ❌ Embedding quality kém

**Khi nào dùng:** Chỉ để prototyping nhanh, không dùng production.

---

### 2.2 Recursive Chunking

```
┌─────────────────────────────────────────────────────────────────┐
│                 Recursive Splitting Process                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Original Text                                                 │
│        │                                                        │
│        ▼                                                        │
│   Split by "\n\n" (paragraphs)                                  │
│        │                                                        │
│        ├── Chunk < max_size? → Keep                             │
│        │                                                        │
│        └── Chunk > max_size? → Split by "\n" (lines)            │
│                    │                                            │
│                    ├── Still > max_size? → Split by ". "        │
│                    │                                            │
│                    └── Still > max_size? → Split by " "         │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**Separators hierarchy:**
1. `"\n\n"` - Paragraphs (ưu tiên cao nhất)
2. `"\n"` - Lines
3. `". "` - Sentences
4. `" "` - Words (fallback cuối cùng)

**Ưu điểm:**
- ✅ Nhanh (~500 chunks/s)
- ✅ Tôn trọng paragraph boundaries
- ✅ Không cần dependencies phức tạp
- ✅ Phù hợp batch processing

**Nhược điểm:**
- ❌ Không hiểu ngữ nghĩa
- ❌ Có thể tạo chunks thiếu coherence
- ❌ Không tối ưu cho sách có cấu trúc phức tạp

**Config tối ưu cho tiếng Việt:**
```python
{
    "chunk_size": 800,
    "overlap": 100,
    "separators": ["\n\n", "\n", ". ", ", ", " "],
    # Thêm dấu phẩy vì tiếng Việt hay dùng câu dài
}
```

---

### 2.3 Semantic Chunking

```
┌─────────────────────────────────────────────────────────────────┐
│              Semantic Chunking Pipeline                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Step 1: Split into sentences                                  │
│   ────────────────────────────────────────                      │
│   "AI là... | ML là subset... | Deep Learning sử dụng..."       │
│                                                                 │
│   Step 2: Embed each sentence                                   │
│   ────────────────────────────────────────                      │
│   S1 → [0.1, 0.3, ...] (1024-dim vector)                        │
│   S2 → [0.2, 0.4, ...]                                          │
│   S3 → [0.15, 0.35, ...]                                        │
│                                                                 │
│   Step 3: Calculate cosine similarity between consecutive       │
│   ────────────────────────────────────────                      │
│   sim(S1, S2) = 0.85  ← Same topic (AI/ML)                      │
│   sim(S2, S3) = 0.82  ← Same topic                              │
│   sim(S3, S4) = 0.45  ← Topic change! SPLIT HERE                │
│                                                                 │
│   Step 4: Split at low similarity points                        │
│   ────────────────────────────────────────                      │
│   Chunk 1: [S1, S2, S3]  →  "AI là... ML là... Deep Learning"   │
│   Chunk 2: [S4, S5, ...]  →  "Python được dùng để..."           │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**Similarity Threshold tuning:**

| Threshold | Kết quả                  | Use case           |
|:----------|:-------------------------|:-------------------|
| 0.5       | Ít splits, chunks lớn    | Overview summaries |
| 0.7       | Balanced (recommended)   | General Q&A        |
| 0.85      | Nhiều splits, chunks nhỏ | Detailed search    |

**Ưu điểm:**
- ✅ Chunks có semantic coherence cao
- ✅ Tự động detect topic boundaries
- ✅ Không cần biết cấu trúc document
- ✅ Phù hợp articles, papers không có headings

**Nhược điểm:**
- ❌ Chậm (~100 chunks/s) vì phải embed mỗi sentence
- ❌ Cần embedding model tốt
- ❌ Threshold cần tuning per domain
- ❌ Có thể bỏ qua structural boundaries quan trọng

---

### 2.4 Agentic Chunking (LLM-powered)

```
┌─────────────────────────────────────────────────────────────────┐
│              Agentic Chunking Pipeline                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Step 1: Send text to LLM with structured prompt               │
│   ──────────────────────────────────────────────                │
│   Prompt: "Analyze this text and identify natural topic         │
│   boundaries. Return JSON with start/end positions and          │
│   topic descriptions for each chunk."                           │
│                                                                 │
│   Step 2: LLM returns structured output                         │
│   ──────────────────────────────────────────────                │
│   [                                                             │
│     {"start": 0, "end": 1500,                                   │
│      "topic": "Giới thiệu về Machine Learning"},                │
│     {"start": 1501, "end": 3200,                                │
│      "topic": "Các thuật toán supervised learning"},            │
│     ...                                                         │
│   ]                                                             │
│                                                                 │
│   Step 3: Extract chunks based on LLM analysis                  │
│   ──────────────────────────────────────────────                │
│   Chunk 1 + metadata: topic, summary, entities                  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**Prompt template tối ưu:**

```python
AGENTIC_PROMPT = """
Bạn là chuyên gia phân tích văn bản. Hãy chia văn bản sau thành các đoạn
có ý nghĩa hoàn chỉnh (500-1000 từ mỗi đoạn).

Yêu cầu:
1. Mỗi chunk phải chứa một chủ đề hoàn chỉnh
2. Không cắt giữa câu hoặc ý tưởng
3. Giữ nguyên các công thức, bảng, danh sách
4. Xác định topic chính cho mỗi chunk

Trả về JSON:
[
  {"start": int, "end": int, "topic": "mô tả ngắn bằng tiếng Việt"}
]

Văn bản:
{text}
"""
```

**LLM Provider comparison:**

| Provider | Model            | Speed        | Quality | 
|:---------|:-----------------|:-------------|:--------|
| OpenAI   | gpt-4o-mini      | Fast         | High    |
| OpenAI   | gpt-4o           | Medium       | Highest |
| Gemini   | gemini-1.5-flash | Fast         | High    |
| Claude   | claude-3-haiku   | Fast         | High    |
| Ollama   | llama3.2         | Slow (local) | Medium  |

**Ưu điểm:**
- ✅ Chất lượng chunking cao nhất (ước lượng 90-95% RAG accuracy)
- ✅ LLM hiểu context, ngữ nghĩa sâu
- ✅ Tự động tạo topic summaries
- ✅ Xử lý tốt edge cases phức tạp

**Nhược điểm:**
- ❌ Rất chậm (~5-10 chunks/s)
- ❌ Chi phí cao (LLM API calls)
- ❌ Phụ thuộc vào external API
- ❌ Không deterministic (output có thể thay đổi)

**Khi nào dùng:**
- Tài liệu quan trọng, cần chất lượng cao
- Budget cho LLM costs
- Không cần real-time processing

---

### 2.5 Hybrid Chunking (Recommended)

```
┌─────────────────────────────────────────────────────────────────┐
│              Hybrid Chunking Pipeline                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │ Phase 1: Structure-based Splitting                      │   │
│   │ ─────────────────────────────────────────────────────── │   │
│   │ • Detect headings: Chương, Bài, Mục, ##, ###            │   │
│   │ • Split by paragraphs (\n\n)                            │   │
│   │ • Keep lists/tables as atomic units                     │   │
│   │ Output: Structural blocks                               │   │
│   └─────────────────────────────────────────────────────────┘   │
│                          │                                      │
│                          ▼                                      │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │ Phase 2: Size-based Decision                            │   │
│   │ ─────────────────────────────────────────────────────── │   │
│   │                                                         │   │
│   │   Block < 300 tokens?                                   │   │
│   │        │                                                │   │
│   │        └── YES → Merge with adjacent blocks             │   │
│   │                                                         │   │
│   │   Block > 800 tokens?                                   │   │
│   │        │                                                │   │
│   │        └── YES → Apply Semantic Chunking                │   │
│   │                                                         │   │
│   │   300 ≤ Block ≤ 800 tokens?                             │   │
│   │        │                                                │   │
│   │        └── Keep as-is                                   │   │
│   │                                                         │   │
│   └─────────────────────────────────────────────────────────┘   │
│                          │                                      │
│                          ▼                                      │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │ Phase 3: Overlap & Finalization                         │   │
│   │ ─────────────────────────────────────────────────────── │   │
│   │ • Add 50-100 token overlap between chunks               │   │
│   │ • Enrich metadata (position, parent_ids, topic)         │   │
│   │ Output: Optimized chunks (300-800 tokens)               │   │
│   └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**Vietnamese-specific patterns:**

```python
VIETNAMESE_HEADING_PATTERNS = [
    r"^(CHƯƠNG|Chương)\s+\d+",           # Chương 1, CHƯƠNG 2
    r"^(BÀI|Bài)\s+\d+",                  # Bài 1, BÀI 2
    r"^(PHẦN|Phần)\s+[IVX\d]+",           # Phần I, Phần 1
    r"^(MỤC|Mục)\s+\d+",                  # Mục 1
    r"^\d+\.\d+\.?\s+[A-ZÀÁẢÃẠ]",        # 1.1 Giới thiệu
    r"^#{1,6}\s+",                         # Markdown headings
]

VIETNAMESE_SENTENCE_ENDERS = [
    ". ", "! ", "? ", "。",               # Standard
    ".\n", "!\n", "?\n",                   # End of paragraph
]
```

**Ưu điểm:**
- ✅ Cân bằng tốt giữa quality và speed
- ✅ Tôn trọng cấu trúc sách giáo khoa
- ✅ Không cần LLM (tiết kiệm chi phí)
- ✅ Chunks có semantic coherence tốt
- ✅ Phù hợp nhất cho textbooks

**Nhược điểm:**
- ❌ Cần tuning patterns cho từng loại document
- ❌ Không tốt với documents không có structure
- ❌ Chậm hơn Recursive (~200 vs ~500 chunks/s)

---

## 3. So sánh Tổng hợp

### 3.1 Bảng so sánh Performance

| Phương pháp      | Tốc độ xử lý   | Tốc độ truy vấn | Độ chính xác RAG | Chi phí         | Phù hợp               |
|:-----------------|:---------------|:----------------|:-----------------|:----------------|:----------------------|
| **Fixed-size**   | ~1000 chunks/s | <50ms           | 60-70%           | Thấp            | Không khuyến nghị     |
| **Recursive**    | ~500 chunks/s  | <50ms           | 70-80%           | Thấp            | Documents đơn giản    |
| **Semantic**     | ~100 chunks/s  | <100ms          | 80-90%           | Trung bình      | Articles, papers      |
| **Agentic**      | ~5-10 chunks/s | <100ms          | 90-95%           | Cao (LLM calls) | Premium use cases     |
| **Hybrid** ✅    | ~200 chunks/s  | <100ms          | 85-95%           | Trung bình      | **Sách giáo khoa**    |

### 3.2 Decision Matrix

```
┌────────────────────────────────────────────────────────────────────────┐
│                    Strategy Selection Guide                            │
├────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│   Document có structure rõ ràng?                                       │
│        │                                                               │
│        ├── YES → Cần chất lượng cao nhất?                              │
│        │           │                                                   │
│        │           ├── YES + Budget → Agentic                          │
│        │           │                                                   │
│        │           └── NO → HYBRID ✅ (recommended)                    │
│        │                                                               │
│        └── NO → Documents ngắn (<5 pages)?                             │
│                   │                                                    │
│                   ├── YES → Recursive (fast)                           │
│                   │                                                    │
│                   └── NO → Semantic (topic detection)                  │
│                                                                        │
└────────────────────────────────────────────────────────────────────────┘
```

### 3.3 Trade-off Analysis

| Criteria        | Recursive          | Semantic           | Agentic            | Hybrid             |
|:----------------|:------------------:|:------------------:|:------------------:|:------------------:|
| **Speed**       | ⭐⭐⭐⭐⭐ (5)   | ⭐⭐ (2)          | ⭐ (1)            | ⭐⭐⭐ (3)        |
| **Quality**     | ⭐⭐ (2)          | ⭐⭐⭐⭐ (4)     | ⭐⭐⭐⭐⭐ (5)   | ⭐⭐⭐⭐ (4)     |
| **Cost**        | ⭐⭐⭐⭐⭐ Free  | ⭐⭐⭐⭐ Low     | ⭐ High           | ⭐⭐⭐⭐ Low     |
| **Consistency** | ⭐⭐⭐⭐⭐ (5)   | ⭐⭐⭐⭐ (4)     | ⭐⭐⭐ (3)       | ⭐⭐⭐⭐ (4)     |
| **Vietnamese**  | ⭐⭐⭐ (3)        | ⭐⭐⭐⭐ (4)     | ⭐⭐⭐⭐⭐ (5)  | ⭐⭐⭐⭐ (4)     |
| **Textbooks**   | ⭐⭐ (2)          | ⭐⭐⭐ (3)        | ⭐⭐⭐⭐ (4)     | ⭐⭐⭐⭐⭐ (5)  |
|                 |                    |                    |                    |                    |
| **Tổng điểm**   | **22/30**          | **21/30**          | **23/30**          | **25/30** ✅       |

> **Hybrid** có tổng điểm cao nhất khi cân bằng tất cả tiêu chí, phù hợp nhất cho sách giáo khoa.

### 3.4 Performance Benchmarks (60 sách) (ước lượng)

| Strategy     | Processing Time | Storage    | RAG Accuracy |
|:-------------|:----------------|:-----------|:-------------|
| Recursive    | ~30 phút        | ~400MB     | 70-75%       |
| Semantic     | ~3 giờ          | ~450MB     | 80-85%       |
| Agentic      | ~12 giờ         | ~500MB     | 90-95%       |
| **Hybrid**   | **~2 giờ**      | **~450MB** | **85-90%**   |

### 3.5 Strategy Configuration

```python
CHUNKING_STRATEGIES = {
    "hybrid": {
        "description": "Structure-based + Semantic (recommended for textbooks)",
        "chunk_size": {"min": 300, "max": 800},
        "overlap": 100,
        "requires_llm": False,
        "speed": "medium",
        "quality": "high"
    },
    "semantic": {
        "description": "Embedding-based topic boundary detection",
        "chunk_size": {"min": 400, "max": 600},
        "overlap": 50,
        "similarity_threshold": 0.7,
        "requires_llm": False,
        "speed": "slow",
        "quality": "high"
    },
    "agentic": {
        "description": "LLM-powered intelligent chunking",
        "chunk_size": {"min": 500, "max": 1000},
        "overlap": 100,
        "llm_provider": "openai",
        "llm_model": "gpt-4o-mini",
        "requires_llm": True,
        "speed": "very_slow",
        "quality": "highest"
    },
    "recursive": {
        "description": "Fast hierarchical text splitting",
        "chunk_size": 800,
        "overlap": 100,
        "separators": ["\n\n", "\n", ". ", " "],
        "requires_llm": False,
        "speed": "fast",
        "quality": "medium"
    }
}
```

### 3.6 Strategy Selection Guide

| Use Case                                | Strategy Khuyến nghị |
|:----------------------------------------|:---------------------|
| Sách giáo khoa có cấu trúc rõ           | **Hybrid** (default) |
| Documents không có headings             | Semantic             |
| Tài liệu quan trọng, cần chất lượng cao | Agentic              |
| Batch processing nhanh                  | Recursive            |
| A/B testing RAG quality                 | All strategies       |

---

## 4. Best Practices

### 4.1 Chunk Size Guidelines

```
┌──────────────────────────────────────────────────────────────────┐
│              Optimal Chunk Size by Use Case                      │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│   200-400 tokens                                                 │
│   ├── Precise factual Q&A                                        │
│   ├── Definition lookups                                         │
│   └── Code snippets                                              │
│                                                                  │
│   400-600 tokens (Sweet spot)                                    │
│   ├── General Q&A                                                │
│   ├── Concept explanations                                       │
│   └── Most RAG applications                                      │
│                                                                  │
│   600-1000 tokens                                                │
│   ├── Complex reasoning                                          │
│   ├── Multi-step explanations                                    │
│   └── Summarization tasks                                        │
│                                                                  │
│   1000+ tokens                                                   │
│   ├── Full context needed                                        │
│   ├── Legal/Medical documents                                    │
│   └── Long-form analysis                                         │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

### 4.2 Overlap Strategy

```python
# Overlap giúp preserve context ở chunk boundaries

# Ví dụ: Câu hỏi về "backpropagation"
# Chunk N:   "...gradient descent. Backpropagation là..."
# Chunk N+1: "...Backpropagation là thuật toán tính gradient..."
#            ↑ Overlap đảm bảo context không bị mất

RECOMMENDED_OVERLAP = {
    "short_chunks": 50,   # <400 tokens
    "medium_chunks": 100, # 400-800 tokens
    "long_chunks": 150,   # >800 tokens
}
```

### 4.3 Metadata Enrichment

```python
# Metadata giúp filtering và context trong RAG

chunk_metadata = {
    # Hierarchy (để filter search)
    "series_id": "uuid",
    "grade_id": "uuid",
    "book_id": "uuid",
    "chapter_id": "uuid",
    "section_id": "uuid",

    # Position (để sort và expand)
    "chunk_index": 5,
    "position_start": 1500,
    "position_end": 2300,

    # Semantic (để enrich RAG context)
    "semantic_topic": "Machine Learning cơ bản",
    "entities": ["neural network", "gradient descent"],

    # Versioning (để A/B test)
    "strategy_used": "hybrid",
    "version": 2,
    "is_active": True,
}
```

### 4.4 Re-chunking với Versioning

Hệ thống sử dụng **Soft Delete + Versioning** để hỗ trợ thử nghiệm nhiều strategies:

```
┌─────────────────────────────────────────────────────────────────┐
│                    Re-chunking Flow                             │
└─────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│  Step 1: Deactivate old chunks (không xóa)                      │
│  ─────────────────────────────────────────────────────────────  │
│  UPDATE chunks SET is_active = false WHERE section_id = ?       │
│  Qdrant: Giữ nguyên vectors cũ (filter by is_active khi search) │
└─────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│  Step 2: Create new chunks với version + 1                      │
│  ─────────────────────────────────────────────────────────────  │
│  INSERT chunks với version = old_version + 1, is_active = true  │
│  Qdrant: Upsert vectors mới với is_active = true                │
└─────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│  Step 3: Verify & Cleanup (optional)                            │
│  ─────────────────────────────────────────────────────────────  │
│  • Verify new chunks searchable                                 │
│  • Optionally delete old versions after N days                  │
│  • Rollback: SET is_active = true cho version cũ nếu có lỗi     │
└─────────────────────────────────────────────────────────────────┘
```

**Re-chunk Scope Options:**

| Scope   | Xóa/Deactivate                              | Use Case             |
|:--------|:--------------------------------------------|:---------------------|
| Section | Chunks của 1 section                        | Sửa lỗi nhỏ          |
| Chapter | Chunks của tất cả sections trong chapter    | Cập nhật chapter     |
| Book    | Chunks + Sections + Chapters của book       | Đổi strategy toàn bộ |
| Series  | Toàn bộ books trong series                  | Hiếm khi cần         |

**Lợi ích của Versioning:**
1. **Rollback**: Khôi phục version cũ nếu re-chunk thất bại
2. **A/B Testing**: So sánh RAG quality giữa các strategies
3. **No Downtime**: Search vẫn hoạt động trong khi re-chunk
4. **Audit Trail**: Lịch sử thay đổi chunks

---

## 5. Kết luận cho Bộ sách

### 5.1 Recommendation

Với 60 sách giáo khoa tiếng Việt có cấu trúc rõ ràng:

| Tiêu chí             | Recommendation                   |
|:---------------------|:---------------------------------|
| **Primary Strategy** | **Hybrid** (default)             |
| **Chunk Size**       | 300-800 tokens                   |
| **Overlap**          | 100 tokens                       |
| **Fallback**         | Recursive (cho batch processing) |
| **Premium Option**   | Agentic (cho sách quan trọng)    |

### 5.2 Lý do chọn Hybrid cho sách giáo khoa

1. **Cấu trúc sách rõ ràng**: Sách giáo khoa có headings, sections, lists → tận dụng structure-based
2. **Nội dung dài**: Một số sections dài cần semantic splitting → kết hợp semantic
3. **Cân bằng chi phí/chất lượng**: Không cần LLM calls như Agentic, nhưng tốt hơn Fixed-size
4. **Tối ưu cho RAG**: Chunks 300-800 tokens tối ưu cho context window của LLM

### 5.3 Workflow đề xuất

1. Upload sách → Hybrid chunking (default)
2. Test RAG quality
3. Nếu quality thấp → Re-chunk với Agentic
4. Nếu cần batch process nhanh → Recursive
5. Versioning cho phép rollback và A/B testing

### 5.4 Ước tính xử lý 60 sách

- **Thời gian xử lý**: 2-4 giờ (với Hybrid)
- **Embeddings**: ~35,000 vectors
- **Storage**: ~500MB (Qdrant) + ~200MB (PostgreSQL)

---

*Document created: 2025-12-23*
*Last updated: 2025-12-23*
*Version: 1.0*
