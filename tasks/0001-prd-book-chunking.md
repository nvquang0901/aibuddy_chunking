# PRD: Book Chunking System

## 1. Introduction/Overview

### Bối cảnh
Dự án hiện có 60 file PDF sách giáo khoa tiếng Việt được tổ chức theo cấu trúc phân cấp:

**4 Bộ sách (Series):**
- **HTLT** (Hành Trình Lý Tưởng Tuổi trẻ Việt Nam) - 12 sách (general_01 → general_12)
- **SĐ** (Sống đẹp theo gương bác Hồ) - 12 sách (general_01 → general_12)
- **TTNT** (Trí tuệ nhân tạo) - 24 sách:
  - Lý thuyết: LT_01 → LT_12
  - Thực hành: TH_01 → TH_12
- **VHNT** (Văn hóa - Nghệ Thuật) - 12 sách (general_01 → general_12)

**Cấu trúc phân cấp:**
```
Series (Bộ sách)
└── Grade (Khối 1-12)
    └── Book Type (LT/TH/General)
        └── Chapter (Chương)
            └── Section (Mục)
                └── Chunk (Đoạn text)
```

### Vấn đề cần giải quyết
Người dùng cần một hệ thống để:
1. Trích xuất và chia nhỏ (chunk) nội dung từ các sách PDF
2. Tìm kiếm nội dung theo ngữ nghĩa (semantic search)
3. Hỏi đáp với nội dung sách thông qua AI (RAG - Retrieval-Augmented Generation)
4. Tóm tắt nội dung theo chương/phần

### Giải pháp
Xây dựng một hệ thống Book Chunking với giao diện Web UI, sử dụng Python và các thư viện AI hiện đại (LangChain/LlamaIndex), hỗ trợ nhiều LLM providers và sử dụng open-source embedding models cho tiếng Việt.

---

## 2. Goals

### Mục tiêu chính
1. **Xử lý PDF thông minh**: Trích xuất text từ cả PDF text-based và scanned (OCR)
2. **Chunking hiệu quả**: Chia nhỏ nội dung sách theo ngữ nghĩa với overlap để đảm bảo context
3. **Semantic Search**: Tìm kiếm nội dung theo ý nghĩa, không chỉ từ khóa
4. **RAG System**: Hỏi đáp với nội dung sách sử dụng nhiều LLM providers
5. **Tóm tắt nội dung**: Tạo bản tóm tắt cho từng phần/chương
6. **Web UI thân thiện**: Giao diện dễ sử dụng để upload, quản lý và tương tác với sách

### Mục tiêu kỹ thuật
1. Hỗ trợ incremental processing (thêm sách mới dần dần)
2. Tối ưu cho nội dung tiếng Việt
3. Sử dụng open-source embedding models
4. Kiến trúc modular, dễ mở rộng
5. Docker-ready để linh hoạt trong triển khai

---

## 3. User Stories

### US-01: Upload sách
> Là một người dùng, tôi muốn upload file PDF sách lên hệ thống để hệ thống xử lý và lưu trữ nội dung.

**Acceptance Criteria:**
- Có thể upload một hoặc nhiều file PDF cùng lúc
- Chọn được danh mục cho sách (HTLT, SĐ, TTNT, VHNT hoặc tạo mới)
- Hiển thị progress bar khi đang xử lý
- Thông báo khi xử lý hoàn tất hoặc có lỗi

### US-02: Tìm kiếm nội dung
> Là một người dùng, tôi muốn tìm kiếm nội dung trong các sách đã upload theo ngữ nghĩa để tìm được thông tin liên quan.

**Acceptance Criteria:**
- Nhập câu hỏi/từ khóa bằng tiếng Việt
- Hiển thị kết quả với đoạn text liên quan
- Hiển thị nguồn (tên sách, trang, chương)
- Có thể filter theo danh mục hoặc sách cụ thể

### US-03: Hỏi đáp với sách (RAG)
> Là một người dùng, tôi muốn đặt câu hỏi và nhận câu trả lời dựa trên nội dung sách để hiểu sâu hơn về chủ đề.

**Acceptance Criteria:**
- Nhập câu hỏi bằng tiếng Việt
- Nhận câu trả lời được tổng hợp từ nội dung sách
- Hiển thị các nguồn tham khảo (citations)
- Có thể chọn LLM provider (OpenAI, Gemini, Claude, Ollama...)
- Có thể giới hạn phạm vi tìm kiếm (theo danh mục/sách)

### US-04: Tóm tắt nội dung
> Là một người dùng, tôi muốn xem bản tóm tắt của một cuốn sách hoặc chương cụ thể để nắm bắt nhanh nội dung chính.

**Acceptance Criteria:**
- Chọn sách hoặc chương cần tóm tắt
- Hiển thị bản tóm tắt ngắn gọn
- Có thể điều chỉnh độ dài tóm tắt (ngắn/trung bình/dài)

### US-05: Quản lý thư viện sách
> Là một người dùng, tôi muốn xem danh sách và quản lý các sách đã upload để theo dõi và tổ chức nội dung.

