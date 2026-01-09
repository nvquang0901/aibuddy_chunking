# Cây bước chunking E2E (ngắn gọn)
```
Pipeline tổng (main.py)
├─ B1: PDF -> TXT có heading
│  └─ Docling trích text + ảnh, CLIP gắn nhãn ảnh, chèn "## Heading:"
├─ B2: TXT -> JSON thô
│  └─ Cắt theo heading, tạo metadata cơ bản
├─ B3: Chunk nhỏ + overlap
│  └─ Chia theo ý nghĩa/token, giữ heading chính/phụ, thêm reference
├─ B4: Gộp bài học
│  └─ Gom theo subject/lớp/loại, sắp xếp, thêm global_order
└─ (Tùy chọn) Upload Qdrant
   └─ Embed dense+sparse và upsert batch
```
