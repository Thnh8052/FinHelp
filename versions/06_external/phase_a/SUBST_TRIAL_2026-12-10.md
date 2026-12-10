# Thử luật "khoản thay thế" (prompt chủ dự án duyệt 10/12), đo ngày 10/12/2026

Prompt chỉ được thay trong tiến trình chạy (`subst_trial.py`); backend không đổi. Các đoạn gửi đi giống lượt chính của giai đoạn A, nên lượt chính là nhánh đối chứng. Chấm bằng `judge.py`.

| Bộ | Lượt chính (không có luật) | Có luật | Chênh |
|---|---|---|---|
| FinanceBench 150 | 123 | 118 | −5 |
| Gold v2 200 | 181 | 182 | +1 |
| Gộp 350 | 304 | 300 | −4 |
| 20 câu tiếng Việt (cùng đoạn, hai nhánh) | 16 | 13 | −3 |

Dao động giữa các lượt đo được trên 30 + 30 câu: ±3,1 và ±2,7 điểm, tức khoảng ±5–6 câu trên 350 câu.

## Ba điều kiện viết trước

1. **Câu dùng khoản thay thế không còn kết luận dựa trên nó: KHÔNG ĐẠT (sai 1 câu).**
   - Đọc tay, 7 câu đạt:
     - FinanceBench: `00606` (SG&A thay chi phí lương), `01911` (EBITDAR thay EBIT), `02119` (giá trị sổ sách thay giá trị thanh lý), `04103` (không còn lấy doanh thu thay giá vốn), `00540`;
     - Gold v2: `mdg_b04_006`, `mdg_b05_004`.
   - Câu không đạt: `00216` vẫn viết "points to ample near-term coverage" dù có rào đón.
2. **Không quá 2 câu đang đúng chuyển sang từ chối hoặc `partial`: ĐẠT (0 câu).**
3. **Tổng điểm không giảm quá mức dao động: ĐẠT** (−4, nằm trong ±5–6).

## Tác dụng phụ thấy được

- `mdg_sup_023` (đúng → sai): Costco dùng net sales thay cho total revenue (hai số khác nhau vì phí hội viên).
- Ví dụ "net sales for revenue" trong luật có thể đã đẩy mô hình theo hướng này. Mới thấy 1 câu, chưa chắc là do luật.

## Câu tiếng Việt bị tụt

Không câu nào dính tới khoản thay thế:
- `03473`: chỉ nêu một định nghĩa;
- `00222`: cùng con số 1,57 nhưng judge chấm khác;
- `00288`: so nhầm kỳ.

## Chi phí

- Viết câu trả lời: 0,364 + 0,883 + 0,104 USD.
- Judge: 0,079 USD.
- **Tổng ≈ 1,43 USD.**

## Quyết định

Chủ dự án 10/12: **bỏ luật**, không sửa lời rồi đo lại. Prompt production giữ nguyên. Ghi vào `docs/VERSION_4/TRIED.md` mục PR-13.
