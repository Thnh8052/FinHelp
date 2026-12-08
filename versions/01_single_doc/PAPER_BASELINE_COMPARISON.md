# Đối Chiếu Chi Tiết Kết Quả Pha 2 Với Hai Bài Báo Gốc (FinanceBench & ChunkingPaper)

> **Ngày lập:** `2026-11-30` · **Phạm vi:** Nhánh 1 — Single-Doc Retrieval (Pha 2: `v0_paper_baselines` & `v1_docling_sliding L1/L2`)  
> **Nguồn số liệu bài báo gốc (đọc trực tiếp từ PDF):**
> 1. **Bài báo 1 — FinanceBench:** Pranab Islam et al. (2023), *FINANCEBENCH: A New Benchmark for Financial Question Answering*, `arXiv:2311.11944v1` (`docs/2311.11944v1.pdf`).
> 2. **Bài báo 2 — ChunkingPaper:** Antonio Jimeno Yepes et al. (2024), *Financial Report Chunking for Effective Retrieval Augmented Generation*, `arXiv:2402.05131v1` (`docs/2402.05131v1.pdf`).
>
> **Nguồn số liệu thực nghiệm Pha 2 (tái lập 100% qua `--mode replay`, sai lệch `0,00`):**
> - `versions/01_single_doc/v0_paper_baselines/results/metrics.json` (`BL1_fb_lc1024`, `BL2_cp_tok256`)
> - `versions/01_single_doc/v1_docling_sliding/results/metrics.json` (`L1_docraw_tok256_bgebase`, `L2_docraw_s1024_bgebase`)
> - `versions/03_probabilistic_audit/results/significance_report.md` (Bootstrap 95% CI & Exact Two-Sided Sign Test)

---

## 1. So Sánh Thiết Lập Thực Nghiệm: 2 Bài Báo Gốc vs Pha 2 Của Đồ Án

Để mọi con số đối chiếu đều minh bạch và có cơ sở khoa học khi đưa vào luận văn, bảng dưới đây chỉ rõ những điểm **giống nhau** và **khác biệt có chủ đích** giữa 2 bài báo gốc với các mốc đo Pha 2 của ta:

| Thành phần cấu hình | Bài báo 1: FinanceBench (`2311.11944v1`) | Bài báo 2: ChunkingPaper (`2402.05131v1`) | Pha 2 của ta: `v0 / BL1` & `v0 / BL2` | Pha 2 của ta: `v1 / L1` & `v1 / L2` |
| :--- | :--- | :--- | :--- | :--- |
| **Tập câu hỏi / PDF** | **150 câu** (50 domain, 50 novel, 50 metrics); Single Store từng file / Shared Store **360 file** | **141 câu / 80 PDF** FinanceBench *(tr. 8, bỏ 9 câu không tải được PDF)* | **Đủ 150 câu / 84 PDF** (`12.013` trang), đo cả `single` và `shared` (84 file) | **Đủ 150 câu / 84 PDF** (`12.013` trang), đo cả `single` và `shared` (84 file) |
| **Bộ đọc PDF (Parser)** | `PyMuPDFLoader` (LangChain, plain text theo trang) | Plain text PDF (cơ sở Base $n$) vs mô hình vision `Chipper` (Unstructured) | **PyMuPDF** (`fitz`) chạy mới hoàn toàn 84 PDF | **Docling raw** (Markdown có cấu trúc bảng `|---|`) |
| **Chiến lược Chunking** | `RecursiveCharacterTextSplitter` (1.024 ký tự, gối 30 ký tự, ngắt theo trang) | Cửa sổ cố định $n \in \{128, 256, 512\}$ token **`cl100k_base`**, 0 overlap *(tr. 6, 8)* | • `BL1`: Rec 1.024 ký tự / gối 30 theo trang<br>• `BL2`: Fixed 256 token `cl100k_base` toàn file, 0 overlap | • `L1`: Fixed 256 token `cl100k_base` toàn file<br>• `L2`: Sliding 1.024 / gối 128 token BGE-M3 toàn file |
| **Mô hình Embedding** | `OpenAI text-embedding-ada-002` (1.536d) *(Mục 4, tr. 6)* | `sentence-transformers/multi-qa-mpnet-base-dot-v1` (768d, Weaviate HNSW) *(fn. 8, tr. 5)* | **`BAAI/bge-base-en-v1.5`** (768d, exact cosine, open-source cục bộ) | **`BAAI/bge-base-en-v1.5`** (768d, giới hạn ngữ cảnh 512 token) |
| **Ngân sách lấy mẫu (`top-k`)** | `k = 4` (mặc định LangChain retriever) | **`k = 10`** *(Mục 3.2, tr. 6)* | Chấm đầy đủ **`k = 1, 4, 6, 10, 20`** & **`R@4096tok`** | Chấm đầy đủ **`k = 1, 4, 6, 10, 20`** & **`R@4096tok`** |
| **Thước đo công bố** | Chỉ công bố **E2E QA Accuracy** (Table 2, tr. 7), **không** công bố riêng Retrieval Recall | **Page Accuracy (top-10)** + max **ROUGE / BLEU** (Table 4, tr. 11) + E2E QA (Table 5) | **Thước đo kép:** `Paper Metric (std)` **song song** `Strict Metric (≥30% token)`, `compl@6`, `MRR@10`, `nDCG@6`, `ctxU50` | **Thước đo kép:** `Paper Metric (std)` **song song** `Strict Metric (≥30% token)`, `compl@6`, `MRR@10`, `nDCG@6`, `ctxU50` |