**Acceptance Criteria:**
- Xem danh sách sách theo danh mục
- Xem thông tin chi tiết sách (số trang, số chunks, ngày upload)
- Xóa sách khỏi hệ thống
- Xử lý lại (re-process) sách nếu cần

---

## 4. Functional Requirements

### 4.1 PDF Processing
| ID | Requirement |
|----|-------------|
| FR-01 | Hệ thống phải hỗ trợ upload file PDF với dung lượng tối đa 100MB |
| FR-02 | Hệ thống phải trích xuất text từ PDF text-based sử dụng thư viện như PyMuPDF hoặc pdfplumber |
| FR-03 | Hệ thống phải hỗ trợ OCR cho scanned PDF sử dụng Tesseract hoặc PaddleOCR (hỗ trợ tiếng Việt) |
| FR-04 | Hệ thống phải tự động detect loại PDF (text-based hoặc scanned) |
| FR-05 | Hệ thống phải trích xuất metadata từ PDF (số trang, title nếu có) |

### 4.2 Multi-layer Chunking (6 Levels)
| ID | Requirement |
|----|-------------|
| FR-06 | Hệ thống phải hỗ trợ multi-layer chunking với 6 levels phân cấp |
| FR-07 | **Level 1 (Series)**: Tạo series summary embedding cho mỗi bộ sách (HTLT, SĐ, TTNT, VHNT) |
| FR-08 | **Level 2 (Grade)**: Tạo grade summary embedding cho từng khối (1-12) trong mỗi series |
| FR-09 | **Level 3 (Book)**: Tạo book summary embedding cho từng cuốn sách (LT/TH/General) |
| FR-10 | **Level 4 (Chapter)**: Tạo chapter summary embedding cho từng chương |
| FR-11 | **Level 5 (Section)**: Tạo section embedding cho từng mục/phần trong chương |
| FR-12 | **Level 6 (Chunk)**: Chia section thành chunks với Hybrid Chunking (Structure + Semantic) |
| FR-13 | Hệ thống phải hỗ trợ overlap giữa các chunks (mặc định: 100-200 tokens) |
| FR-14 | Mỗi entity phải lưu parent references đầy đủ: series_id, grade_id, book_id, chapter_id, section_id |
| FR-15 | Hệ thống phải hỗ trợ "expand to parent" - khi cần thêm context, lấy section/chapter/book level |

### 4.2.1 Multi-Strategy Chunking (Level 6)

Hệ thống hỗ trợ nhiều chunking strategies để người dùng có thể lựa chọn phù hợp với use case:

| ID | Requirement |
|----|-------------|
| FR-16 | Hệ thống phải hỗ trợ 4 chunking strategies: Hybrid, Semantic, Agentic, Recursive |
| FR-17 | Hệ thống phải cho phép chọn strategy khi processing sách (mặc định: Hybrid) |
| FR-18 | Hệ thống phải lưu strategy đã dùng trong metadata của chunks |
| FR-19 | Hệ thống phải cho phép re-chunk với strategy khác mà không mất data gốc (sử dụng versioning) |

#### Strategy 1: Hybrid Chunking (Default)
| ID | Requirement |
|----|-------------|
| FR-20 | Hybrid Chunking kết hợp Structure-based và Semantic chunking |
| FR-21 | **Step 1 - Structure-based**: Chia theo cấu trúc sách (headings, paragraphs, lists) |
| FR-22 | **Step 2 - Semantic**: Với mỗi structural block, chia tiếp theo ngữ nghĩa nếu > 1000 tokens |
| FR-23 | Chunk size target: 300-800 tokens |

#### Strategy 2: Semantic Chunking
| ID | Requirement |
|----|-------------|
| FR-24 | Semantic chunking sử dụng embedding similarity để detect topic boundaries |
| FR-25 | Embed từng câu và tính cosine similarity giữa các câu liên tiếp |
| FR-26 | Split tại điểm có similarity drop đáng kể (threshold configurable) |
| FR-27 | Chunk size target: 400-600 tokens |

#### Strategy 3: Agentic Chunking
| ID | Requirement |
|----|-------------|
| FR-28 | Agentic chunking sử dụng LLM để phân tích và chia chunks thông minh |
| FR-29 | LLM xác định topic boundaries và tạo chunk summaries |
| FR-30 | Hỗ trợ configurable LLM provider (OpenAI, Gemini, Claude, Ollama) |
| FR-31 | Chunk size target: 500-1000 tokens (LLM determines optimal split) |

#### Strategy 4: Recursive Chunking
| ID | Requirement |
|----|-------------|
| FR-32 | Recursive chunking sử dụng hierarchical separators: ["\n\n", "\n", ". ", " "] |
| FR-33 | Chunk size configurable: 500-1000 tokens (mặc định: 800) |
| FR-34 | Overlap configurable: 50-200 tokens (mặc định: 100) |

#### Common Requirements
| ID | Requirement |
|----|-------------|
| FR-35 | Mỗi chunk phải có metadata: position_in_section, semantic_topic, parent_ids, strategy_used |
| FR-36 | Tất cả strategies phải hỗ trợ overlap giữa chunks |

