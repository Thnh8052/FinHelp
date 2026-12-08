# FinHelp

**Trợ lý AI tra cứu và phân tích báo cáo tài chính, có kiểm chứng số liệu.** Tải báo cáo 10-K (PDF) lên một sổ tay, hỏi bằng ngôn ngữ tự nhiên; câu trả lời đi kèm trích dẫn bấm được (nhảy tới trang và tô sáng đúng các dòng trên PDF), và mỗi con số được kiểm lại bằng code trước khi tới tay người dùng.

Đồ án tốt nghiệp, Trường CNTT & TT, ĐHBK Hà Nội. Tác giả: Vũ Thành (MSSV 20225405).

## Khác một công cụ hỏi đáp PDF thông thường ở đâu

- **Kiểm chứng bằng code.** Con số trong câu trả lời phải có trong một đoạn trích đã tìm ra; phép tính viết trong câu trả lời được làm lại bằng bộ tính an toàn; trích dẫn được so với công ty và kỳ báo cáo.
- **Hiểu cả một kho báo cáo.** Mỗi tài liệu được lập danh mục (công ty, loại báo cáo, kỳ); một bước lập kế hoạch chọn báo cáo cần đọc và viết câu tìm con cho từng báo cáo; khi kế hoạch bỏ sót một báo cáo được nhắc tên, code tự bổ sung.
- **Biết từ chối.** Một lớp guard nhỏ gắn nhãn an toàn cho mỗi tin nhắn trước khi trả lời (lời khuyên đầu tư, tấn công prompt, ngoài phạm vi, khủng hoảng...).
- **Hội thoại nối tiếp.** "Còn năm 2023?" kế thừa công ty và chỉ tiêu của câu trước. Mỗi sổ tay là một cuộc trò chuyện.
- **Có trang quản trị:** người dùng, tài liệu và tiến trình nạp, dấu vết từng câu trả lời, báo câu trả lời sai số liệu.

Giới hạn đã biết: chủ yếu đo trên báo cáo tiếng Anh (tiếng Việt vẫn chạy nhưng chưa đo); trang PDF quét ảnh hoặc xoay ngang thì không tô sáng được trích dẫn; giới hạn tần suất đang lưu trong bộ nhớ của một tiến trình.

## Kiến trúc tóm tắt

| Phần | Công nghệ |
|---|---|
| Backend | FastAPI, kiểu "modular monolith": 9 module trong `backend/app/modules/` (auth, documents, ingestion, retrieval, query_router, generation, chat, notebooks, admin) |
| Giao diện | React + TypeScript + Vite, PDF.js để xem và tô sáng trích dẫn |
| Dữ liệu | MongoDB (người dùng, sổ tay, tài liệu, tin nhắn, danh mục), Qdrant (vector) |
| Tệp PDF | Ổ đĩa cục bộ hoặc Cloudflare R2 (`STORAGE_BACKEND=local\|r2`) |
| Mô hình chạy trên GPU (cục bộ hoặc máy GPU từ xa qua `REMOTE_GPU_URL`) | BGE-M3 (vector), Qwen3-Reranker-0.6B (chấm lại), Docling + TableFormer (bóc tách PDF) |
| Dịch vụ qua API | DeepSeek (lập kế hoạch, câu tìm con, guard, viết câu trả lời; phép tính đi qua một công cụ tính bằng code qua function calling); Chandra (đọc lại trang scan hoặc bảng hỏng); gpt-4.1-mini (đọc hình và biểu đồ trong báo cáo) |

**Luồng nạp PDF:** Docling đọc PDF → sửa lỗi bảng và tiêu đề → phát hiện trang khó và đọc lại bằng Chandra → chia đoạn theo cấu trúc (~1.024 token, không vắt qua trang) → nhúng BGE-M3 → lưu Qdrant và MongoDB → lập danh mục tài liệu.

**Luồng một câu hỏi:** kiểm tra đầu vào (luật + guard) → lập kế hoạch: chọn báo cáo, viết câu tìm con → tìm lai (vector + BM25) trong từng báo cáo → chấm lại bằng cửa sổ trượt → chọn đoạn theo ngưỡng tương đối và ngân sách token → viết câu trả lời có trích dẫn (mô hình không bật suy nghĩ, mọi phép tính gọi công cụ tính) → kiểm số liệu, phép tính, trích dẫn → trả về từng bước qua SSE.

## Kết quả đo

