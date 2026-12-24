# VT-14: Giảm dư thừa câu trả lời ở chế độ `tool` (viết trước khi chạy, 20/12/2026)

## Mục tiêu & phạm vi

Khắc phục hiện tượng câu trả lời bị phình độ dài (FB150 trung vị 247 từ vs 77.5 từ ở think mode; Gold v2 298 từ vs 202.5 từ; VT-13 `HEAD` 306–328 từ), lặp cùng 1 con số 3–6 lần, vẽ bảng 1 dòng/1 cột, và `Notes` tự thêm chi tiết ngoài nguồn gây `ungrounded_text_claim` — **mà không đánh đổi độ chính xác, không tăng độ trễ, và không đụng `backend/` trong lúc thử nghiệm**.

Thứ tự Stage-Gate đã chốt với chủ dự án (20/12/2026):
1. **Stage 0 (Control `HEAD`)**: Chạy đúng `HEAD` (`aac7f61`, `SYSTEM_V5_NT` + `first_tool_choice` + `compare` + 7-round cap) trên đúng **48 câu pilot cố định** (`pilot48.json`) để có đường cơ sở cùng ngày, cùng commit.
2. **Stage 1 (Phương án A — Prompt-only)**: Giữ nguyên `calculator.py` và `first_tool_choice`; chỉ đổi phần định dạng câu trả lời sang `prompt_a.py` (`to_nt_concise` + `CALC_LINES_CONCISE`).
3. **Stage 2 (Phương án B — thêm Lớp 2 Gate + Lớp 3 UI)**: Chỉ chạy sau khi Stage 1 đạt.
4. **Stage 3 (Phương án D — Two-pass có điều kiện)**: Chỉ chạy sau A và B.
5. **Stage 4 (Full 350 E2E + 20 VI + 344 Faithfulness)**: Chỉ chạy cho cấu hình thắng cuộc.
6. **Stage 5 (Phương án E — UI-only)**: Dự phòng cuối cùng nếu mọi thay đổi backend đều rớt gate.

## Bộ Pilot cố định 48 câu (`pilot48.json`)

- **10 câu FB Direct Lookup**: `04700`, `10285`, `04980`, `03882`, `05718`, `04209`, `04672`, `03029`, `03282`, `04417` (gồm 3 bẫy quy đổi đơn vị triệu↔tỷ / nghìn↔triệu và 1 câu ngắn control `04417`).
- **10 câu FB Qualitative / Domain**: `00215`, `00822`, `00917`, `01865`, `00222`, `01935`, `00684`, `01858`, `00995`, `01107` (gồm cả câu `gate=None` và các ca dính `ungrounded_text_claim` trong `Notes`).
- **8 câu FB Multi-step Calc**: `06655` (DPO), `03849` (3Y Capex/Rev), `04103` (CCC 6 vòng), `07966`, `02608`, `03473`, `03620`, `03718`.
- **12 câu Gold v2 Multi-Doc**: `mdg_b02_002` (bảng 1 dòng), `mdg_b01_011` (`flag_out_of_scope`), `mdg_b08_002`, `mdg_b20_001`, 3 ca bẫy **restatement** (`mdg_b07_005`, `mdg_b09_001`, `mdg_b10_002`), `mdg_b02_005`, `mdg_b13_008` (bẫy kỳ 6 tháng), và 3 ca kiểm soát **VT-12c** (`mdg_b02_010`, `mdg_b02_009`, `mdg_b04_002`).
- **8 câu Tiếng Việt**: 5 câu từ `a_vi.json` (`03029`, `03282`, `00005`, `03473`, `03718`) + 3 câu từ `vt13_last_round/results_vi.jsonl` (`06655`, `03849`, `mdg_b20_001`).

Mọi yêu cầu dùng lại đúng đoạn trích production đã lưu qua `e2e.build_request` (khớp `request_sha` với dữ liệu chốt cho các câu EN; câu VI dùng chính bộ đoạn trích của ID tương ứng). **0 GPU**.

## Ngưỡng Pass / Fail chốt trước cho Stage 1 (Phương án A vs Control `HEAD`)