### 4.3 Intelligent Extraction (LangExtract)
| ID | Requirement |
|----|-------------|
| FR-37 | Hệ thống phải sử dụng LangExtract để trích xuất metadata sách (title, author, chapters) |
| FR-38 | Hệ thống phải extract cấu trúc sách (chapters, sections, headings) tự động |
| FR-39 | Hệ thống phải identify và extract key entities/concepts từ nội dung |
| FR-40 | Mỗi extraction phải có source grounding (vị trí trong text gốc) |
| FR-41 | Hệ thống phải tạo structured summaries cho từng level (series, grade, book, chapter, section) |
| FR-42 | Hệ thống phải detect và map book type (LT/TH/General) từ filename hoặc content |

### 4.4 Embedding & Vector Storage
| ID | Requirement |
|----|-------------|
| FR-43 | Hệ thống phải sử dụng open-source embedding model hỗ trợ tiếng Việt (khuyến nghị: BAAI/bge-m3) |
| FR-44 | Hệ thống phải lưu trữ embeddings trong Qdrant với 6 collections: series, grades, books, chapters, sections, chunks |
| FR-45 | Hệ thống phải hỗ trợ multi-level search: search ở level phù hợp với query complexity |
| FR-46 | Hệ thống phải hỗ trợ hierarchical retrieval: chunk → section → chapter → book → grade → series |
| FR-47 | Chunks phải được enrich với metadata từ LangExtract (entities, semantic_topic) |
| FR-48 | Mỗi level phải có payload chứa full parent_ids để navigate hierarchy |
| FR-49 | Hệ thống phải hỗ trợ cross-level search (ví dụ: tìm trong tất cả sách lớp 10) |

### 4.5 RAG & Q&A
| ID | Requirement |
|----|-------------|
| FR-50 | Hệ thống phải hỗ trợ nhiều LLM providers: OpenAI, Google Gemini, Anthropic Claude, Ollama (local) |
| FR-51 | Hệ thống phải cho phép người dùng chọn LLM provider và model |
| FR-52 | Hệ thống phải retrieve ở multiple levels: thử chunk trước, expand lên section/chapter/book nếu cần |
| FR-53 | Hệ thống phải hỗ trợ filter theo series/grade/book/chapter/entity khi search |
| FR-54 | Hệ thống phải tạo prompt với context từ retrieved content và gửi đến LLM |
| FR-55 | Hệ thống phải hiển thị citations với full hierarchy path (Series → Grade → Book → Chapter → Section) |
| FR-56 | Hệ thống phải hỗ trợ "Compare across grades" - so sánh concept giữa các khối lớp |

### 4.6 Summarization
| ID | Requirement |
|----|-------------|
| FR-57 | Hệ thống phải có khả năng tóm tắt ở mọi level: series, grade, book, chapter, section |
| FR-58 | Hệ thống phải hỗ trợ nhiều độ dài tóm tắt (ngắn: ~100 words, trung bình: ~300 words, dài: ~500 words) |
| FR-59 | Summarization phải tận dụng pre-generated summaries từ các levels cao hơn |
| FR-60 | Hệ thống phải hỗ trợ "Progressive summary" - từ series overview đến chapter details |

### 4.7 Web UI
| ID | Requirement |
|----|-------------|
| FR-61 | Hệ thống phải có trang Upload với drag-and-drop support và auto-detect series/grade |
| FR-62 | Hệ thống phải có trang Library hiển thị hierarchy: Series → Grade → Books |
| FR-63 | Hệ thống phải có trang Search với multi-level results và faceted filtering |
| FR-64 | Hệ thống phải có trang Chat cho RAG Q&A với scope selection (series/grade/book) |
| FR-65 | Hệ thống phải có trang Book Detail hiển thị full hierarchy: chapters → sections → chunks |
| FR-66 | Hệ thống phải có trang Settings để cấu hình LLM providers, API keys và chunking strategy |
| FR-67 | UI phải responsive và hỗ trợ tiếng Việt |
| FR-68 | Hệ thống phải có breadcrumb navigation theo hierarchy path |
| FR-69 | Hệ thống phải có UI để chọn chunking strategy khi processing sách |

### 4.8 API
| ID | Requirement |
|----|-------------|
| FR-70 | Hệ thống phải cung cấp REST API cho tất cả các chức năng chính |
| FR-71 | API phải hỗ trợ query parameters: `level`, `series_id`, `grade_id`, `book_id`, `strategy` để filter |
| FR-72 | API phải có documentation (Swagger/OpenAPI) |
| FR-73 | API phải hỗ trợ batch operations cho processing nhiều sách cùng lúc |
| FR-74 | API endpoint `/process` phải accept `strategy` parameter: hybrid, semantic, agentic, recursive |

---

## 5. Non-Goals (Out of Scope)

Các tính năng sau **KHÔNG** nằm trong phạm vi của PRD này:

