# Giới Thiệu Bộ Dữ Liệu Đánh Giá (Tài Liệu PDF & Bộ Câu Hỏi)

> **Tạo tự động ngày:** `2026-11-30T14:20:46+07:00` · **Backend commit:** `9bab31e`  
> **Nguồn sinh số liệu:** `python versions/00_dataset_profile/profile_datasets.py` (0 GPU, 0 API — quét trực tiếp 134 tệp PDF gốc bằng PyMuPDF và 2 tệp câu hỏi chuẩn duy nhất sau khi đã loại bỏ toàn bộ bản Gold v1/v2 cũ).

---

## 1. Tổng Quan Hai Bộ Dữ Liệu Chính

Hệ thống FinHelp (FinAnalyst-AI) được đánh giá định lượng trên **2 bộ dữ liệu chuẩn tách biệt**, phục vụ đúng 2 luồng vận hành lõi của kiến trúc RAG (**luồng một tài liệu** và **luồng nhiều tài liệu có Planner**), với tổng quy mô **`134` báo cáo tài chính PDF (`19,702` trang, `234.34` MB)** và **`350` câu hỏi chuẩn** (`26,254` chunk `st1024` sau bản parsing cuối `Chandra`).

| Tiêu chí | Bộ 1: FinanceBench 150 (Nhánh 1 tài liệu) | Bộ 2: Gold v2 200 (Nhánh nhiều tài liệu) | Tổng cộng |
|---|---:|---:|---:|
| **Kho tài liệu PDF** | **84 PDF** (`eval_84`, 32 công ty) | **50 PDF** (`heldout_50`, 35 công ty) | **134 PDF** |
| **Tổng số trang PDF** | 12,013 trang (TB 143.0, trung vị 128, tối đa 549) | 7,689 trang (TB 153.8, trung vị 142, tối đa 516) | **19,702 trang** |
| **Dung lượng kho PDF** | 157.86 MB | 76.48 MB | **234.34 MB** |
| **Số chunk `st1024` (Docling / Chandra)** | 16,157 / **16,201** (trung vị 727 tok) | 10,048 / **10,053** (trung vị 741 tok) | **26,254 chunks** |
| **Tổng số câu hỏi** | **150 câu** | **200 câu** (140 dev / 60 test) | **350 câu** |
| **Câu có bằng chứng chấm Retrieval** | 150 câu (115 đơn trang, 35 đa trang) | 187 câu (129 dev / 58 test) | **337 câu** |
| **Câu hành vi từ chối / ngoài phạm vi** | 0 | **13 câu** (11 dev / 2 test) | **13 câu** |
| **Tổng số mục bằng chứng (`evidence`)** | 189 mục | 780 mục (641 bằng chứng chính) | **969 mục** |
| **Độ dài TB câu hỏi / đáp án** | 27.0 từ / 12.7 từ | 25.1 từ / 36.8 từ | — |

---

## 2. Chi Tiết Bộ 1: FinanceBench 150 (`eval_84` — Nhánh Một Tài Liệu)

- **Nguồn gốc:** Bộ chuẩn mở công khai của bài báo *FinanceBench: A New Benchmark for Financial Question Answering (Islam et al., 2023)* (`financebench_open_source.jsonl`).
- **Vai trò trong đồ án:** Làm thước đo chuẩn quốc tế để so sánh trực tiếp hệ thống với các baseline bài báo (*FinanceBench baseline* và *ChunkingPaper baseline*), đồng thời đo mức cải tiến từng thành phần ở bài toán tìm kiếm trong phạm vi 1 báo cáo (parser, chunking, embedding, reranker, sub-query).
- **Phân bố loại báo cáo (`84` PDF):** 10-K / Annual Report: **64**, 10-Q: **8**, 8-K: **6**, Earnings Release: **6**.
- **Khoảng thời gian báo cáo:** năm tài chính `2015` – `2024`.
- **Phân bố 3 nhóm câu hỏi (`150` câu):** `metrics-generated`: **50**, `domain-relevant`: **50**, `novel-generated`: **50**.
- **Độ khó theo số trang bằng chứng:** **115 câu** nằm trên 1 trang và **35 câu** đòi hỏi gom dữ kiện từ $\ge 2$ trang khác nhau (lý do bắt buộc phải chấm `compl@6` bên cạnh `R@6`).

---

## 3. Chi Tiết Bộ 2: Gold v2 200 (`heldout_50` — Nhánh Nhiều Tài Liệu)

