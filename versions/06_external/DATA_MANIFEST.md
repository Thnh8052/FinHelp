# Dữ liệu cho final_eval.md (chuẩn bị 09/12)

Dữ liệu nằm trong `versions/_data/external/` (git bỏ qua). Code và test nằm ở thư mục này.

## Giai đoạn A: FinanceBench 150 + Gold v2 200 (đã có sẵn)

- Commit cần đo: `12e872f` (origin/main ngày 09/12). Thư mục làm việc đang ở nhánh `docs/readme-results` (`abe4b49`), có backend cũ hơn 4 file, nên phải chạy từ một worktree tại `12e872f`.
- Mẫu đo ổn định câu trả lời và chấm tay: 30 câu FinanceBench + 30 câu Gold v2 test. Đây là cùng mẫu đã dùng cho độ ổn định retrieval (seed 20261130), danh sách ở `phase_a/sample.json`.

## Giai đoạn B: T2-RAGBench (`G4KMU/t2-ragbench`, CC-BY-4.0, arXiv 2506.12071)

| File | Số câu | sha256 |
|---|---|---|
| `t2ragbench/FinQA_test.jsonl` | 1.147 | c2a7e3e3…a95f |
| `t2ragbench/TAT-DQA_test.jsonl` | 1.144 | eb5e2537…115b |
| `t2ragbench/sample.json` | 150 + 150 | ec9fcdf9…65ec |

- Luật chọn mẫu (`t2_sample.py`, có test ở `test_t2_sample.py`): seed 20261209, chỉ lấy câu có đáp án là số, mỗi trang ngữ cảnh (`context_id`) tối đa một câu. Kết quả gồm 72 công ty ở FinQA và 82 công ty ở TAT-DQA. Đây là **mẫu B-độc lập**, chỉ chạy B1 để so với bài báo.
- Mẫu **B-thang** `sample_ladder.json` (hàm `pick_reports` trong `t2_sample.py`, có test): 20 báo cáo mỗi bộ (báo cáo có từ 8 câu số trở lên), mỗi báo cáo tối đa 10 câu, mỗi trang tối đa 3 câu, seed 20261209. Kết quả: FinQA 148 câu, TAT-DQA 166 câu, trên 119 trang đúng. Ngày 09/12 bỏ 2 báo cáo TAT-DQA sau khi chọn (`DROPPED` + `drop_reports`, có test): Woolworths-Limited và tata-consultancy-services-ltd (annual report nhiều hình, máy không tải được) → **TAT-DQA 154 câu, tổng 302 câu, 38 báo cáo**. `sample.json` (B-độc lập) không đổi.
  - Danh sách 40 báo cáo ở `ladder_reports.tsv`.
  - PDF đầy đủ để ở `reports/<bộ>/<công ty>_<năm>.pdf`; nguồn ghi trong `reports/sources.tsv`.
  - `t2_check.py` kiểm từng PDF: văn bản trang đúng của từng câu có nằm trong PDF không, ở trang nào. Kết quả ghi `reports/check.tsv`.
  - TAT-DQA không có số trang: trang được tìm bằng cách khớp văn bản.
- 16 trang FinQA tải dở ngày 09/12 đã xóa.
- 89/150 đáp án FinQA nhỏ hơn 1 (phần trăm viết dạng thập phân). Vì vậy bộ chấm phải dùng luật "Number Match" của bài báo: lấy giá trị tuyệt đối, bỏ qua lũy thừa của 10, sai số tương đối 1e-2.
- Số của bài báo khi đưa sẵn trang đúng (Table 3): Llama 3.3-70B đạt FinQA 76,2 và TAT-DQA 69,2; QwQ-32B đạt 72,4 và 71,1.

## Giai đoạn C: FinDER (`Linq-AI-Research/FinDER`, CC-BY-NC-4.0, arXiv 2504.15800)

| File | Nội dung | sha256 |
|---|---|---|
| `finder/train.parquet` | 5.703 câu | 213395be…67f1 |
| `finder/10-k.zip` | 497 báo cáo HTML | 4e1bff2b…36aa0 |
| `finder/sample.csv` | 398 câu, 31 công ty | d4b2c06e…04ea |
| `finder/pdf/<MÃ>/<MÃ>.pdf` | 31 PDF chính thức, 4.540 trang | xem `finder/pdf_manifest.csv` |

- Câu được gán cho công ty bằng cách tìm các đoạn `references` trong file HTML (`finder_prep/map_finder.py`). Câu chỉ được giữ khi mọi đoạn `references` có trong lớp chữ của PDF (`finder_prep/keep.py`).
- PDF loại, kèm lý do, nằm trong `finder/pdf_excluded/README.txt`: LIN và POOL hỏng lớp chữ; NVDA, CSCO, DXCM, CPB và LUV có nhiều ảnh; bản báo cáo thường niên của JBHT được thay bằng bản 10-K thường.
- Trang có hình mà pipeline không đọc: khoảng 109/4.540 trang (2,4 %, tính từ PDF, chưa chạy Docling; biểu đồ cột vector chưa được đếm). Có 13 câu có `references` trên những trang này, nhưng chỉ XEL `a2ca02f5` có một phần `references` nằm trong vùng hình (`finder_prep/visual_pages.py`).
- Chưa làm (tốn tiền, cần hỏi trước): bản viết lại đầy đủ của câu hỏi cho bước 6, parse và nhúng PDF (cần GPU từ xa).

## Giai đoạn D: Multi-Doc-2025 (`Anonymous-Team-HC-RAG/Multi-doc-2025`, CC-BY-4.0, arXiv 2608.12335)

- Tải ngày 09/12 ở commit `06387eff2b66def7a391f0bec8820b461339dd46` vào `versions/_data/external/multidoc2025/`:
  - `train.json` (sha256 8bdf0ade…f1a3), `val.json` (82969f5a…eed0), `test.json` (d46eb43a…9662), cùng README.
  - File gốc là HTML 10-K của EDGAR (1 GB); không tải về, chỉ đọc phần đầu của 131 file để lấy năm tài chính, kết quả ở `doc_periods.tsv`.
- **13 file bị ghi sai năm** (nhãn khác `dei:DocumentFiscalYearFocus`): AMZN_2022, AMZN_2024, BRK-B ×3, GOOGL_2024, JNJ ×3, TSLA ×3, WMT_2022.
- Bộ lọc `multidoc_pool.py` (có test):
  - giữ S3/S4/S5 có đáp án chứa số và câu hỏi nêu chỉ số tài chính;
  - bỏ câu viết từ đoạn trích ("provided text", "does not mention", "what word"…);
  - bỏ câu cần file sai năm.
- Kết quả `pool.jsonl` gồm 266 câu (S4 135, S5 46, S3 85) và `pool_docs.tsv` gồm 115 file.
- PDF 10-K để ở `pdf/<TICKER>_<năm>.pdf`; nguồn ghi trong `pdf/sources_A.tsv` và `pdf/sources_B.tsv`.
- Đề xuất nên chạy phần nào: `RUN_DECISION.md`.