1. **User Authentication/Authorization**: Không có hệ thống đăng nhập/phân quyền (single-user mode)
2. **Multi-language support**: Chỉ tập trung vào tiếng Việt, không hỗ trợ đa ngôn ngữ
3. **Collaborative features**: Không có tính năng chia sẻ, comment, collaboration
4. **Mobile app**: Chỉ có Web UI, không có mobile application
5. **Advanced analytics**: Không có báo cáo thống kê chi tiết về usage
6. **PDF editing**: Không cho phép chỉnh sửa nội dung PDF gốc
7. **Real-time sync**: Không đồng bộ với cloud storage (Google Drive, Dropbox...)
8. **Fine-tuning models**: Không fine-tune embedding hoặc LLM models

---

## 6. Design Considerations

### 6.1 Tech Stack đề xuất

```
Backend:
├── Python 3.10+
├── FastAPI (Web framework)
├── LangChain hoặc LlamaIndex (RAG framework)
├── Qdrant (Vector database)
├── PostgreSQL (Metadata storage)
├── PyMuPDF/pdfplumber (PDF extraction)
├── PaddleOCR (OCR cho tiếng Việt)
├── LangExtract (Intelligent extraction - Google)
└── sentence-transformers (Embeddings)

Frontend:
├── React hoặc Vue.js
├── TailwindCSS
└── Axios (API calls)

DevOps:
├── Docker & Docker Compose
└── Poetry/pip (Python dependencies)
```

### 6.2 UI/UX Guidelines

1. **Clean & Minimal**: Giao diện đơn giản, tập trung vào chức năng chính
2. **Vietnamese-first**: Tất cả labels và messages bằng tiếng Việt
3. **Progress indicators**: Hiển thị rõ ràng khi đang xử lý
4. **Responsive**: Hoạt động tốt trên desktop và tablet
5. **Dark mode**: Hỗ trợ dark mode (optional)

### 6.3 Cấu trúc thư mục đề xuất

```
book-chunking/
├── backend/
│   ├── app/
│   │   ├── api/           # API routes
│   │   ├── core/          # Config, settings
│   │   ├── models/        # Pydantic models
│   │   ├── services/      # Business logic
│   │   │   ├── pdf_processor.py
│   │   │   ├── chunker.py
│   │   │   ├── extractor.py        # LangExtract service
│   │   │   ├── embedder.py
│   │   │   ├── retriever.py
│   │   │   └── llm_service.py
│   │   └── db/            # Database
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── services/
│   └── package.json
├── data/
│   ├── uploads/           # Uploaded PDFs
│   └── vectordb/          # Qdrant storage
├── docker-compose.yml
└── README.md
```

---

## 7. Technical Considerations

### 7.1 Dependencies & Libraries

**Core Python Libraries:**
- `langchain` hoặc `llama-index` - RAG framework
- `qdrant-client` - Vector database client
- `sentence-transformers` - Embedding models
- `fastapi` + `uvicorn` - Web server
- `pymupdf` hoặc `pdfplumber` - PDF extraction
- `paddleocr` hoặc `pytesseract` - OCR
- `openai`, `google-generativeai`, `anthropic` - LLM clients
- `asyncpg` + `SQLAlchemy` - PostgreSQL async client & ORM
- `langextract` - Intelligent structured extraction (Google)

### 7.2 Embedding Model Recommendations

Cho tiếng Việt, khuyến nghị sử dụng một trong các models sau:

1. **BAAI/bge-m3** - Multilingual, hiệu suất tốt
2. **sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2** - Nhẹ, nhanh
3. **intfloat/multilingual-e5-large** - Chính xác cao hơn, nặng hơn

### 7.3 Processing Pipeline: 6-Level Hierarchy + Hybrid Chunking

Hệ thống sử dụng pipeline kết hợp 6-Level Hierarchy và Hybrid Chunking:

```
┌─────────────────────────────────────────────────────────────────┐
│                    PDF Input (from Sach folder)                  │
│         Filename pattern: {series}/{type}_{grade}.pdf            │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│         Step 1: Parse Filename → Extract Series/Grade/Type       │
│  ─────────────────────────────────────────────────────────────  │
│  • TTNT/LT_01.pdf → Series: TTNT, Grade: 1, Type: LT            │
│  • HTLT/general_05.pdf → Series: HTLT, Grade: 5, Type: General  │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│              Step 2: PDF → Raw Text (PyMuPDF/OCR)               │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│              Step 3: LangExtract - Structure Extraction          │
│  ─────────────────────────────────────────────────────────────  │
│  • Extract book metadata (title, author)                         │
│  • Identify chapters/sections/headings structure                 │
│  • Extract key entities/concepts with source grounding           │
│  • Generate summaries for all levels                             │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│              Step 4: 6-Level Hierarchy Construction              │
│  ─────────────────────────────────────────────────────────────  │
│                                                                  │
│  Level 1: Series ────────────────────────────────────────────┐  │
│           (4 embeddings: HTLT, SĐ, TTNT, VHNT)               │  │
│                                                               │  │
│  Level 2: Grade ─────────────────────────────────────────┐   │  │
│           (48 embeddings: 4 series × 12 grades)          │   │  │
│                                                           │   │  │
│  Level 3: Book ──────────────────────────────────────┐   │   │  │
│           (60 embeddings: 1 per PDF file)            │   │   │  │
│                                                       │   │   │  │
│  Level 4: Chapter ───────────────────────────────┐   │   │   │  │
│           (~600 embeddings: ~10 per book)        │   │   │   │  │
│                                                   │   │   │   │  │
│  Level 5: Section ───────────────────────────┐   │   │   │   │  │
│           (~3000 embeddings: ~5 per chapter) │   │   │   │   │  │
│                                               │   │   │   │   │  │
│  Level 6: Chunk (Hybrid Chunking) ────────┐  │   │   │   │   │  │
│           (~30000 embeddings)              │  │   │   │   │   │  │
│           Structure-based + Semantic       │  │   │   │   │   │  │
│                                            │  │   │   │   │   │  │
└────────────────────────────────────────────┴──┴───┴───┴───┴───┴─┘
                                  │
                    ┌─────────────┴─────────────┐
                    ▼                           ▼
┌───────────────────────────────┐  ┌──────────────────────────────┐
│     PostgreSQL (Metadata)     │  │     Qdrant (Embeddings)      │
│  ───────────────────────────  │  │  ────────────────────────    │
│  Tables:                      │  │  6 Collections:              │
│  • series                     │  │  • series_embeddings         │
│  • grades                     │  │  • grade_embeddings          │
│  • books                      │  │  • book_embeddings           │
│  • chapters                   │  │  • chapter_embeddings        │
│  • sections                   │  │  • section_embeddings        │
│  • chunks                     │  │  • chunk_embeddings          │
│  • entities                   │  │                              │
│  • processing_jobs            │  │  Payload: full parent_ids    │
└───────────────────────────────┘  └──────────────────────────────┘
```