| Tiêu chí | Ngưỡng **PASS** |
|---|---|
| **Độ dài tổng** | Trung vị số từ trên 48 câu giảm **≥ 35%** so với `HEAD` control |
| **Độ gọn theo nhóm** | FB Direct Lookup trung vị **< 60 từ**; tỷ lệ câu có đủ 3 khối `Calc + Table + Notes` **< 30%**; số bảng 1 dòng / 1 cột giảm **≥ 80%** |
| **Độ đúng (Hard Gate)** | Tổng số câu `correct` (`gpt-6-luna` + kiểm mắt mọi ca lệch) **≥ `HEAD` control** (tối đa −1 ca biên ngẫu nhiên); **0 lỗi** tự mâu thuẫn trên 3 ca VT-12c (`b02_010`, `b02_009`, `b04_002`); **0 ca** làm mất cảnh báo restatement trên 3 ca restatement (`b07_005`, `b09_001`, `b10_002`) và kỳ 6 tháng (`b13_008`) |
| **Bám nguồn (Faithfulness)** | Tỷ lệ `grounded` trên 48 câu **tăng ≥ 10 điểm %** so với `HEAD` control; số ca `ungrounded_text_claim` giảm **≥ 40%** |
| **Kỹ thuật & định dạng (Hard Gate)** | **0** mã thô `｜DSML｜`; **0** câu rỗng; **0** lỗi ngôn ngữ / dấu phẩy thập phân kiểu VN trên 8 câu VI; không tăng số lỗi `unverified` của `review.run_checks`; tỷ lệ raw float `≥4` chữ số **< 5%** |

## Nguyên văn khác biệt Prompt Phương án A (`prompt_a.py` — `Slim Static` so với `SYSTEM_V5_NT`)

Áp dụng nguyên lý *Curse of Instructions* / *Goldilocks Altitude* / *Positive Framing* / *DeepSeek Prefix Caching* thay vì vá cộng dồn lên `SYSTEM_V5_NT` (HEAD `1,972 tok`, ~44 luật):
1. **Nén sạch thành 5 block ranh giới rõ** (`<grounding>`, `<format>`, `<caveats>`, `<metadata>`, `<tools>`), giảm xuống **`1,379 tok` (EN, `-30.1%` so với HEAD `1,972 tok`, `-41.2%` so với nháp đầu `2,345 tok`) / `1,565 tok` (VI)** với **20 bullet** (`-54.5%` so với 44 bullet ở HEAD), giữ nguyên 100% ngữ nghĩa kế toán/an toàn/từ chối/`<answer_meta>`, giữ phần tĩnh ở đầu (100% prefix cache hit) và gắn động `notes` + `LANGUAGE_VI_V5` + `<tools>` + `CALC_LABEL_VI` ở cuối.
2. **Bảo toàn tuyệt đối toàn bộ hồi quy đã khóa trong bộ test backend**: trật tự `calculations first, verdict last` cho `thinking=False`; giữ duy nhất 1 lần `"different currencies"` trong `<grounding>` cùng vế `"unit difference, not a currency difference"` và **không** nhắc chữ `"currency"` ở `<caveats>`/`Notes` (commit `26f695b`); giữ L20 `"no citations in headers"`; giữ `"standard interpretations (only when the question asks for judgement)"` cho câu domain và `"reporting what the excerpts and figures state is fine"` chống từ chối oan.
3. **Tách lại 3 dạng câu trả lời gọn** trong `<format>`:
   - **Dạng 1** (số in sẵn hoặc câu định tính / yes-no không cần tính): 1–3 câu gọn (hoặc gạch đầu dòng ngắn cho danh sách), **không** mục `Calculation`, **không** bảng, **không** `Notes`.
   - **Dạng 2** (dẫn xuất 1 chỉ tiêu, yes/no cần tính, hoặc thay đổi 1 chỉ tiêu giữa 2 giá trị): `Calculation` gọn (công thức 1 dòng + từng bước 1 gạch ngắn gồm input `[n]` và kết quả đã làm tròn) + câu kết luận 1 dòng **in đậm**; **không vẽ bảng**.
   - **Dạng 3** (so sánh / xếp hạng / đa kỳ–đa công ty chỉ khi có **≥ 2 dòng dữ liệu VÀ ≥ 2 cột giá trị**): `Calculation` chỉ ghi công thức + 1 dòng ngắn cho mỗi kết quả tính (**không** lặp danh sách bullet input đã có trong bảng) → bảng Markdown (placeholder trung tính `Entity`/`Period`) → kết luận 1 câu **in đậm**.