> **Lưu ý hiệu đính quan trọng khi trích dẫn `2402.05131v1.pdf`:**  
> Nhiều bài tổng hợp bên ngoài thường nhầm rằng *Jimeno Yepes et al. (2024)* dùng `text-embedding-ada-002` để nhúng vector. Khi kiểm tra trực tiếp PDF gốc (`2402.05131v1.pdf`, tr. 5 footnote 8 và tr. 8 mục 4), tác giả chỉ dùng bộ tách từ **`cl100k_base`** của `ada-002` để **đếm kích thước token** của tài liệu/chunk, còn **mô hình nhúng vector thực tế** là `sentence-transformers/multi-qa-mpnet-base-dot-v1` (768 chiều) kết hợp Weaviate HNSW.

---

## 2. Đối Chiếu Chi Tiết Với Bài Báo 1 — FinanceBench (`2311.11944v1.pdf`)

### 2.1 Số liệu gốc trong Table 2 của `2311.11944v1.pdf` (tr. 7, `n = 150`)

| Cấu hình mô hình (Table 2, `2311.11944v1`) | Đúng (Correct) | Sai (Incorrect) | Từ chối (Failed) | Vai trò tham chiếu |
| :--- | :---: | :---: | :---: | :--- |
| `GPT-4-Turbo` — Closed Book | 9% (14) | 3% (5) | 88% (126) | Cận dưới không có tài liệu |
| `Llama2` — Shared Vector Store (360 file) | **19%** (29) | 70% (104) | 11% (17) | RAG kho chung (open-source LLM) |
| `GPT-4-Turbo` — Shared Vector Store (360 file) | **19%** (29) | 13% (20) | **68%** (101) | **RAG kho chung (81% thất bại)** |
| `Llama2` — Single Vector Store (1 file/câu) | **41%** (62) | 54% (81) | 5% (7) | RAG kho đơn (open-source LLM) |
| `GPT-4-Turbo` — Single Vector Store (1 file/câu) | **50%** (75) | 11% (17) | **39%** (58) | **RAG kho đơn (mốc baseline chính)** |
| `Claude2` — Long Context (100k tok) | 76% (114) | 21% (32) | 3% (4) | Đưa cả file vào prompt |
| `GPT-4-Turbo` — Long Context (128k tok) | 79% (118) | 17% (26) | 4% (6) | Đưa cả file vào prompt |
| `GPT-4-Turbo` — Oracle *(cấp sẵn trang bằng chứng)* | **85%** (128) | 15% (22) | 0% (0) | **Cận trên khi Retrieval hoàn hảo** |

### 2.2 Tầng Retrieval Pha 2 (`v0 / BL1`) giải mã trực tiếp Table 2 của FinanceBench