### 7.3.1 Hybrid Chunking Pipeline (Level 6)

```
┌─────────────────────────────────────────────────────────────────┐
│                     Section Content                              │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│           Step 1: Structure-based Chunking                       │
│  ─────────────────────────────────────────────────────────────  │
│  • Split by headings (h1, h2, h3)                                │
│  • Split by paragraphs                                           │
│  • Preserve lists, tables, code blocks as atomic units           │
│  → Output: Structural blocks                                     │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│           Step 2: Size Check                                     │
│  ─────────────────────────────────────────────────────────────  │
│  • If block < 300 tokens → merge with adjacent                   │
│  • If block > 800 tokens → apply Semantic Chunking               │
│  • If 300-800 tokens → keep as-is                                │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│           Step 3: Semantic Chunking (if needed)                  │
│  ─────────────────────────────────────────────────────────────  │
│  • Embed each sentence                                           │
│  • Calculate cosine similarity between consecutive sentences     │
│  • Split at points where similarity drops significantly          │
│  • Ensure overlap: 50-100 tokens                                 │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│           Output: Optimized Chunks (300-800 tokens each)         │
│  ─────────────────────────────────────────────────────────────  │
│  Metadata per chunk:                                             │
│  • series_id, grade_id, book_id, chapter_id, section_id          │
│  • position_in_section, chunk_index                              │
│  • semantic_topic (extracted by LangExtract)                     │
│  • entities (key concepts in this chunk)                         │
└─────────────────────────────────────────────────────────────────┘
```

**Hierarchical Retrieval Strategy:**
```
Query → Analyze query type & scope
         │
         ├─ Cross-series question? → Search Level 1 (series)
         │   "So sánh TTNT và HTLT"   → Return series summaries
         │
         ├─ Cross-grade question? → Search Level 2 (grades)
         │   "Nội dung lớp 10"        → Return grade summaries across series
         │
         ├─ Book-level question? → Search Level 3 (books)
         │   "Sách lý thuyết TTNT"    → Return book summaries
         │
         ├─ Chapter question? → Search Level 4 (chapters)
         │   "Chương Machine Learning" → Return chapter summaries
         │
         ├─ Section question? → Search Level 5 (sections)
         │   "Phần Neural Networks"    → Return section content
         │
         └─ Detailed question? → Search Level 6 (chunks)
             "Backpropagation là gì?"  → Return specific chunks
                                        → Auto-expand to parent if needed
```

**LangExtract Configuration:**
- Model: Gemini/OpenAI (configurable)
- Extraction schema: Book metadata, chapters, sections, entities, summaries
- Source grounding: Enabled (map extraction to text position)

### 7.3.2 Multi-Strategy Chunking Architecture

```python
# backend/app/services/chunker/strategies/

strategies/
├── __init__.py
├── base.py              # ChunkingStrategy ABC
├── hybrid.py            # HybridChunkingStrategy (default)
├── semantic.py          # SemanticChunkingStrategy
├── agentic.py           # AgenticChunkingStrategy
├── recursive.py         # RecursiveChunkingStrategy
└── factory.py           # StrategyFactory
```