- **Nguồn gốc & quy trình rà soát:** Bộ câu hỏi nhiều tài liệu tự xây dựng trên **50 báo cáo SEC độc lập** (không trùng với 84 file của FinanceBench), đã qua rà soát từng câu từ v1 lên v2 (sửa triệt để lỗi sự thật, công thức CFA, nhãn trang và viết lại 49 câu hướng vào thuyết minh/MD&A thay vì chỉ bảng báo cáo chính).
- **Cách chia Dev / Test theo công ty (0 rò rỉ tài liệu đáp án):** Toàn bộ báo cáo của cùng một doanh nghiệp chỉ nằm ở một phía (`split_manifest.json` — `unit: company`), loại bỏ tình trạng rò rỉ công ty ở bản chia theo câu cũ:
  - **Tập phát triển (`dev`):** **140 câu** (129 có bằng chứng, 11 hành vi không có dữ liệu/ngoài phạm vi), gồm **26 công ty** / **34 tài liệu bắt buộc**.
  - **Tập kiểm tra (`test`):** **60 câu** (58 có bằng chứng, 2 hành vi không có dữ liệu/ngoài phạm vi), gồm **9 công ty** / **16 tài liệu bắt buộc** (`ACTIVISIONBLIZZARD, AES, AMERICANWATERWORKS, BOEING, CORNING, LOCKHEEDMARTIN, MCDONALDS, MGMRESORTS, PG_E`).
- **Phân bố loại báo cáo (`50` PDF):** 10-K / Annual Report: **37**, 10-Q: **6**, Earnings Release: **4**, 8-K: **3** (năm `2015` – `2024`).
- **Kích thước không gian làm việc (`workspace`):** từ **2 đến 9 tài liệu** mỗi câu hỏi (trung bình **6.17** tài liệu/câu).
- **Phân loại bằng chứng (`780` mục):** `text`: **213**, `table`: **558**, `technical_disclosure`: **9**.

### 3.1 Phân bố theo hành vi mong đợi (`behavior`)

| Hành vi | Dev | Test | Tổng |
|---|---:|---:|---:|
| `answer` | 113 | 53 | **166** |
| `answer_all` | 6 | 0 | **6** |
| `answer_latest` | 6 | 3 | **9** |
| `clarify_or_answer_all` | 4 | 2 | **6** |
| `flag_out_of_scope` | 6 | 1 | **7** |
| `not_available` | 5 | 1 | **6** |

### 3.2 Phân bố theo hình dạng câu hỏi (`structure`)

| Hình dạng câu hỏi | Dev | Test | Tổng |
|---|---:|---:|---:|
| `cross_company` | 63 | 15 | **78** |
| `cross_company_evolution` | 2 | 0 | **2** |
| `cross_company_multi_year` | 2 | 2 | **4** |
| `cross_year` | 32 | 28 | **60** |
| `full_cross` | 7 | 2 | **9** |
| `out_of_scope` | 11 | 2 | **13** |
| `single_doc` | 6 | 6 | **12** |
| `underspecified` | 11 | 5 | **16** |
| `workspace_all` | 6 | 0 | **6** |

### 3.3 Phân bố theo số lượng tài liệu bắt buộc (`required_docs`)

| Số tài liệu bắt buộc | Dev | Test | Tổng |
|---|---:|---:|---:|
| 0 tài liệu | 11 | 2 | **13** |
| 1 tài liệu | 13 | 9 | **22** |
| 2 tài liệu | 84 | 42 | **126** |
| 3 tài liệu | 28 | 7 | **35** |
| 4 tài liệu | 4 | 0 | **4** |

### 3.4 Lưu ý minh bạch về giới hạn dữ liệu (cần nêu rõ trong báo cáo)

1. **Lệch phân bố giữa `dev` và `test`:** Do chia cứng theo công ty (9 công ty phía `test`), tỷ lệ câu `cross_year` ở `test` cao hơn `dev` trong khi nhóm `workspace_all` / `answer_all` chỉ nằm ở `dev`. Vì vậy mọi bảng kết quả Multi-Doc đều báo cáo tách biệt cả 3 cột `All / Dev / Test`.
2. **Lịch sử tinh chỉnh tham số:** Tập `test` hiện tại chia theo công ty với 0 tài liệu đáp án trùng `dev`, nhưng một số siêu tham số chung của kiến trúc (như kích thước chunk `st1024`) đã được chọn khi các báo cáo này còn nằm trong bộ nghiên cứu v1 — điều này được ghi nhận trung thực như một giới hạn thiết kế.
3. **Ngôn ngữ & phạm vi:** Cả 2 bộ đo chuẩn đều dùng báo cáo SEC và câu hỏi tiếng Anh. Các câu hành vi hệ thống mở rộng thêm sẽ được bổ sung ở bước sau.

---

## 4. Dấu Vân Tay Toàn Vẹn Dữ Liệu (`SHA-256`)

| Thành phần | Quy mô | SHA-256 (16 ký tự đầu) |
|---|---|---|
| `eval_84` PDFs | 84 PDF (12,013 trang) | `85d59bcb3d63f41d` |
| `heldout_50` PDFs | 50 PDF (7,689 trang) | `69496272b88c0466` |
| `financebench_open_source.jsonl` | 150 câu | `a5a2aa673e573e55` |
| `multidoc_gold_200_v2_company_split.jsonl` | 200 câu | `01e22dc22d37c5f4` |
| `split_manifest.json` | 140 dev / 60 test | `7f57767f7089319b` |
| `catalog_vlm3.jsonl` | 50 tài liệu | `9a2cd312e9646c4c` |