| Chỉ số đo trên `v0 / BL1` (`PyMuPDF + Rec 1024c/30c + bge-base`, 47.607 chunks) | **`single` store** (1 PDF) | **`shared` store** (84 PDF) | Độ suy giảm `single → shared` |
| :--- | :---: | :---: | :---: |
| **Paper Metric `std R@1`** | 32,00% | 17,33% | -14,67 pp |
| **Paper Metric `std R@4`** *(đúng `k=4` của bài báo)* | **54,67%** | **35,33%** | **-19,34 pp** |
| **Paper Metric `std R@6`** | 62,00% | 40,00% | -22,00 pp |
| **Paper Metric `std R@10`** | 74,00% | 47,33% | -26,67 pp |
| **Paper Metric `std R@4096tok`** | 82,00% | 59,33% | -22,67 pp |
| **Strict Metric `strict R@6`** | 62,00% | 39,33% | -22,67 pp |
| **Strict Metric `compl@6`** *(đủ mọi trang bằng chứng)* | **48,67%** | **30,00%** | **-18,67 pp** |
| **Strict Metric `compl@6_multi`** *(35 câu đa trang)* | **17,14%** | **5,71%** | -11,43 pp |
| **`MRR@10` / `nDCG@6`** | 0,4311 / 0,4316 | 0,2539 / 0,2594 | -0,1772 / -0,1722 |
| **Độ phủ nội dung `ctx_union_50`** | 51,33% | 25,33% | -26,00 pp |
| **Ngân sách ngữ cảnh `ctx_tok@4` / `ctx_tok@6`** | 871 / 1.317 tok | 862 / 1.292 tok | — |

**Nhận xét đối chiếu với `2311.11944v1.pdf`:**
1. **Giải thích trực tiếp trần 50% của `GPT-4-Turbo (Single Store)`:** Dù khi có đủ trang bằng chứng (`Oracle`), GPT-4-Turbo đạt **85%**, nhưng trong chế độ `Single Vector Store`, truy hồi ngây thơ `BL1` ở `k=4` chỉ chạm đúng trang bằng chứng ở **54,67%** câu hỏi (`compl@6 = 48,67%`, `ctx_union_50 = 51,33%`, và riêng 35 câu đa trang chỉ phủ đủ **17,14%**). Như vậy, **39% ca từ chối** của GPT-4-Turbo trong Table 2 xuất phát trực tiếp từ việc bộ truy hồi lấy thiếu bằng chứng ngay trong 1 báo cáo duy nhất.
2. **Giải thích cú sụt thảm xuống 19% ở `Shared Store`:** Mới mở rộng từ 1 PDF sang **84 PDF** (`shared` store), `std R@4` của `BL1` đã rơi thẳng từ **54,67% → 35,33%** và `ctx_union_50` tụt một nửa xuống **25,33%** (trong khi bài báo index tới 360 PDF nên độ nhiễu còn lớn hơn nữa, đẩy tỷ lệ từ chối của GPT-4-Turbo lên 68% và độ chính xác xuống 19%).

---

## 3. Đối Chiếu Chi Tiết Với Bài Báo 2 — ChunkingPaper (`2402.05131v1.pdf`)

### 3.1 Số liệu gốc trong Table 3, Table 4 & Table 5 của `2402.05131v1.pdf` (tr. 9 & 11, 80 PDF / 141 câu, `k = 10`)