**Strategy Interface:**
```python
from abc import ABC, abstractmethod
from typing import List
from app.models.chunk import Chunk

class ChunkingStrategy(ABC):
    """Base class for all chunking strategies."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Strategy identifier."""
        pass

    @abstractmethod
    def chunk(self, text: str, metadata: dict) -> List[Chunk]:
        """Split text into chunks with metadata."""
        pass

    @abstractmethod
    def get_config(self) -> dict:
        """Return strategy configuration."""
        pass

class StrategyFactory:
    """Factory for creating chunking strategies."""

    _strategies = {
        "hybrid": HybridChunkingStrategy,
        "semantic": SemanticChunkingStrategy,
        "agentic": AgenticChunkingStrategy,
        "recursive": RecursiveChunkingStrategy,
    }

    @classmethod
    def create(cls, strategy_name: str, **kwargs) -> ChunkingStrategy:
        if strategy_name not in cls._strategies:
            raise ValueError(f"Unknown strategy: {strategy_name}")
        return cls._strategies[strategy_name](**kwargs)
```

**Strategy Configuration:**
```python
# config/chunking.py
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
        "llm_provider": "openai",  # configurable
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

**API Usage:**
```python
# POST /api/v1/books/{book_id}/process
{
    "strategy": "hybrid",  # or "semantic", "agentic", "recursive"
    "options": {
        "chunk_size": 600,
        "overlap": 100,
        "llm_provider": "openai"  # only for agentic
    }
}
```

**Strategy Selection Guide:**
| Use Case | Recommended Strategy |
|----------|---------------------|
| Sách giáo khoa có cấu trúc rõ | **Hybrid** (default) |
| Documents không có headings | Semantic |
| Tài liệu quan trọng, cần chất lượng cao | Agentic |
| Batch processing nhanh | Recursive |
| A/B testing RAG quality | All strategies |

### 7.3.3 Re-chunking Strategy (Versioning)

Hệ thống sử dụng **Soft Delete + Versioning** để hỗ trợ re-chunk mà không mất data:

```
┌─────────────────────────────────────────────────────────────────┐
│                    Re-chunking Flow                              │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│  Step 1: Deactivate old chunks (không xóa)                       │
│  ─────────────────────────────────────────────────────────────  │
│  UPDATE chunks SET is_active = false WHERE section_id = ?        │
│  Qdrant: Giữ nguyên vectors cũ (filter by is_active khi search)  │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│  Step 2: Create new chunks với version + 1                       │
│  ─────────────────────────────────────────────────────────────  │
│  INSERT chunks với version = old_version + 1, is_active = true   │
│  Qdrant: Upsert vectors mới với is_active = true                 │
└─────────────────────────────────┬───────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│  Step 3: Verify & Cleanup (optional)                             │
│  ─────────────────────────────────────────────────────────────  │
│  • Verify new chunks searchable                                  │
│  • Optionally delete old versions after N days                   │
│  • Rollback: SET is_active = true cho version cũ nếu có lỗi      │
└─────────────────────────────────────────────────────────────────┘
```

**Re-chunk Scope Options:**

| Scope | Xóa/Deactivate | Use Case |
|-------|----------------|----------|
| Section | Chunks của 1 section | Sửa lỗi nhỏ |
| Chapter | Chunks của tất cả sections trong chapter | Cập nhật chapter |
| Book | Chunks + Sections + Chapters của book | Đổi strategy toàn bộ |
| Series | Toàn bộ books trong series | Hiếm khi cần |

**API Endpoint:**
```python
# POST /api/v1/rechunk
{
    "scope": "section",  # section, chapter, book, series
    "target_id": "uuid-here",
    "new_strategy": "semantic",
    "options": {
        "keep_old_versions": true,  # false = hard delete sau khi verify
        "cleanup_after_days": 30     # tự động xóa versions cũ sau N ngày
    }
}
```

**Lợi ích của Versioning:**
1. **Rollback**: Khôi phục version cũ nếu re-chunk thất bại
2. **A/B Testing**: So sánh RAG quality giữa các strategies
3. **No Downtime**: Search vẫn hoạt động trong khi re-chunk
4. **Audit Trail**: Lịch sử thay đổi chunks

### 7.4 Vector Database: Qdrant

**Lý do chọn Qdrant:**
- Production-ready, hiệu suất cao
- Hỗ trợ filtering metadata tốt
- REST API và gRPC
- Có thể chạy embedded (in-memory) hoặc standalone server
- Docker-friendly
- Free và open-source

**6 Collections Configuration:**
```python
collections = {
    "series_embeddings": {
        "vector_size": 1024,  # bge-m3
        "distance": "Cosine",
        "payload_schema": {
            "series_id": "keyword",
            "series_name": "text",
            "summary": "text"
        }
    },
    "grade_embeddings": {
        "vector_size": 1024,
        "distance": "Cosine",
        "payload_schema": {
            "grade_id": "keyword",
            "series_id": "keyword",
            "grade_number": "integer",
            "summary": "text"
        }
    },
    "book_embeddings": {
        "vector_size": 1024,
        "distance": "Cosine",
        "payload_schema": {
            "book_id": "keyword",
            "grade_id": "keyword",
            "series_id": "keyword",
            "book_type": "keyword",  # LT/TH/General
            "title": "text",
            "summary": "text"
        }
    },
    "chapter_embeddings": {
        "vector_size": 1024,
        "distance": "Cosine",
        "payload_schema": {
            "chapter_id": "keyword",
            "book_id": "keyword",
            "grade_id": "keyword",
            "series_id": "keyword",
            "chapter_number": "integer",
            "title": "text",
            "summary": "text"
        }
    },
    "section_embeddings": {
        "vector_size": 1024,
        "distance": "Cosine",
        "payload_schema": {
            "section_id": "keyword",
            "chapter_id": "keyword",
            "book_id": "keyword",
            "grade_id": "keyword",
            "series_id": "keyword",
            "title": "text",
            "content": "text"
        }
    },
    "chunk_embeddings": {
        "vector_size": 1024,
        "distance": "Cosine",
        "payload_schema": {
            "chunk_id": "keyword",
            "section_id": "keyword",
            "chapter_id": "keyword",
            "book_id": "keyword",
            "grade_id": "keyword",
            "series_id": "keyword",
            "chunk_index": "integer",
            "semantic_topic": "text",
            "entities": "keyword[]",
            "strategy_used": "keyword",  # hybrid, semantic, agentic, recursive
            "version": "integer",         # version number for re-chunking
            "is_active": "bool",          # soft delete flag (filter in search)
            "content": "text"
        }
    }
}
```

**Deployment options:**
| Mode | Use case |
|------|----------|
| In-memory | Development, testing |
| Docker container | Production, standalone |
| Qdrant Cloud | Managed service, scaling |

### 7.5 PostgreSQL Schema

```sql
-- Series (Bộ sách)
CREATE TABLE series (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(20) UNIQUE NOT NULL,  -- HTLT, SĐ, TTNT, VHNT
    name VARCHAR(255) NOT NULL,
    description TEXT,
    summary TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Grades (Khối lớp)
CREATE TABLE grades (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    series_id UUID REFERENCES series(id) ON DELETE CASCADE,
    grade_number INTEGER NOT NULL CHECK (grade_number BETWEEN 1 AND 12),
    summary TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(series_id, grade_number)
);

-- Books (Sách)
CREATE TABLE books (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    grade_id UUID REFERENCES grades(id) ON DELETE CASCADE,
    book_type VARCHAR(20) NOT NULL,  -- 'LT', 'TH', 'general'
    title VARCHAR(500),
    author VARCHAR(255),
    total_pages INTEGER,
    file_path VARCHAR(1000) NOT NULL,
    file_size BIGINT,
    summary TEXT,
    processing_status VARCHAR(50) DEFAULT 'pending',
    processed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(grade_id, book_type)
);

-- Chapters (Chương)
CREATE TABLE chapters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID REFERENCES books(id) ON DELETE CASCADE,
    chapter_number INTEGER NOT NULL,
    title VARCHAR(500),
    start_page INTEGER,
    end_page INTEGER,
    summary TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(book_id, chapter_number)
);