4. **Positive framing cho `Notes` (không dùng danh sách cấm "voi hồng")**: mặc định bỏ hẳn; chỉ viết tối đa 1–2 gạch ngắn khi có ngoại lệ thật (restatement/số lệch giữa 2 báo cáo, quy đổi tiền tệ/thang đo, kỳ không đủ năm hoặc khác chuẩn kế toán, dòng thay thế, thiếu số liệu); bổ sung luật bám nguồn chống tự suy diễn nguyên nhân hay tuyên bố báo cáo "không có" ngoài đoạn trích.
5. **Làm tròn hiển thị + chống bịa phép tính trong `<tools>`**: hiển thị số đã làm tròn (1 chữ số cho `%`, 2 chữ số cho `%` trung gian khi nối bước và tỷ số/bội số; ghi rõ `%`/`× 100` để `numbers.py` kiểm khớp; giữ 10 chữ số trong `tool_func.py`); dặn rõ nếu số được hỏi đã in sẵn thì báo thẳng, không tính lại từ thành phần và không tính thêm tỷ số ngoài câu hỏi (vẫn gọi tool cho mọi phép tính thật và quy đổi thang đo).

## Ngân sách trần

- Vòng đầu (`head` control + `opt_a`, gồm sinh DeepSeek + chấm accuracy `gpt-6-luna` + chấm faithfulness `gpt-6-luna` trên 48 câu): thực tế đã chi `head` `\$0.1877` + `opt_a` v1 `\$0.1876` = `\$0.3753`.
- Vòng vi phẫu **`Stage 1a-v2` (`opt_a2`, `1,509 tok` EN / `-23.5%` vs HEAD, `1,695 tok` VI, 21 bullet)**: thực tế đã chi **`\$0.1897`** (`\$0.1433` sinh + `\$0.0464` chấm).
- Chạy `--dry` trước (0 gọi API), báo chi phí và chờ xác nhận trước khi chạy `--live`.

## Kết quả chốt Stage 1 (chủ dự án chốt 20/12/2026: **chọn `opt_a2` (`SLIM_SYSTEM_NT_V2`)**, bỏ qua Stage 1b)

| Chỉ số (48 câu pilot) | `head` (Stage 0) | `opt_a` (v1) | **`opt_a2` (v2 — CHỐT)** |
|---|---:|---:|---:|
| Trung vị từ / p90 | 258.5 / 395 | 94.0 / 213 | **107.5 (−58.4%) / 244** |
| Độ trễ med / p95 | 3.57 s / 5.43 s | 2.50 s / 4.89 s | **2.41 s (−32.5%) / 4.05 s (−25.4%)** |
| FB Direct Lookup med | 134.0w | 45.0w | **51.5w** |
| `Calc + Table + Notes` | 77.1% | 12.5% | **25.0%** |
| Bảng 1 dòng / 1 cột số *(thước đo thực)* | 13 | 11 | **2 (−84.6%)** |
| Raw float `≥4` chữ số | 43.8% | 10.4% | **4.2%** (2/48) |
| Accuracy (`correct`) | 43/48 (89.6%) | 40/48 (83.3%) | **44/48 (91.7%, +1 vs HEAD, 0 rớt)** |
| Faithfulness (`grounded`) | 31/48 (64.6%) | 40/48 (83.3%) | **36/48 (75.0%, +10.4 điểm %)** |
| `DSML` / phẩy VI / `wrong_arith` | 0 / 0 / 5 | 0 / 0 / 1 | **0 / 0 / 1** |