Đo trên 134 báo cáo PDF (19.702 trang) và 350 câu hỏi: 150 câu FinanceBench (hỏi trên một báo cáo) và 200 câu Gold v2 (hỏi trên nhiều báo cáo, chia dev / test theo công ty; câu hỏi do mô hình ngôn ngữ soạn, tác giả duyệt và kiểm trang bằng chứng bằng script). So sánh dùng bootstrap ghép cặp 95 % và kiểm định dấu.

**Tìm kiếm:** câu được tính đạt khi mọi trang bằng chứng cần thiết nằm trong các đoạn gửi cho mô hình viết.

| Nhánh | Baseline | Bản cuối | Chênh (95 % CI) |
|---|---|---|---|
| Một báo cáo, 6 đoạn đầu (`compl@6`, 150 câu) | 48,67 % (cách làm của bài FinanceBench) | 86,67 % | +38,0 điểm [30,0; 46,0], p < 0,0001 |
| Nhiều báo cáo (`page_compl`, 187 câu) | 17,11 % (kho chung, chỉ tìm vector) | 90,37 % | +73,3 điểm [66,8; 79,7], p < 0,0001 |
| Nhiều báo cáo, **tập test** (58 câu, 9 công ty không dùng khi chỉnh) | 17,24 % | **84,48 %** (95 % CI 73–92) | +67,2 điểm [55,2; 79,3], p < 0,0001 |

Tắt chế độ suy nghĩ khi viết câu tìm con (08/12/2026) không đổi kết quả tìm kiếm: `compl@6` vẫn 86,67 % (4 câu được, 4 câu mất); kế hoạch nhiều báo cáo không đổi.

**Câu trả lời** (chế độ hiện tại: mô hình không bật suy nghĩ + công cụ tính; một lượt chạy, đo ngày 08/12/2026):

| Bộ câu hỏi | Đúng | Ghi chú |
|---|---|---|
| FinanceBench, 150 câu | **130/150 (86,7 %)** | chấm mù A/B bằng mô hình; chế độ có suy nghĩ cũ được 132/150 với cùng cách chấm |
| Gold v2, 200 câu | **180/200 (90,0 %)**; dev 130/140, test 50/60 | chấm bằng gpt-6-luna; chế độ cũ 181/200; bộ chấm bằng code: 178/200 |

Lỗi của 20 câu FinanceBench sai: 8 sai kết luận, 7 sai số hoặc phép tính, 4 từ chối vì tìm thiếu bằng chứng, 1 thiếu ý. Bỏ chế độ suy nghĩ đổi lấy tốc độ: thời gian viết câu trả lời (trung vị / p90) còn 3,9 / 5,9 giây với một báo cáo (trước 4,5 / 11,6) và 5,2 / 6,5 giây với nhiều báo cáo (trước 9,2 / 17,8); chi phí còn khoảng 0,0024 và 0,0039 USD mỗi câu. Ba lượt gọi lại planner trên 30 câu: độ lệch chuẩn 1,6 điểm.

**Giới hạn của phép đo:** nhánh một báo cáo không có tập test riêng (150 câu vừa dùng để chỉnh vừa để báo cáo); tập test nhiều báo cáo nhỏ (58 câu); câu trả lời chấm bằng mô hình, chưa đối chiếu tay toàn bộ; chỉ đo tiếng Anh.

Mỗi cấu hình có thư mục riêng trong [versions/](versions/README.md) (cấu hình, kết quả từng câu, manifest, kiểm định thống kê) và chạy lại được từ cache, không cần GPU hay khóa API. Bộ PDF, kho đoạn và vector trung gian không đưa lên kho vì quá nặng. Số đo của chế độ trả lời hiện tại: [versions/04_end_to_end/TOOL_MODE_NUMBERS_2026-12-08.md](versions/04_end_to_end/TOOL_MODE_NUMBERS_2026-12-08.md).

## Yêu cầu

- Python 3.13, Node.js 22 trở lên, Docker.
- Khóa API DeepSeek (thiếu thì vẫn tìm được đoạn trích nhưng không sinh được câu trả lời).
- GPU NVIDIA khuyến nghị (4 GB VRAM đủ). Không có GPU thì đặt `DEVICE=cpu` (chậm), hoặc trỏ `REMOTE_GPU_URL` tới một máy GPU khác.

## Chạy trên máy của bạn

Các lệnh dưới đây chạy từ thư mục gốc của kho mã. Cần **3 cửa sổ terminal**.

### 1. Hạ tầng: MongoDB và Qdrant

```bash
docker compose up -d mongodb qdrant
```

Chỉ bật hai dịch vụ này. Chưa dùng `docker compose up` trần: ảnh Docker của backend và frontend chưa chạy được (chưa cài thư viện mô hình, chưa có cấu hình nginx). Không dùng `docker compose down -v` (xóa dữ liệu). Cả hai cổng chỉ mở trên `127.0.0.1` và không có mật khẩu: chỉ dùng cho máy cá nhân.