-- Sections (Mục/Phần)
CREATE TABLE sections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chapter_id UUID REFERENCES chapters(id) ON DELETE CASCADE,
    section_number INTEGER NOT NULL,
    title VARCHAR(500),
    content TEXT,
    start_page INTEGER,
    end_page INTEGER,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(chapter_id, section_number)
);

-- Chunks (Đoạn text) với Versioning support
CREATE TABLE chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    section_id UUID REFERENCES sections(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    token_count INTEGER,
    semantic_topic VARCHAR(255),
    strategy_used VARCHAR(50) NOT NULL DEFAULT 'hybrid',  -- hybrid, semantic, agentic, recursive
    version INTEGER NOT NULL DEFAULT 1,        -- version number cho re-chunking
    is_active BOOLEAN NOT NULL DEFAULT true,   -- soft delete flag
    position_start INTEGER,
    position_end INTEGER,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(section_id, chunk_index, version)   -- unique per version
);

-- Index cho active chunks (search performance)
CREATE INDEX idx_chunks_active ON chunks(section_id, is_active) WHERE is_active = true;

-- Entities (Key concepts/terms)
CREATE TABLE entities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    entity_type VARCHAR(50),  -- 'concept', 'term', 'person', 'formula'
    description TEXT,
    source_text TEXT,
    source_position INTEGER,
    chunk_id UUID REFERENCES chunks(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Processing Jobs (Tracking xử lý)
CREATE TABLE processing_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID REFERENCES books(id) ON DELETE CASCADE,
    job_type VARCHAR(50) NOT NULL,  -- 'extract', 'chunk', 'embed'
    status VARCHAR(50) DEFAULT 'pending',
    progress INTEGER DEFAULT 0,
    error_message TEXT,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX idx_grades_series ON grades(series_id);
CREATE INDEX idx_books_grade ON books(grade_id);
CREATE INDEX idx_books_status ON books(processing_status);
CREATE INDEX idx_chapters_book ON chapters(book_id);
CREATE INDEX idx_sections_chapter ON sections(chapter_id);
CREATE INDEX idx_chunks_section ON chunks(section_id);
CREATE INDEX idx_entities_chunk ON entities(chunk_id);
CREATE INDEX idx_entities_name ON entities(name);
CREATE INDEX idx_jobs_book ON processing_jobs(book_id);
CREATE INDEX idx_jobs_status ON processing_jobs(status);
```

### 7.6 Chunking Performance Comparison

| Phương pháp | Tốc độ xử lý | Tốc độ truy vấn | Độ chính xác RAG | Chi phí | Phù hợp |
|-------------|--------------|-----------------|------------------|---------|---------|
| **Fixed-size** | ~1000 chunks/s | <50ms | 60-70% | Thấp | Không khuyến nghị |
| **Recursive** | ~500 chunks/s | <50ms | 70-80% | Thấp | Documents đơn giản |
| **Semantic** | ~100 chunks/s | <100ms | 80-90% | Trung bình | Articles, papers |
| **Agentic** | ~5-10 chunks/s | <100ms | 90-95% | Cao (LLM calls) | Premium use cases |
| **Hybrid** ✅ | ~200 chunks/s | <100ms | 85-95% | Trung bình | **Sách giáo khoa** |

**Tại sao chọn Hybrid Chunking cho dự án này:**
1. **Cấu trúc sách rõ ràng**: Sách giáo khoa có headings, sections, lists → tận dụng structure-based
2. **Nội dung dài**: Một số sections dài cần semantic splitting → kết hợp semantic
3. **Cân bằng chi phí/chất lượng**: Không cần LLM calls như Agentic, nhưng tốt hơn Fixed-size
4. **Tối ưu cho RAG**: Chunks 300-800 tokens tối ưu cho context window của LLM

**Ước tính xử lý 60 sách:**
- Thời gian: 2-4 giờ
- Embeddings: ~35,000 vectors (open-source: miễn phí)
- Storage: ~500MB (Qdrant) + ~200MB (PostgreSQL)

### 7.7 Performance Considerations

1. **Batch processing**: Xử lý chunks theo batch khi embedding (batch_size: 32-64)
2. **Async processing**: Sử dụng background tasks cho PDF processing
3. **Caching**: Cache LLM responses cho các câu hỏi tương tự
4. **Lazy loading**: Không load toàn bộ embeddings vào memory
5. **Connection pooling**: PostgreSQL connection pool (min: 5, max: 20)
6. **Vector indexing**: HNSW index cho Qdrant collections

---

## 8. Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| PDF Processing Success Rate | > 95% | % PDFs được xử lý thành công |
| Search Relevance | > 80% | User feedback on search results |
| RAG Response Quality | > 80% | User satisfaction rating |
| Average Processing Time | < 5 min/100 pages | Time from upload to searchable |
| UI Response Time | < 2 seconds | Time for search/chat responses |
| System Uptime | > 99% | Availability monitoring |

---

## 9. Open Questions

1. **OCR Accuracy**: Cần test thực tế với các PDF scanned để đánh giá chất lượng OCR cho tiếng Việt. PaddleOCR có hoạt động tốt không?

2. **Embedding Model Performance**: Cần benchmark các embedding models với tiếng Việt để chọn model phù hợp nhất.

3. **Cost Estimation**: Chi phí sử dụng LLM APIs (OpenAI, Gemini, Claude) sẽ như thế nào với số lượng queries dự kiến?

4. **Storage Requirements**: Với 60 sách (~1.4GB PDFs), cần bao nhiêu storage cho vector database và metadata?

5. **Deployment Environment**: Sẽ deploy local hay cloud? Cần xác định để estimate infrastructure.

6. **Concurrent Users**: Hệ thống cần hỗ trợ bao nhiêu người dùng đồng thời?

7. **Data Backup**: Chiến lược backup cho vector database và uploaded files?

---

## 10. Milestones (Suggested Phases)

### Phase 1: Core Backend
- PDF processing (text extraction + OCR)
- Chunking service
- Embedding service
- Vector database setup
- Basic REST API

### Phase 2: RAG & Search
- Semantic search implementation
- RAG pipeline với LangChain/LlamaIndex
- Multi-LLM support
- Summarization feature

### Phase 3: Web UI
- Upload page
- Library management
- Search interface
- Chat interface
- Settings page

### Phase 4: Polish & Deploy
- Docker containerization
- Error handling & logging
- Performance optimization
- Documentation

---

*Document created: 2025-12-22*
*Last updated: 2025-12-23*
*Version: 2.2*

**Changelog v2.2:**
- Added Re-chunking Strategy with Versioning (Soft Delete + Version)
- Added `version` and `is_active` fields to chunks table
- Added `version` and `is_active` to Qdrant chunk_embeddings payload
- Added Re-chunk API endpoint `/api/v1/rechunk`
- Added Re-chunk scope options (Section, Chapter, Book, Series)
- Added partial index for active chunks performance

**Changelog v2.1:**
- Added Multi-Strategy Chunking support: Hybrid, Semantic, Agentic, Recursive
- Added Strategy Factory pattern và configuration
- Added `strategy_used` field to chunks table và Qdrant payload
- Added API endpoint parameter for strategy selection
- Added UI requirements for strategy selection
- Updated Functional Requirements (FR-01 to FR-74)

**Changelog v2.0:**
- Added 6-level hierarchy: Series → Grade → Book → Chapter → Section → Chunk
- Added Hybrid Chunking approach (Structure-based + Semantic)
- Added detailed PostgreSQL schema for 6-level structure
- Added Qdrant 6 collections configuration
- Added Chunking Performance Comparison section