- Kiểm toán toàn bộ 39 `Notes` từ `HEAD → v1 → v2` xác nhận `opt_a2` (`15/48` có `Notes`) giữ được các giải thích kế toán cần thiết (`03473`, `02608`, `03620`, `b07_005`, `b13_008`, `b02_005`, `b02_009`, `b08_002`, `00215`…) đồng thời xóa sạch 21/24 `Notes` thừa/hallucination ở `HEAD`.
- **2 bản vá nhỏ tầng code backend ghi nhận cho lúc merge (Stage 4)**:
  1. `backend/app/modules/generation/answer_check/calculations.py` (`_body`): bỏ qua thẻ `[n]` nằm giữa số hạng và phép toán (`$46,132 million [1] / 126,000`) → xóa 12/17 `unverified_figs` một cách bền vững.
  2. `backend/app/modules/generation/answer_check/policy.py:59`: miễn trừ cụm SEC boilerplate `"from time to time sell"` khỏi regex khuyến nghị đầu tư (`fb:00995`).

## Kết quả chốt Stage 2a (chủ dự án chốt 20/12/2026: **chọn `R2 Hybrid`** = LLM classifier chạy song song + `_CORE_DERIVED_VETO` tối giản có bỏ dấu VI + fallback `"required"`)

| Phương án Stage 2a | `pilot48` Acc | `pilot48` Faith | `pilot48` Med lat | Dummy / `wrong_arith` | Thả `auto` (370 câu) | `Adversarial-24` | Chi phí thêm/câu |
|---|---:|---:|---:|---:|---:|---:|---:|
| `HEAD` (Stage 0) | 43/48 (89.6%) | 31/48 (64.6%) | 3.57 s | 5 / 5 | 22/370 (5.9%) | 13/24 (lọt 2 toán) | `\$0` |
| `opt_a2` (Stage 1) | 44/48 (91.7%) | 36/48 (75.0%) | 2.41 s | 4 / 1 | 22/370 (5.9%) | 13/24 (lọt 2 toán) | `\$0` |
| R1 (`gate_b` rule-based) | 45/48 (93.8%) | 37/48 (77.1%) | 2.23 s | 0 / 1 | 75/370 (20.3%) | 12/24 (lọt 5 toán) | `\$0` |
| **R2 Hybrid (CHỐT)** | **45/48 (93.8%)** | **37/48 (77.1%)** | **2.23 s** *(0.43s song song)* | **0 / 1** | **108/370 (29.2%)** | **23/24 (0 lọt toán thực, 0 FP)** | **`\$0.000073`** |
| R3 (`auto` 100%) — LOẠI | 43/48 (89.6%) | 36/48 (75.0%) | 1.40 s | 0 / 2 | 370/370 (100%) | bỏ tool 29/32 câu toán | `\$0` |

- Tách riêng khỏi `guard.py` (không đụng safety classifier 369 câu), chạy song song cùng `guard` + retrieval với timeout cứng `1.5 s` (quá giờ/lỗi tự fallback `"required"`).
- Tổng chi phí thử nghiệm Stage 2a (R1 Tier 1 `\$0.0136` + R1 Tier 2 `\$0.1393` + R3 `\$0.0541` + R2 `\$0.0286`): **`\$0.2356`** (lũy kế VT-14: `\$0.8006`).

## Kết quả chốt Stage 2b & Stage 3 (chủ dự án chốt 20/12/2026)
- **Stage 2b (Lớp 3 UI)**: Chốt **Phương án C** (Claude-style — gập khối `Calculation` / `Cách tính` tại chỗ ngay đầu thẻ, 0 nhảy layout khi stream xong, 0 lặp chữ, 0 sửa DB/BE cho UI; giữ mở sẵn Bảng, Kết luận, `Notes` và cảnh báo `⚠️`; có nút "Chép cách tính" bên trong khi mở rộng).
- **Stage 3 (Two-pass Option D)**: Bỏ qua theo xác nhận của chủ dự án → chuyển thẳng sang **Stage 4** (tích hợp toàn bộ vào `backend/` & `frontend/`, chạy test tự động + benchmark đầy đủ 350 E2E + 20 VI + 344 Faithfulness).