| Chiến lược trong `2402.05131v1.pdf` | Total Chunks *(80 PDF)* | TB chunks/PDF *(std)* | **Page Accuracy (`top-10`)** | Max ROUGE | Max BLEU | No Answer (%) | GPT-4 Acc (%) | Manual QA Acc (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Base 128` | 64.058 | 800,7 (484,1) | 72,34% | 0,383 | 0,181 | 35,46% | 29,08% | 35,46% |
| **`Base 256`** *(mốc đối chiếu `BL2`)* | **32.051** | **400,6 (242,0)** | **73,05%** | **0,433** | **0,231** | 25,53% | 32,62% | **36,88%** |
| `Base 512` | 16.046 | 200,6 (121,0) | 68,09% | 0,455 | 0,250 | 24,82% | 41,84% | **48,23%** |
| `Base Aggregation` *(gộp 128+256+512)* | 112.155 | — | 83,69% | 0,536 | 0,277 | *(vượt limit)* | — | — |
| `Keywords Chipper` *(element-based)* | 20.843 | 260,6 (145,8) | 46,10% | 0,444 | 0,315 | 22,70% | 43,97% | **53,19%** |
| `Summary Chipper` *(element-based)* | 20.843 | 260,6 (145,8) | 62,41% | 0,473 | 0,350 | 17,73% | 43,97% | 51,77% |
| `Prefix & Table Desc Chipper` *(element-based)* | 20.843 | 260,6 (145,8) | 67,38% | **0,514** | **0,400** | 20,57% | 41,13% | **53,19%** |
| `Chipper Aggregation` *(gộp 3 biến thể)* | 62.529 | — | **84,40%** | **0,568** | **0,452** | *(vượt limit)* | — | — |

### 3.2 Đối chiếu thẳng với kết quả Pha 2 (`BL2`, `L1`, `L2` — đủ 84 PDF / 150 câu, `single` store)

| Mốc đo Pha 2 | Chunks *(Vắt trang)* | `std R@4` | `std R@6` | **`std R@10`** *(so Page Acc bài báo)* | `std R@4k` | **`strict R@6`** | **`compl@6`** | `MRR@10` | **`ctxU50`** | `Clipped@6` | `ctx_tok@6` / `@10` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`v0 / BL2`** PyMuPDF + Fixed 256tok | 38.082 *(11.544)* | 51,33% | 60,67% | **70,67%** *(vs 73,05%: `-2,38 pp`)* | 78,00% | **54,00%** | **46,00%** | 0,3604 | **44,00%** | **10** | 1.416 / 2.363 |
| **`v1 / L1`** Docling raw + Fixed 256tok | 41.307 *(11.408)* | 50,00% | 63,33% | **76,00%** *(vs 73,05%: `+2,95 pp`)* | 80,67% | **57,33%** | **47,33%** | 0,3565 | **31,33%** | **9** | 1.580 / 2.627 |
| **`v1 / L2`** Docling raw + Sliding 1024/128 | 11.783 *(10.524)* | 52,00% | 61,33% | **72,67%** *(vs Base 512: `+4,58 pp`)* | 52,00% | **49,33%** | **38,67%** | 0,2962 | **74,67%** | **18** | 6.071 / 10.010 |

*(Số liệu bổ sung trên `shared` store 84 PDF: `BL2` đạt `std R@10 = 46,00% / strict R@6 = 33,33% / ctxU50 = 21,33%`; `L1` đạt `std R@10 = 45,33% / strict R@6 = 30,00% / ctxU50 = 14,67%`; `L2` đạt `std R@10 = 44,67% / strict R@6 = 23,33% / ctxU50 = 35,33%`.)*

### 3.3 Giải thích độ lệch `-2,38 pp` và chứng minh cùng 1 quy luật khoa học với `2402.05131v1.pdf`

1. **Tái lập sát mốc `Base 256` (`70,67%` vs `73,05%`, chênh `-2,38 pp`):**
   Ba nguyên nhân khách quan đã kiểm chứng từ PDF gốc:
   - **Kích thước tập đo:** Ta chạy trọn vẹn **150 câu / 84 PDF** thay vì tập con **141 câu / 80 PDF** của bài báo (tr. 8).
   - **Mô hình Embedding:** Bài báo dùng `multi-qa-mpnet-base-dot-v1` (huấn luyện trên 256M cặp Q&A, Weaviate HNSW, tr. 5 fn. 8), còn ta chuẩn hóa về `BAAI/bge-base-en-v1.5` (exact cosine) để so công bằng xuyên suốt `BL1 → BL2 → L1 → L2`.
   - **Mật độ chunk:** PyMuPDF trên 84 PDF tạo trung bình `453` chunk/file (38.082 / 84) so với `401` chunk/file (32.051 / 80) trong Table 3 của bài báo.
2. **Tái lập chính xác "Nghịch lý Page Accuracy vs Chất lượng ngữ cảnh" của `2402.05131v1.pdf`:**
   - Trong Table 4 & 5 của `2402.05131v1.pdf`, `Base 256` có `Page Accuracy` cao nhất nhóm cơ bản (**73,05%** > `Base 512` 68,09% > `Chipper` 67,38%), nhưng `ROUGE/BLEU` và `Manual Q&A` lại **thua xa** (`36,88%` vs `48,23%` của `Base 512` và `53,19%` của `Chipper`). Tác giả kết luận: *cắt cứng theo kích thước nhỏ khiến chunk trúng số trang nhưng cắt vụn ngữ cảnh bảng/đoạn văn.*
   - Pha 2 của ta **chứng minh cùng quy luật đó ở bước `BL2 → L1` và ghi nhận giới hạn trộn biến ở bước `L1 → L2`**:
     - Đổi PyMuPDF sang Docling Markdown ở mức 256 token (`BL2 → L1`): `std R@10` tăng `70,67% → 76,00%`, nhưng `ctx_union_50` lại **giảm mạnh `-12,67 pp` (`44,00% → 31,33%`, Sign Test `p = 0,0013 **`)** vì ký tự bảng Markdown ngốn token khiến cửa sổ 256 token chém đứt bảng tài chính.
     - **Lưu ý chặt chẽ về phương pháp luận tại bước `L1 → L2`:** Khi chuyển lên Sliding 1024/128 nhưng vẫn giữ `bge-base-en-v1.5` (`L2`), độ phủ ngữ cảnh `ctx_union_50` tăng mạnh (`+43,33 pp` lên `74,67%`) do mỗi chunk Top-6 chứa nhiều thông tin hơn, **nhưng** mức giảm `-8,00 pp` ở `strict R@6` (`57,33% → 49,33%`) **không thể quy kết thuần túy cho cách chia đoạn 1024**, vì `bge-base-en-v1.5` chỉ đọc tối đa **512 token** (mỗi chunk 1024 token chỉ được nhúng nửa đầu, nửa sau bị cắt cụt).
     - **Thiết kế 2×2 tách biến sạch ở Pha 4:** Bổ sung thêm cấu hình **`L1b` (`Docling raw + Fixed 256 tok + BGE-M3`)** để hoàn thiện ma trận `{Fixed 256, Sliding 1024/128} × {bge-base, BGE-M3}`:
       - `L1 → L1b`: đo **thuần túy năng lực Embedder (`bge-base → BGE-M3`)** khi cả 2 đọc trọn 256 token (0 cắt cụt).
       - `L1b → L3`: đo **thuần túy tác động cách chia đoạn (`256 → Sliding 1024/128`)** trên cùng mô hình đọc đủ ngữ cảnh dài `BGE-M3` (0 cắt cụt).
       - `L2` giữ vai trò **chẩn đoán bẫy cắt cụt 512 token** khi ghép chunk dài với encoder ngắn.
3. **Điểm vượt trội về phương pháp đánh giá của đồ án so với `2402.05131v1.pdf`:**
   - `2402.05131v1.pdf` chỉ dùng luật khớp trang lỏng (`std`), chưa bóc tách được **dương tính giả do vắt trang (`boundary-clipped hits`)**.
   - Khi áp **`Strict Metric (≥30% token của trang trong chunk)`**, ta định lượng được chính xác: `BL2` có **10 câu** trúng giả vắt trang (`strict R@6` rơi `-6,67 pp` từ `60,67% → 54,00%`), `L1` có **9 câu**, và `L2` (89,3% chunk vắt trang) có tới **18 câu** trúng giả (`strict R@6` rơi `-12,00 pp` từ `61,33% → 49,33%`).
   - Sau khi tách sạch biến bằng cặp `L1b → L3` trên `BGE-M3`, bước `L3 → v2/R0` tiếp tục cô lập **chunking theo cấu trúc khóa biên trang `st1024`** *(cùng triết lý element-based với `Chipper` của `2402.05131v1.pdf` nhưng không bị vắt trang và không phải nhân 3 chỉ mục 62.529 chunk như `Chipper Aggregation`)*, rồi kết hợp **DeepSeek Sub-Queries + Qwen3-Reranker (`v2`)** và **Chandra OCR (`v3`)**.

---

## 4. Bối Cảnh Mở Rộng Từ Các Bài Báo Mới Hơn (2025–2026) Trong `docs/`

Để đặt Pha 2 vào đúng mặt bằng nghiên cứu hiện tại (và làm mốc so sánh cho Pha 4 sắp tới), hai bài báo gần nhất trong `docs/` đo trực tiếp Retrieval trên FinanceBench cho thấy:

- **`docs/kobeissi26a.pdf`** *(Kobeissi & Langlais, PMLR 318 — Canadian AI 2026, Table 1, tr. 3)*: Chạy đúng 150 câu FinanceBench, chunk 1024/128, `BGE-M3`, đo `PageRec@5`:
  - Shared Index (`k=5`): `BM25 = 7%`, `Dense (BGE-M3) = 34%`, `Hybrid (BM25+BGE-M3) = 23%`, `Dense + Multi-HyDE + Reranker = 46%`, `Learned Page Scorer (fine-tune 5-fold) = 55%`.
  - Oracle-Doc (= Single Store, `k=5`): **`60%`** — khớp trực tiếp với ngưỡng baseline `single` store Pha 2 của ta (`std R@4 = 50,0%–54,7%`, `std R@6 = 60,7%–63,3%`).
- **`docs/2025.findings-acl.855.pdf`** *(HiREC — ACL 2025 Findings, Table 6 & Appendix C.1)*: Dùng đúng `RecursiveCharacterTextSplitter(1024, overlap=30)` như `BL1` trên kho chung mở rộng LOFin: `Dense = 26,11%`, `HiREC = 40,00%` (tương thích với `BL1 Shared Store` `std R@4 = 35,33% / compl@6 = 30,00%` trên 84 PDF thuần FB150).

---

<!-- AUTO:section5 -->
## 5. Các bản cải tiến của đồ án so với đỉnh của các bài báo

> *Mục này do `versions/build_reports.py` sinh từ `results/metrics.json`.* Mốc bài báo: `Base 256 = 73,05 %`, `Chipper = 67,38 %`, `Chipper Agg = 84,40 %` (Page Accuracy @10, 2402.05131), `Kobeissi Oracle-Doc = 60 %` (PageRec@5). Kho đoạn Chandra được parse ở commit `9bab31e`.

| Mốc | Chunks | `std R@6` | `std R@10` | `strict R@6` | `compl@6` | `MRR@10` | `ctxU50` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v1 / L1b: Docling thô + 256 token + BGE-M3 | 41,307 | 58.67% | 70.00% | 54.67% | 43.33% | 0.3269 | 33.33% |
| v1 / L3: Docling thô + trượt 1024/128 + BGE-M3 | 11,783 | 66.00% | 76.67% | 58.00% | 49.33% | 0.3661 | 74.00% |
| v2 / R0: Docling đã sửa + st1024 + BGE-M3 (dense) | 16,157 | 62.00% | 72.67% | 62.00% | 50.67% | 0.4133 | 71.33% |
| v2 / R1: + Qwen3 reranker (thứ tự thuần) | 16,157 | 80.00% | 84.00% | 80.00% | 74.00% | 0.5849 | 86.00% |
| v2 / R1f: + Qwen3 reranker (trộn RRF) | 16,157 | 74.00% | 82.00% | 74.00% | 63.33% | 0.5236 | 80.67% |
| v2 / R2: + câu hỏi con DeepSeek (RRF 2:1) | 16,157 | 86.00% | 91.33% | 86.00% | 73.33% | 0.5734 | 87.33% |
| v2 / R3: câu hỏi con + Qwen3 (thứ tự thuần) | 16,157 | 90.00% | 94.67% | 90.00% | 86.67% | 0.6810 | 96.67% |
| v2 / R3f: câu hỏi con + Qwen3 (trộn RRF) | 16,157 | 92.00% | 95.33% | 92.00% | 87.33% | 0.6616 | 96.00% |
| v3 / R0: kho Chandra + st1024 (dense) | 16,201 | 61.33% | 72.00% | 61.33% | 50.00% | 0.4178 | 71.33% |
| v3 / R1f: + Qwen3 reranker (trộn RRF) | 16,201 | 73.33% | 82.00% | 73.33% | 62.67% | 0.5261 | 80.00% |
| v3 / R2: + câu hỏi con DeepSeek | 16,201 | 85.33% | 91.33% | 85.33% | 72.67% | 0.5687 | 87.33% |
| **v3 / R3f (BẢN CUỐI): Chandra + câu hỏi con + Qwen3** | 16,201 | 91.33% | 95.33% | 91.33% | 86.67% | 0.6620 | 95.33% |
<!-- /AUTO:section5 -->