### 2. Backend (cổng 8000)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cu124   # bản CUDA; bỏ qua nếu chạy CPU
pip install -r requirements-ml.txt
cp .env.example .env
```

Mở `backend/.env` và đặt ít nhất:

| Biến | Ý nghĩa |
|---|---|
| `SECRET_KEY` | **Bắt buộc**, không có thì server không khởi động. Tạo bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `ADMIN_PASSWORD` | Mật khẩu tài khoản `admin` (từ 8 ký tự), được tạo hoặc đặt lại mỗi lần khởi động. Không đặt thì không có admin; đừng để dòng này trống, server sẽ không khởi động |
| `DEEPSEEK_API_KEY` | Khóa gọi mô hình ngôn ngữ |
| `ENVIRONMENT=development` | Chỉ trên máy của bạn: cho phép khóa mẫu và in mã đặt lại mật khẩu ra log khi chưa cấu hình email |

Các biến khác (MongoDB, Qdrant, lưu trữ, mô hình, email) đã có giá trị mặc định đúng với `docker-compose.yml` và được giải thích ngay trong `.env.example`. Muốn thử nhanh với PDF: `PARSER_ENGINE=pymupdf` (nhanh, bảng kém hơn Docling).

**Đường nhẹ, không cài mô hình** (máy GPU từ xa: Kaggle, Colab): bỏ hai dòng `pip install torch ...` và `pip install -r requirements-ml.txt` ở trên, chỉ cài `requirements.txt` (đã có `pymupdf`, `transformers` và `docling-core`), rồi đặt `REMOTE_GPU_URL=<địa chỉ đường hầm>` trong `backend/.env`. Backend khởi động, nạp PDF (Docling và BGE-M3 chạy trên máy từ xa) và trả lời được; đã kiểm ngày 20/11 trên bản clone sạch: tải một báo cáo 6 trang mất 16 đến 30 giây, câu hỏi đầu tiên trả lời sau 11 giây.

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Lần đầu, các mô hình tải từ Hugging Face (nặng, chờ vài phút). Kiểm tra: http://127.0.0.1:8000/health và http://127.0.0.1:8000/docs.

### 3. Frontend (cổng 5173)

```bash
cd frontend
npm install
npm run dev
```

Mở http://localhost:5173. Vite chuyển `/api` sang `127.0.0.1:8000`; cần backend chạy trước.

### 4. Thử luồng chính

1. Đăng ký tài khoản (hoặc đăng nhập `admin` bằng `ADMIN_PASSWORD`).
2. Tạo sổ tay, tải một báo cáo 10-K bằng tiếng Anh và chờ trạng thái chuyển sang "sẵn sàng".
3. Hỏi một câu về số liệu, ví dụ "What was the revenue in FY2023?".
4. Bấm vào trích dẫn: PDF mở đúng trang và tô vàng các dòng được trích.
5. Hỏi nối tiếp: "And in FY2022?".

## Kiểm thử

```bash
cd backend && python -m pytest -q          # khoảng 1.775 test backend, không cần mạng, GPU hay khóa API (3 test về GPU bị bỏ qua nếu chưa cài torch)
cd frontend && npm run build               # kiểm tra kiểu TypeScript và dựng bản build
cd frontend && npm run test:highlight      # test thuật toán tô sáng trích dẫn (Node 22.18+)
```

`npm run test:highlight` chỉ chạy phần kiểm trên trang PDF thật khi bộ dữ liệu thử nghiệm có trên máy; nếu không, nó chạy các ca cố định.

## Cấu trúc thư mục

```
backend/app/modules/   9 module nghiệp vụ
backend/app/core/      cấu hình, bảo mật, mã lỗi
backend/scripts/       công cụ một lần (khởi tạo chỉ mục, chuyển đổi MongoDB V3, kiểm tra kết nối R2...)
backend/tests/         test backend
frontend/src/          giao diện (features/, components/, locales/ en và vi)
docs/VERSION_4/        tài liệu đang dùng (kiến trúc, roadmap, đặc tả, hợp đồng bàn giao, sơ đồ)
docs/OLD_VER/          lưu trữ: Version_2, Version_3 và các tài liệu cũ
docker-compose.yml     MongoDB và Qdrant cho môi trường phát triển
```

Lộ trình và việc còn lại: [docs/VERSION_4/ROADMAP_V4.md](docs/VERSION_4/ROADMAP_V4.md); chỉ mục tài liệu ở [docs/README.md](docs/README.md).
