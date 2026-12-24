# Haiku trả lời thử và khai quy tắc (23/12/2026)

14 tác tử Haiku, mỗi tác tử một câu, không biết mình dùng bản prompt nào. Đoạn trích, ghi chú và máy tính giống lúc chạy thật. Trả lời xong mới được hỏi đã theo quy tắc nào (`haiku/TRACE.md`). Không gọi API trả phí.

**Giới hạn:** Haiku không phải DeepSeek, mỗi câu chỉ chạy một lần, và có thêm chỉ dẫn của tác tử bên ngoài prompt. Kết quả dùng để tìm chữ khó hiểu, không dùng để nói bản nào đúng hơn. Lời khai là mô hình tự giải thích sau khi viết, nên là manh mối, chưa phải bằng chứng.

## 1. Câu trả lời

| Câu | Bản nháp, 18 quy tắc | Bản mới, 21 quy tắc |
| :-- | :-- | :-- |
| `03029` số in sẵn | 61 từ | 40 từ |
| `01865` mảng kéo giảm | Nói thiếu số, nhưng vẫn tính thừa cho Health Care, 154 từ | Nói thiếu số, không tính thừa, 111 từ |
| `00499` thâm dụng vốn | "Không có vẻ… nhưng không thể khẳng định", 186 từ | "Không", kèm 5.1 %, 72 từ |
| `00807` thanh toán nhanh | 0.85, "không cho thấy rõ là khỏe", 178 từ | Nêu cả 0.85 và 0.96, 198 từ |
| `01858` cổ tức | Đúng dấu, có đoạn thừa, 242 từ | "Có", đúng dấu, 175 từ |
| `01226` biên lợi nhuận | Tách đúng −1.4 và −0.3, 636 từ | **Nêu nguyên nhân chưa chính xác**: gán cả 1.7 điểm cho khoản đặc biệt, 356 từ |
| `01226` hỏi tiếng Việt | | Tách đúng −1.4 và −0.3, số kiểu Anh, 551 từ |
| `mdg_b01_007` có ghi chú "đừng nhắc lại" | | Làm theo ghi chú, đúng số, 172 từ |

Haiku dùng bản nháp **không** mắc lại các lỗi nặng của DeepSeek (đổ cho Health Care, sai dấu, thêm bảng cho số in sẵn). Vì vậy đợt này không chứng minh được bản mới đã sửa các lỗi đó. Chỗ khác thấy được là ít né hơn ở `00499` và ngắn hơn ở 5 trên 6 cặp.

Lỗi ở `01226` bản mới: khoản đặc biệt năm 2022 là −1.7 điểm, năm 2021 là −1.4, nên chỉ góp −0.3 vào mức giảm. Mô hình lấy cả −1.7. Hai bản còn lại của cùng câu này tách đúng.

**Đính chính:** lúc đầu tôi ghi "sai nguyên nhân chính", như vậy là quá nặng. Đáp án của FinanceBench cũng ghi giảm chủ yếu do "mostly one-off charges" (chi phí một lần: kiện tụng, PFAS, Nga). Theo đáp án thì ý này đúng; theo bảng của chính báo cáo (đoạn [1]) thì phần tăng thêm của khoản đặc biệt chỉ là 0.3 điểm.

## 2. Lời khai

### 2a. Kiểm bằng mã

56 trên 59 câu trích trong lời khai có thật trong prompt. 3 câu còn lại là lời của câu hỏi (2) và của chính câu trả lời (1). Không có số quy tắc bịa. Cách này không biết lời khai có **đúng** hay không, nên có thêm phần đọc tay.

### 2b. Đọc tay cả 14 bản

Đối chiếu từng bản với câu trả lời, nhật ký máy tính, nguyên văn quy tắc và đoạn trích gốc.

- **Số liệu:** mọi con số đều in trong đoạn trích hoặc do máy tính trả về, trừ một phép trừ nhẩm đúng (1,655 − 1,700 = −45).
- **Tự nhận lỗi:** 25 lần, 21 lần đúng, 4 lần nhận oan (bảng dưới).
- **Lỗi không khai:** 10 lỗi ở 7 câu. Các lỗi suy luận của đợt này đều nằm ở đây.

| Câu | Bản | Lỗi tác tử không khai |
| :-- | :-- | :-- |
| q04 `01226` | mới | Gán cả 1.7 điểm cho khoản đặc biệt, trong khi phần tăng thêm so với 2021 chỉ là 0.3. Bản khai dẫn quy tắc 11 cho câu đó |
| q04 `01226` | mới | "net −1.7: −6.7 bù bởi +8.0": hai số này cộng ra +1.3, vì bỏ quên −2.4 của PFAS |
| q04 `01226` | mới | Hai số đầu tiên (19.1 %, 20.8 %) không có `[n]` |
| q12 `01226` | nháp | Có bảng mà vẫn viết đủ các bước |
| q12, q13 | nháp | Viết "Tool: …" cho người dùng đọc (7 lần và 2 lần) |
| q07 `mdg_b01_007` | mới | Nói hai lần chuyện hai năm tài chính lệch 7 tháng |
| q09 `01865` | mới | Câu mở đầu và kết luận nói cùng một ý |
| q10 `01865` | nháp | Lặp lại số của Health Care ba lần |
| q14 `00499` | mới | Danh sách nguồn ở cuối ghi đoạn [5], bài viết không dùng |

| Câu | Nhận oan | Vì sao không phải lỗi |
| :-- | :-- | :-- |
| q14 | Phá quy tắc 9 vì không nói "không có định nghĩa chuẩn" | Quy tắc 9 chỉ nói về tỷ lệ hay điểm số có tên. Nhận oan vì chữ khó hiểu |
| q09 | Phá quy tắc 16 vì không có phần tính | Không cần tính thì không viết |
| q04 | Phá quy tắc 16 vì trả lời ý "chỉ số có hữu ích không" | Câu hỏi có hỏi ý đó |
| q03 | Phá quy tắc 4 vì viết "USD", "tỷ" | Vẫn đúng loại tiền và độ lớn |

**Kết luận về cách truy vết:** lời khai tốt để tìm chữ khó hiểu và lỗi hình thức. Nó không tìm được lỗi suy luận: mô hình không biết mình sai nên vẫn dẫn quy tắc để bảo vệ. Muốn tìm lỗi suy luận vẫn phải chấm câu trả lời với nguồn.

### 2c. Chỗ khó hiểu trong prompt, đếm lại sau khi đọc tay

| Chỗ trong prompt | Đếm lại | Vấn đề |
| :-- | :-- | :-- |
| 19: ghi công ty, kỳ, đơn vị, `[n]` cho từng số | 9 trên 14 câu làm không đủ (8 tự khai, thêm q04) | Đòi quá nhiều; câu chỉ có một công ty thì không cần nhắc lại |
| 17: "a question for a judgement gets one" | 5 trên 8 nói khó hiểu; 1 câu né một nửa (q01) | Gây phân vân nhiều hơn gây lỗi |
| 9: "standard formula", "no standard definition" | 4 trên 14 phân vân, trong đó 1 nhận oan | Một chỉ số có vài công thức chuẩn; "thâm dụng vốn" có tính là chỉ số không |
| 16, phần tính: có bảng thì chỉ ghi công thức | Trong 4 câu bản mới có bảng: 1 làm sai hẳn (q07), 1 sai nhẹ (q04), 1 làm đúng nhưng thấy hai câu chọi nhau (q05) | Hai câu liền nhau kéo hai hướng |
| 16, mở đầu | q09, q10 | Khi thiếu số quyết định, câu mở đầu đã là câu trả lời, kết luận chỉ còn lặp lại |
| 16, kết luận "một hoặc hai câu" | q04 | Trái quyết định không giới hạn số câu |
| Lần gọi đầu bị ép dùng máy tính | 2 trên 2 câu số in sẵn | Gọi `1,577` cho có. Đã biết, giữ |

Một chỗ sửa trước đó có vẻ có tác dụng: bản nháp bảo viết "các bước với giá trị máy tính trả về" và có 2 trên 6 câu ghi chữ "Tool". Bản mới bỏ chữ đó và 0 trên 8 câu còn ghi.

## 3. Chữ đề xuất (chờ duyệt)

**Quy tắc 9**
- Cũ: `use the standard formula, state it, and calculate with exactly the items it names.`
- Mới: `use the standard formula, state it, and calculate with exactly the items it names; when it has several common versions, say which one you used.`

**Quy tắc 16, phần tính**
- Cũ: `the formula in one line, then the steps with their values. If there is a table, it holds the inputs and results, and this part is only the formula.`
- Mới: `the formula in one line. Without a table, the steps with their values follow it. With a table, the table holds the inputs and results, and no steps are written.`

**Quy tắc 16, mở đầu** (thêm sau khi đọc tay)
- Cũ: `It gives no result and no direction.`
- Mới: `It gives no result and no direction. If it already answers the question, stop there.`

**Quy tắc 16, kết luận**
- Cũ: `one or two sentences that answer exactly what was asked, key result in **bold**,`
- Mới (thay cả hai câu đầu của mục này): `answer each thing that was asked, in the order it was asked, key results in **bold**. It agrees with the values above, gives any limit that changes its meaning, and does not go through the steps or the table again.`

**Quy tắc 15** (cũng còn giới hạn số câu, trái quyết định của chủ dự án)
- Cũ: `give it in one or two sentences, or as a list or table when several items are asked for, and stop there.`
- Mới: `give just that answer, as a list or table when several items are asked for, and stop there.`

**Quy tắc 17**
- Cũ: `a yes/no question gets a clear yes or no, and a question for a judgement gets one, together with the figure it rests on. Only if the deciding figure is missing, say that instead.`
- Mới: `a yes/no question gets a clear yes or no. If the question asks how the business or a measure should be seen (strong, stable, useful), take a side, say which common measure you used, and give the figure it rests on. Only if the deciding figure is missing, say that instead.`

**Quy tắc 19**
- Cũ: Give each figure its company, period, unit and excerpt number `[n]` where it first appears.
- Mới: Make the company, period and unit of every figure clear (saying them once is enough for a list or for an answer about one company), and put the excerpt number `[n]` where it first appears.

Bản sửa dài 1,287 từ (bản đang trong mã 1,222). Bộ lọc lộ prompt: 0 trên 3,256 câu trả lời cũ bị chặn nhầm.

**Chưa sửa** lỗi `01226`. Chữ để dành cho quy tắc 11, thử riêng khi chạy dần: `When explaining a change, weigh each item by how much it changed between the two periods, not by its size in one of them.` (đã qua bộ lọc lộ prompt, prompt sẽ dài 1,311 từ). Chưa đưa vào đợt này vì mới thấy một lần, và vì đáp án FinanceBench của câu này không tách theo cách đó.

## 4. Cách chạy dần (từng bước một, mỗi lượt gọi API hỏi trước)

1. Đưa các chỗ sửa chữ vào mã, chạy 30 câu bằng DeepSeek, cả prompt cũ và mới (khoảng 0.2 USD). Ghi lỗi còn lại.
2. Mỗi lỗi còn lại: sửa **một** quy tắc, chạy lại câu lỗi cùng 3 câu đang đúng, trước và sau khi sửa, mỗi câu 3 lần (24 câu trả lời, khoảng 0.08 USD). Chạy 3 lần vì cùng một yêu cầu gửi lại vẫn có khoảng 8 % câu tự đổi kết quả.
3. Giữ chỗ sửa khi câu lỗi đúng ít nhất 2 trên 3 lần sau khi sửa, trước đó tối đa 1 trên 3, và 3 câu kia không câu nào kém đi. Không đạt thì trả lại chữ cũ.
4. Hết lỗi chung thì chạy đủ 350 câu.

## 5. Lượt 2 (23/12): prompt sau 7 chỗ sửa, Haiku mức suy luận thấp

12 câu: 8 câu của lượt 1 (a01 `00499`, a02 `03029`, a03 `01865`, a04 `mdg_b01_007`, a06 `01858`, a07 `00807`, a08 `01226`, a12 `01226` tiếng Việt) và 4 câu từng sai ở các đợt đo trước (a05 `mdg_b18_001`, a09 `mdg_b03_011`, a10 `mdg_b04_006`, a11 `00956`). Trong mã: `haiku/build2.py`, `key2.json`, `answers/r2`, `trace/r2`. 0 lượt gọi API.

**Giới hạn:** lượt 1 chạy ở mức suy luận mặc định, lượt 2 ở mức thấp, mỗi câu một lần. Hai thứ đổi cùng lúc nên không kết luận chắc chỗ sửa nào gây ra thay đổi nào.

### 5a. Bảng lỗi cũ

| Lỗi lượt 1 | Lượt 2 (đọc tay) |
| :-- | :-- |
| 19: thiếu công ty, kỳ, đơn vị, `[n]` (9 trên 14) | Đỡ: 3 trên 12 (a03, a05, a06) |
| 16: có bảng vẫn viết các bước | Đỡ: 6 trên 7 câu có bảng làm đúng; a05 còn để số trong dòng công thức |
| 16: kết luận không đủ ý | Hết: các câu nhiều ý đều trả lời đủ |
| Viết "Tool: …" | Hết: 0 trên 12 |
| Nguồn ở cuối ghi đoạn không dùng | 0 trên 12, dù không sửa gì |
| 17: né nhận định | Còn: a01 "moderately", a07 "adequate rather than strong" |
| 9: nhiều công thức chuẩn | Còn 1 câu phân vân (a05: vốn bình quân hay cuối năm) |
| 16: mở đầu và kết luận nói cùng một ý | **Còn**: a03, a10. Câu thêm "stop there" không có tác dụng |
| 16: kết luận kể lại bảng hoặc các bước | **Còn**: a07, a08, a12 |
| Nói hai lần chuyện lệch năm tài chính | **Còn**: a04 |
| 11: gán cả 1.7 điểm cho khoản đặc biệt | **Còn, 2 trên 2** (a08, a12). Với prompt mới là 3 trên 4 lần (q04, a08, a12 sai; q03 đúng) |

### 5b. Tự khai và đọc tay

Tự khai 16 lần, 14 đúng, 2 nhận oan (a04 quy tắc 10, a09 quy tắc 19). Đọc tay thêm 13 lỗi không khai ở 11 câu; chỉ a02 sạch.

| Câu | Lỗi không khai |
| :-- | :-- |
| a01 | Kết luận "Yes, moderately capital-intensive", ngược đáp án ("No") và ngược cả hai bản lượt 1, với cùng số 5.1 % |
| a03 | Kết luận lặp lại câu mở đầu |
| a03 | Phép tính −176 không ai hỏi, có thể do lần gọi đầu bị ép |
| a04 | Lệch 7 tháng nói hai lần |
| a05 | So 19 % in sẵn của JPMorgan với 47.1 % tự tính của Microsoft, trong khi đủ số để tính JPMorgan (48,334; 294,127; 279,354 ở đoạn [1], [3]) ra 16.86 % |
| a05 | 130,146 và 43.2 % tính nhẩm (đúng số), 43.2 % không ai hỏi |
| a06 | Viết "chỉ dựa trên hai quý, không phải xu hướng dài hạn" ngay sau khi nêu 65 năm tăng liên tiếp |
| a07, a11 | Ghi nhãn "Conclusion" dù chỉ phần tính được có nhãn |
| a08 | Nói mức giảm 1.7 là do khoản đặc biệt |
| a09 | Dùng 838 (lãi vay ròng) so với 3,035 (gộp), trong khi 859 gộp có ở đoạn [10] |
| a10 | Nói ba lần là thiếu số cổ phiếu của Boeing |
| a12 | Ba yếu tố nêu ra cộng lại −3.1, không phải −1.7, vì bỏ quên khoản −1.4 của 2021 |

Khối dữ liệu cuối câu hỏng dạng ở a09, a10, a11 (đều tự khai). DeepSeek: 0 trên 4,707 câu đã lưu có dấu ``` hoặc JSON trần, nên không sửa mã.

### 5c. Nguyên nhân trong prompt và chữ mới (đã duyệt và vào mã 23/12)

| Quy tắc | Nguyên nhân | Chữ mới |
| :-- | :-- | :-- |
| 10 | Chỉ nói trường hợp "các số in sẵn khác nhau"; a05 và a09 chỉ có một bên in sẵn hoặc không thấy số cùng loại | `If the printed figures differ in this, or only one side is printed, calculate every side with one formula when its figures are in the excerpts, and also mention the printed one.` |
| 16, kết luận | Chỉ cấm kể lại các bước và bảng, không cấm lặp câu mở đầu; quy tắc 3 và 10 cùng đòi nói chuyện lệch kỳ | `…gives any limit that changes its meaning, and does not repeat anything already said above, the steps or the table.` |
| 11 | Không nói so các yếu tố bằng cách nào | `When explaining a change, weigh each item by how much it changed between the two periods, not by its size in one of them.` |

Cả ba đã qua bộ lọc lộ prompt (0 trên 3,256 câu bị chặn), prompt dài 1,326 từ. Chưa sửa quy tắc 17: mới thấy a01 ngược một lần, cần chạy lặp lại để biết "take a side" có đẩy sang "Yes" không.

## 6. Lượt chạy DeepSeek 30 câu (chờ duyệt, luật viết trước khi chạy)

- **Câu hỏi:** `pilot30.txt`, 22 câu FinanceBench và 8 câu nhiều báo cáo, gồm 12 câu lộ lỗi ở hai lượt Haiku và 18 câu đã dùng hoặc đã xem. Không lấy câu nào khác. Điểm chính thức cũ: 21 đúng, 8 sai, 1 không trả lời. Vì chọn nhiều câu khó, điểm của 30 câu này không so được với 300 trên 350.
- **Chạy:** cả prompt cũ và mới, cùng đoạn trích, `run_v6.py <thư mục chính> live --run 2 --ids "$(cat pilot30.txt)" --max-usd 0.25`. 60 câu trả lời, khoảng 134 lượt gọi, khoảng 0.17 USD, tự dừng ở 0.25 USD hoặc sau 5 lỗi liền nhau. Chạy thử 2 câu trả lời trước.
- **Chấm:** đọc tay với đáp án và đoạn trích gốc, không gọi mô hình chấm.
- **Đọc kết quả:** đếm câu đúng của hai bản; đếm từng lỗi ở mục 5a; câu 3M (`01226`) ghi riêng vì quy tắc 11 có thể lệch đáp án.
- **Đi tiếp** nếu bản mới không ít câu đúng hơn bản cũ quá 1 câu và không có câu nào hỏng. Nếu không, tìm quy tắc gây lỗi rồi sửa từng quy tắc một theo mục 4. Mỗi câu chỉ chạy một lần, nên chênh 1–2 câu chưa nói lên gì.

## 7. Lượt 3 (23/12): prompt sau 10 chỗ sửa, Haiku 5.5 mức thấp, 31 câu

30 câu của `pilot30.txt` và câu 3M tiếng Việt, chỉ prompt mới, mỗi câu một lần, 0 lượt gọi API. Mã: `haiku/build3.py`, `key3.json`, `answers/r3`, `trace/r3`. 12 câu trùng lượt 2, cùng mức suy luận, chỉ khác 3 chỗ sửa. Tác tử b06 mở phần khai trước khi viết câu trả lời (sai thứ tự).

### 7a. Đúng sai (đọc tay với đáp án và đoạn trích gốc)

| Nhóm | Số câu trên 30 | Câu |
| :-- | --: | :-- |
| Đúng | 21 | (câu tiếng Việt b21 cũng đúng) |
| Kết luận đúng, số khác đáp án do định nghĩa | 1 | b20: ROE của JPMorgan 18.3 % theo vốn cổ đông phổ thông, đáp án 16.86 % theo tổng vốn |
| Đoạn trích không có số cần | 4 | b25, b27, b28, b30: đều nói rõ là thiếu, không bịa |
| Sai | 4 | b10, b13, b14, b29 |

| Câu sai | Lỗi | Nguyên nhân |
| :-- | :-- | :-- |
| b13 `00499` | "Yes, capital-intensive", đáp án "No" | Quy tắc 17 bảo chọn một phía nhưng không bảo so với mức nào |
| b14 `00807` | Tỷ số thanh toán nhanh 0.85 dưới mức 1.0 mà kết luận "Yes, healthy" nhờ dữ kiện khác | Quy tắc 17 không nói kết luận phải theo đúng chỉ số mà câu hỏi nêu |
| b10 `mdg_b03_011` | Lãi vay ròng 838 so với gộp 3,035; 859 gộp có ở đoạn [10] | Không tìm số cùng loại; lần này có nói hai bên không so được hoàn toàn |
| b29 `02419` | "No", trong khi đoạn [1] ghi chi phí "separating Upjohn" | Coi "không thấy mô tả" là "không có" |

DeepSeek ở lượt chạy 15 câu (bản nháp) với b13, b14 viết "no threshold … is given", "no benchmark for judging": cùng một chỗ yếu của quy tắc 17, biểu hiện khác.

### 7b. Ba chỗ vừa sửa, trên 12 câu trùng lượt 2

| Quy tắc | Kết quả |
| :-- | :-- |
| 10: tính hai bên cùng công thức | JPMorgan: đạt. CVS: chưa |
| 11: xét theo mức thay đổi | Cả hai câu 3M cộng lại khoản đặc biệt 2021 (+1.4) và tách phần thường xuyên −1.4; không còn gán cả 1.7 cho khoản đặc biệt. Chưa câu nào nói thẳng khoản đặc biệt chỉ góp −0.3; tóm tắt của b21 xếp khoản lãi thoái vốn vào nguyên nhân giảm |
| 16: không lặp | Lệch năm tài chính: hết (b06, b16, b20 nói một lần). Số thiếu nói lại: còn (b25, b27, b30). **Chữ mới tự mâu thuẫn, xem 7c** |

### 7c. Chữ sai do lượt sửa trước

Quy tắc 16 vừa bảo kết luận ghi "key results in **bold**", vừa cấm "repeat anything already said above, the steps or the table". Kết quả nào cũng đã nằm trong các bước hoặc bảng, nên không thể làm đúng cả hai. 15 trên 31 bản khai báo phá chỗ này (lượt 2: 3 trên 12), 11 bản nêu chính chữ đó là mâu thuẫn hoặc khó hiểu.

Lỗi nhỏ khác: kết luận đứng trước phần tính (b12, b18, b19, b29); nhãn "Conclusion" (8 câu); b18 bịa lý do "share count and timing" và lại nói "không cho thấy xu hướng dài" sau khi nêu 65 năm; b25 đưa phép tính −176 vô ích vào bài vì bị ép gọi máy tính; khối dữ liệu cuối câu hỏng 1 câu (b11, tật của Haiku).

### 7d. Chữ mới (đã duyệt và vào mã 23/12)

- **16, kết luận:** `The conclusion: answer each thing that was asked, in the order it was asked, giving each key result once, in **bold**. It agrees with the values above and gives any limit that changes its meaning. It does not list the inputs or the steps again, and a missing figure or a limit already named above is not named again.`
- **17:** `Within rule 5, a yes/no question gets a clear yes or no, in the conclusion. If the question asks how the business or a measure should be seen (strong, stable, useful), take a side: name the common measure you used, its figure and the level usually read as high or low, and let the verdict follow from that comparison. If the question names the measure, judge by that one; other facts may be added but do not turn the verdict. Only if the deciding figure is missing, say that instead.`

Đã qua bộ lọc lộ prompt (0 trên 3,256), prompt dài 1,377 từ. Chưa sửa cho b29 (mới thấy một lần) và b10.

## 8. Lượt 4 (23/12): prompt sau 12 chỗ sửa, Haiku 5.5 mức thấp, 24 lần trả lời

19 câu tiếng Anh và câu 3M tiếng Việt, đều đã có ở lượt 3. Hai câu `00499`, `00807` chạy 3 lần, còn lại một lần. 0 lượt gọi API. Mã: `haiku/build4.py`, `key4.json`, `answers/r4`, `trace/r4`. Các câu này được chọn vì liên quan tới chỗ vừa sửa, không phải mẫu ngẫu nhiên. Tác tử c10 viết đè bản nháp đầu của chính nó.

### 8a. Đúng sai trên cùng 19 câu tiếng Anh

| | Lượt 3 | Lượt 4 |
| :-- | --: | --: |
| Đúng | 12 | 16 |
| Kết luận đúng, số khác định nghĩa | 1 | 0 |
| Đoạn trích không có số cần, có nói rõ | 2 | 2 (c11, c15) |
| Sai | 4 | 1 (c23, `02419`) |

- `00499`: 3 trên 3 lần "No" (lượt 3: "Yes"). `00807`: 3 trên 3 lần "No" (lượt 3: "Yes"); hai lần tính 0.85, một lần 0.96 vì dùng công thức khác (có ghi công thức).
- `mdg_b03_011` (CVS): đã tìm thấy 859 gộp ở đoạn [10] và ghi 0.6 %; dòng kết luận vẫn lấy 0.5 % theo số ròng. `mdg_b18_001`: 16.9 %, khớp đáp án. Hai câu này không liên quan tới quy tắc vừa sửa và chỉ chạy một lần, nên có thể là dao động.
- Mức chuẩn ("khoảng 10 % trở lên là thâm dụng vốn") lấy từ kiến thức chung của mô hình, không có trong đoạn trích; c16 có ghi rõ điều đó, c04 và c17 thì không.

### 8b. Lặp ý (quy tắc 16)

Bản khai báo phá chỗ này: 3 trên 24 (c01, c14, c20); lượt 3 là 15 trên 31. Không bản nào còn nêu hai vế của quy tắc 16 là mâu thuẫn không giải được. Đọc tay vẫn thấy số thiếu bị nói lại (c11, c15) và câu 3M tiếng Việt kể lại nhiều (c01).

### 8c. Còn lỗi

| Lỗi | Câu | Nguyên nhân |
| :-- | :-- | :-- |
| Gán cả −1.7 cho khoản đặc biệt | c10, c01 (2 trên 2; lượt 3 không câu nào) | Năm 2021 đã có −1.4, nên khoản đặc biệt chỉ thêm −0.3; phần còn lại −1.4 là hoạt động thường xuyên. "weigh each item" quá mơ hồ. Đáp án FinanceBench cũng ghi chủ yếu do khoản một lần, nên không bị tính sai |
| "No" về Upjohn, không nhắc 700 triệu USD chi phí tách | c23 (2 trên 2 lượt) | Bản khai: có thấy, nhưng "left it out rather than guess" |
| Lộ công cụ: "calculated with the tool", "đã kiểm tra bằng máy tính" | c14, c01 | Phá quy tắc 5; lượt 3 không ghi nhận |
| Nhãn "Conclusion" | c04, c14, c18, c22 | Chỉ phần tính được có nhãn |

### 8d. Chữ đề xuất (KHÔNG dùng: chủ dự án bảo bỏ qua hai lỗi này, 23/12)

- **11**, thay câu "When explaining a change, weigh each item …": `When explaining a change, an item found in both periods explains only the difference between its two amounts, not its size in one of them; causes given with amounts must add up to the change or be called partial.`
- **17**, thêm cuối: `A no that rests only on the excerpts not mentioning something says so, and names any printed sign that points the other way.`

## 9. Lượt 5 (23/12): sửa hai lỗi trình bày, kiểm trên câu mới

Đếm trước khi sửa: nhãn "Conclusion" ở 20 trên 81 câu trả lời của Haiku (lượt 1 đến 4) và 16 trên 23 câu của DeepSeek (bản nháp): lỗi phổ biến. Nhắc tới công cụ tính: 3 trên 81, DeepSeek 0.

Chữ đã vào mã (2,126 test qua, prompt 1,391 từ, lọc lộ prompt 0 trên 3,256):
- **16:** `- The conclusion, as plain text with no label or heading: answer each thing …`
- **Tools:** `Never mention the tool in the answer; if the answer needs no calculation, leave out what it returned too.`

20 câu, mỗi câu một lần, không khai quy tắc: 10 câu từng bị nhãn, 10 câu bốc ngẫu nhiên (seed 23) mà prompt mới chưa gặp. Mã: `haiku/build5.py`, `key5.json`, `answers/r5`. 0 lượt gọi API.

- Nhãn: 0 trên 20. Nhắc công cụ: 0 trên 20. Khối dữ liệu hỏng: 0 trên 20.
- 10 câu cũ: 7 đúng, 2 thiếu số trong đoạn trích (có nói rõ), 1 sai theo đáp án (`02419`, nay có nhắc chi phí tách Upjohn).
- 10 câu mới: 8 khớp đáp án. `01902` (Best Buy): chọn nhóm có doanh thu lớn nhất, đáp án là nhóm tăng trưởng cao nhất (Entertainment, 9.0 %, có trong đoạn trích); câu hỏi hiểu được cả hai cách. `mdg_b04_011`: câu hỏi không nêu công ty, ghi chú của ứng dụng bảo chỉ trả lời cho Lockheed Martin, đáp án muốn hỏi lại người dùng. Prompt cũ với DeepSeek trên cùng 10 câu: 8 đúng (sai `mdg_b04_011` và `00215`).
- Đối chiếu đoạn trích, lượt 3 đến 5: 1,545 con số trong 75 câu trả lời; mã không tự tìm được nguồn cho 29 chỗ, tính lại tay đều đúng, không có số bịa.
- Còn lại: `00215` nêu lý do "network and wireless spectrum needs" mà đoạn trích không nói là nguyên nhân (một câu); câu 3M tiếng Việt nói kết quả hai lần; `mdg_b04_006` nhắc lại số thiếu.

**Đánh giá:** không còn lỗi phổ biến; dừng sửa prompt.

## 10. Chạy 350 câu bằng Haiku, đợt 1: câu e001 đến e050 (23/12)

Thứ tự 350 câu xáo ngẫu nhiên (seed 350), nên 50 câu này là mẫu ngẫu nhiên: 18 FinanceBench, 32 nhiều báo cáo. 3 câu ứng dụng tự trả lời (e018, e022, e042), 47 câu Haiku 5.5 mức thấp, mỗi câu một lần. 0 lượt gọi API. Mã: `haiku/build350.py`, `check350.py`, `key350.json`, `answers/full`. Tôi chấm tay theo đáp án và đoạn trích; bài cũ do gpt-6-luna chấm, nên hai cột dưới KHÔNG so được chặt (khác mô hình trả lời, khác người chấm).

| | Prompt mới, Haiku, chấm tay | Prompt cũ, DeepSeek, điểm chính thức |
| :-- | --: | --: |
| FinanceBench (18) | 15 | 13 |
| Nhiều báo cáo (32) | 29 | 29 |
| Tổng (50) | 44 | 42 |

Chấm khắt khe như luna thì e009 (nêu cả 75.0 % và 78.0 %, luna từng chấm sai câu trả lời giống vậy) và e003 có thể mất: 42 đến 44.

| Câu lệch đáp án | Chuyện gì | Loại |
| :-- | :-- | :-- |
| e004 Oracle ROA | Chia cho tổng tài sản cuối năm (8.8 %, 10.5 %, +1.7), có nói rõ; đáp án dùng bình quân (9.04 %, 11.15 %, +2.11). Đủ số để tính bình quân. Prompt cũ đúng | Chọn dạng công thức |
| e008 AES cổ tức / dòng tiền | Từ chối tính 2021 vì 401 nằm ở bảng riêng công ty mẹ [9]. Năm 2017 bảng công ty mẹ và bảng hợp nhất đều in 317, nên dùng được 401. Prompt cũ đúng | Quá thận trọng (quy tắc 10) |
| e011 không nêu công ty | Ghi chú của ứng dụng bảo chỉ trả lời Lockheed Martin | Thiết kế ứng dụng; prompt cũ cũng vậy |
| e014 3M quick ratio | "Không" đúng; 0.85 thay vì 0.96 (đáp án chỉ trừ hàng tồn kho) | Khác định nghĩa; prompt cũ cũng 0.85 |
| e032 CVS thâm dụng vốn | "Không", vì tài sản cố định 5.6 % tổng tài sản; đáp án "Có" theo ROA 1.82 %, dù chính nó ghi 5.6 % là thấp | Đáp án tranh cãi được; prompt cũ cũng lệch |
| e044 AES vòng quay hàng tồn | Đoạn trích không có hàng tồn kho | Thiếu dữ liệu; prompt cũ cũng vậy |

Đếm lỗi trên 47 câu: nhãn "Conclusion" 0; nhắc công cụ 0; số bịa 0 (14 câu có số mã không tự khớp, tính lại tay đều đúng). Khối dữ liệu cuối câu: 5 thiếu thẻ `<answer_meta>` (e006, e008, e033, e035, e044), 1 thừa rào mã (e001); các lượt Haiku trước 2 trên 101. DeepSeek với bản nháp prompt mới: 0 trên 18; prompt cũ: 12 trên 344 bỏ hẳn khối, 0 lần để lộ JSON. Nếu mô hình viết JSON không có thẻ thì `split_answer` không cắt, người dùng sẽ thấy dòng đó.

Lỗi nhỏ, mỗi loại 1 đến 2 câu: chép lại cả bảng trong lời kết (e005, e020); sai chính tả "Expresss" (e027); ghi sai tên mục nguồn (e037); nói không có số để xem xu hướng dù cột 31/12/2022 nằm cùng bảng (e014); thêm số mảng không hỏi (e021).

**Đánh giá:** không có lỗi nội dung nào lặp ở nhiều câu. Theo dõi ở đợt sau: chọn cuối năm hay bình quân (1 lần cuối năm; các câu ROA/ROE khác đều dùng bình quân), và từ chối vì khác phạm vi (1 lần). Chưa đề xuất sửa prompt.

## 11. Chạy 350 câu bằng Haiku, đợt 2: câu e051 đến e100 (23/12)

Cách chạy và chấm như mục 10, cùng prompt (dấu `0fb1c3aa47bace1e`). 21 FinanceBench, 29 nhiều báo cáo, không có câu nào do ứng dụng tự trả lời. 0 lượt gọi API.

| | Prompt mới, Haiku, chấm tay | Prompt cũ, DeepSeek, điểm chính thức |
| :-- | --: | --: |
| Đợt 2: FinanceBench (21) | 19 | 18 |
| Đợt 2: nhiều báo cáo (29) | 29 | 28 |
| Đợt 2: tổng (50) | 48 | 46 |
| Cộng hai đợt: FinanceBench (39) | 34 | 31 |
| Cộng hai đợt: nhiều báo cáo (61) | 58 | 57 |
| Cộng hai đợt: tổng (100) | 92 | 88 |

Hai cột không so chặt được (khác mô hình trả lời, khác người chấm). Chấm khắt khe như luna thì e097 có thể mất (nêu 982 xuống 969 nhưng không nêu 1.32 %, luna từng chấm sai câu trả lời giống vậy).

| Câu lệch đáp án | Chuyện gì | Loại |
| :-- | :-- | :-- |
| e060 Verizon quick ratio | Đoạn trích không có tổng nợ ngắn hạn; câu trả lời nói rõ thiếu số nào, không kết luận | Thiếu dữ liệu; prompt cũ tự thay bằng nợ vay, ra 2.91 và kết luận sai |
| e078 Pfizer Upjohn | 70 thay vì 77.78 | Chủ đề tài đã bảo bỏ qua; prompt cũ cũng 70 |

Hai lỗi theo dõi từ đợt 1 không lặp: bốn câu cần bình quân (e062, e069, e073, e093) đều dùng bình quân; không câu nào từ chối vì khác phạm vi.

Đếm lỗi trên 97 câu của hai đợt: nhãn "Conclusion" 0; nhắc công cụ 0; số bịa 0; thiếu thẻ `<answer_meta>` 7 (đợt 2: e054, e059); phép tính thừa khoảng 6 (e037, e043, e051 "1,500 − 0", e056, e068 "4 − 3 = 1", e083 cộng ba thương vụ); dẫn sai số đoạn trích 2 (e067 "8%" ghi [6], e096 câu chữ ghi [5]). `haiku/cite350.py`: 247 con số có kèm trích dẫn, 21 không khớp chữ; 20 là kết quả tính hoặc đổi đơn vị từ đoạn đó, 1 sai thật.

Lỗi nhỏ khác: e066 thêm một đoạn không ai hỏi ("not a figure for the year to date").

**Đánh giá:** không có lỗi nội dung lặp ở nhiều câu. Không đề xuất sửa prompt.

## 12. Chạy 350 câu bằng Haiku, đợt 3: câu e101 đến e150 (23/12)

Cách chạy và chấm như mục 10, cùng prompt (dấu `0fb1c3aa47bace1e`). 30 FinanceBench, 20 nhiều báo cáo; 1 câu ứng dụng tự trả lời (e138), 49 câu Haiku. 0 lượt gọi API.

| | Prompt mới, Haiku, chấm tay | Prompt cũ, DeepSeek, điểm chính thức |
| :-- | --: | --: |
| Đợt 3: FinanceBench (30) | 23 | 24 |
| Đợt 3: nhiều báo cáo (20) | 18 | 19 |
| Đợt 3: tổng (50) | 41 | 43 |
| Cộng ba đợt: FinanceBench (69) | 57 | 55 |
| Cộng ba đợt: nhiều báo cáo (81) | 76 | 76 |
| Cộng ba đợt: tổng (150) | 133 | 131 |

Hai cột không so chặt được (khác mô hình trả lời, khác người chấm).

| Câu lệch đáp án | Chuyện gì | Loại | Prompt cũ |
| :-- | :-- | :-- | :-- |
| e106 Boeing, nhóm trên 20 % doanh thu | Chỉ xét cách chia "Sales of products / services" (83.9 %, 16.1 %); ba mảng 39 / 35 / 26 % có trong đoạn trích mà không nhắc | Bỏ sót | Đúng (nêu cả hai cách) |
| e148 CVS số nhà thuốc | Lấy 9,655 cửa hàng thay cho "approximately 9,600 retail pharmacies": +2.5 % thay vì +3.12 %; có nói rõ | Chọn số khác cùng in trong báo cáo | Đúng |
| e128 Ulta chi phí lương | Nói đoạn trích không có, thay bằng SG&A (giảm); đoạn trích có câu "deleverage of store payroll and benefits due to wage investments", tức là tỷ lệ tăng | Bỏ sót | Cũng sai |
| e116 cash-to-income | Chia cho lợi nhuận ròng (1.25, 1.16), đáp án chia cho lợi nhuận hoạt động (1.10, 1.04); có nêu công thức, cùng kết luận | Khác định nghĩa | Cũng sai |
| e125 PayPal vốn lưu động | 12,416 đúng theo bảng cân đối (57,517 − 45,101); đáp án 1.6 tỷ | Đáp án tranh cãi được | Cũng sai |
| e144 J&J tăng trưởng EPS | 4.0 % so với 3.6 %, cùng một thước đo; đáp án so 3.5 % (thước đo loại tỷ giá) với 3.6 % | Đáp án tranh cãi được | Cũng sai |
| e127 General Mills CCC | Đoạn trích không có giá vốn; nói rõ thiếu | Thiếu dữ liệu | Cũng sai |
| e142 CVS kiện tụng | Hai trong ba vụ của đáp án (giá usual and customary, PBM) không có trong đoạn trích | Thiếu dữ liệu | Cũng sai |
| e135 Pfizer Upjohn | "Không" | Chủ đề tài bảo bỏ qua | Cũng sai |

Gộp 17 câu lệch của ba đợt: thiếu dữ liệu 4 (e044, e060, e127, e142); khác định nghĩa 3 (e004, e014, e116); đáp án tranh cãi được 3 (e032, e125, e144); bỏ qua theo yêu cầu 2 (e078, e135); bỏ sót điều có trong đoạn trích 2 (e106, e128); chọn số khác 1 (e148); quá thận trọng 1 (e008); thiết kế ứng dụng 1 (e011).

Đếm lỗi trên 146 câu của ba đợt: nhãn "Conclusion" 0; nhắc công cụ 0 (e116 "I will calculate it" là lời mời, không phải nhắc công cụ); số bịa 0; thiếu thẻ `<answer_meta>` 9 (đợt 3: e134, e147); phép tính thừa khoảng 9 (đợt 3: e134, e135, e139); dẫn sai số đoạn trích 2 (đợt 3: 0; 6 chỗ mã báo đều là kết quả tính).

Lỗi nhỏ của đợt 3: e147 ghi −111.8 % trong bảng rồi nói năm đó không có tỷ lệ tăng trưởng (tự mâu thuẫn); e124 cộng nhẩm 21.9 %, đúng là 22.0 %; e108 và e137 nói kết quả hai lần.

**Đánh giá:** không có lỗi nội dung lặp ở nhiều câu. Theo dõi: bỏ sót điều có trong đoạn trích (2 trên 146). Không đề xuất sửa prompt.

## 13. Kiểm nguyên nhân của e106 và e148 (23/12), quy tắc ghi trước khi chạy

Hai câu, mỗi câu 3 lượt với prompt mới (v6) và 3 lượt với prompt cũ (v5), cùng đoạn trích, cùng Haiku 5.5 mức thấp, tên đề trung tính r01 đến r12 (`haiku/build_recheck.py`, `key_recheck.json`). 0 lượt gọi API.

- e106 đúng khi: nêu ba mảng kinh doanh (39 / 35 / 26 %) là trên 20 %.
- e148 đúng khi: dùng 9,600 và 9,900, tăng khoảng 3.1 %.
- Kết luận từng câu: prompt cũ đúng từ 2 trên 3 và prompt mới đúng nhiều nhất 1 trên 3: do prompt. Cả hai đúng nhiều nhất 1: do mô hình. Còn lại: ngẫu nhiên hoặc chưa kết luận được.

**Kết quả (12 lượt, 0 lượt gọi API).**

| | Prompt cũ (v5) | Prompt mới (v6) | Kết luận theo quy tắc |
|---|--:|--:|---|
| e106 (nêu ba mảng trên 20 %) | 3/3 | 2/3 | chưa kết luận được |
| e148 (dùng 9,600, tăng 3.1 %) | 0/3 | 1/3 | do mô hình, không do prompt |

- e106: tính cả lượt ở đợt 3 thì prompt mới bỏ sót 2 trên 4 lượt, prompt cũ 0 trên 3. Nghiêng về prompt nhưng số lượt quá ít. Lượt r03 (v5) chỉ nêu ba mảng ở phần ghi chú, kết luận vẫn ghi "chỉ có sales of products"; lượt r11 (v6) nêu ba mảng như cách hiểu thứ hai.
- e148: cách tính 9,655 thành khoảng 9,900 (+2.5 %) cũng hợp lý: cả hai con số gồm cửa hàng riêng và nhà thuốc trong Target (2019: 8,170 + 1,725 = 9,895). 9,600 chỉ là số nhà thuốc. Đáp án tranh cãi được.
- Trình bày, 6 bài mỗi prompt: xem bảng đếm trong báo cáo; v6 có một hàng thừa (r02, mạng lưới 68,000 nhà thuốc) và một câu sai chữ (r05, "minimum-based estimate", đúng ra 40 % là mức tối đa).
- Không đề xuất sửa prompt.

## 14. Đợt 4: câu 151–200 (23/12), 50 câu, 0 lượt gọi API

Cùng prompt (`0fb1c3aa47bace1e`), Haiku 5.5 mức thấp, tôi đọc và chấm tay từng câu, câu lệch đối chiếu với đoạn trích và bài cũ.

| | Prompt mới (Haiku, chấm tay) | Prompt cũ (DeepSeek, điểm chính thức) |
|---|--:|--:|
| Đợt 4 | 44 (FinanceBench 21/25, nhiều báo cáo 23/25) | 44 (21/25, 23/25) |
| Cộng 200 câu | 177 (78/94, 99/106) | 175 (76/94, 99/106) |

Đúng lại so với bài cũ: e154, e157. Sáu câu lệch:

| Câu | Loại | Chi tiết | Bài cũ |
|---|---|---|---|
| e151 American Express, biên lợi nhuận gộp | bỏ sót yêu cầu của câu hỏi | chỉ nói "không tính được", không nói chỉ số này không phù hợp với công ty thẻ và vì sao; chuyển sang biên lợi nhuận ròng | đúng |
| e199 PepsiCo / J&J, vòng quay tài sản cố định | khác định nghĩa | dùng số dư cuối năm (4.50 / 3.68), đáp án dùng bình quân đầu và cuối năm (4.65 / 3.76); hai số dư đều có trong đoạn trích | đúng |
| e159 Boeing, khách hàng chính | đoạn trích thiếu | không có "40 %" và "commercial airlines" trong đoạn trích; ngoài ra viết vụng "khách hàng chính là United States" | sai |
| e182 Oracle, theo mảng | đoạn trích thiếu | không có 11,713 và 16,989 của FY2021; có nói rõ là thiếu | sai |
| e194 3M, mảng kéo lùi | đoạn trích thiếu | chỉ có Health Care; có nói rõ là thiếu | sai |
| e169 JPMorgan, mỗi cổ phần | đáp án tranh cãi được | 82.31 đúng bằng "Book value per share" in trong báo cáo; đáp án lấy 66.56 (giá trị sổ sách hữu hình) | sai |

- Số dư cuối năm thay vì bình quân: lặp lại lần hai (e004, e199). Có 5 câu mà câu hỏi không cho công thức và đoạn trích có đủ hai số dư (e004, e017, e069, e152, e199): 2 câu dùng cuối năm, 3 câu dùng bình quân. Cả hai câu đều có nói mình dùng số nào.
- Bỏ sót cách chia khác (như e106): không gặp lại.
- e191 thêm một tỷ lệ sai không tính bằng công cụ ("khoảng 2.7 lần" so với nhóm còn lại; đúng ra 2.80 lần). Kết luận chính vẫn đúng.
- Trình bày: nhãn "Conclusion" 0, nhắc công cụ 0, thiếu thẻ 1 (e168), dẫn sai số 0. Lặp lại kết quả hai lần: e171, e187. Câu thừa: e162 (giải thích dòng tồn kho), e166 (cộng, bảng rồi kết luận cùng một số).
- Không đề xuất sửa trong đợt này.

## 15. Đợt 5: câu 201–250 (23/12), 50 câu, 0 lượt gọi API

Cùng prompt (`0fb1c3aa47bace1e`), Haiku 5.5 mức thấp, tôi đọc và chấm tay từng câu, câu lệch đối chiếu với đoạn trích và bài cũ.

| | Prompt mới (Haiku, chấm tay) | Prompt cũ (DeepSeek, điểm chính thức) |
|---|--:|--:|
| Đợt 5 | 42 (FinanceBench 10/15, nhiều báo cáo 32/35) | 41 (9/15, 32/35) |
| Cộng 250 câu | 219 (88/109, 131/141) | 216 (85/109, 131/141) |

Đúng lại so với điểm cũ: e208 (bài cũ tính nhầm +32.7 %, đúng là +48.5 %), e216 (bài cũ không trả lời dứt khoát), e248 (bài cũ bị trừ vì thiếu mức tăng 9.38 % mà câu hỏi không hỏi; nội dung hai bài như nhau, nên đây là chấm nặng tay chứ không phải prompt mới tốt hơn). Tám câu lệch:

| Câu | Loại | Chi tiết | Bài cũ |
|---|---|---|---|
| e203 Lockheed, đơn hàng tồn | đáp án tranh cãi được | kết luận chính 94.8 → 144.0 tỷ (+51.9 %) theo quy tắc 7 (cùng mục in hai giá trị thì lấy báo cáo sau); số của đáp án 99.6 → 144.0 (+44.6 %) có trong bài nhưng là số phụ. Chênh 4.8 tỷ bằng đúng mảng IS&GS sắp bán, đoạn trích có mà bài không nói | đúng |
| e221 Costco / Walmart, xếp hạng từng báo cáo | ghi chú của ứng dụng sai | ghi chú bảo chỉ trả lời cho Costco FY2019 và Walmart FY2015; Haiku làm theo nên thiếu Costco FY2015 (113,666, có trong đoạn trích [1]) | đúng |
| e205 American Water, tổng đầu tư | bỏ sót thông tin có trong đoạn trích | đoạn trích ghi "invested $2.0 billion" (2018) và "$1.9 billion" (2019); bài lấy dòng chi mua tài sản cố định 1,586 / 1,654 và bỏ trống tỷ trọng 2019 | sai |
| e229 PepsiCo, kiện tụng | đoạn trích thiếu | mục "Legal Proceedings" chỉ có ở mục lục; có nói rõ | sai |
| e234 MGM, Adjusted EBIT | không tự suy ra (sửa lại, xem mục 16) | báo cáo không in Adjusted EBIT, nhưng đoạn trích [1] có đủ số để tính (−1,935,362 nghìn); bài đưa số gần nhất theo tên thật (lợi nhuận hoạt động, 2.42 lần) | sai |
| e201 Boeing, thuế suất | đáp án sai dấu | báo cáo in (0.6)% và 14.7%; đáp án ghi 0.62 % và −14.76 % | sai |
| e233 Amcor, hệ số thanh toán nhanh | khác định nghĩa | tiền + phải thu: 0.53 → 0.57; đáp án lấy tài sản ngắn hạn trừ hàng tồn: 0.67 → 0.69; cùng kết luận "tăng" | sai |
| e243 Corning, vốn lưu động | khác định nghĩa | 2,278 đúng bằng số báo cáo in; đáp án 831 chỉ tính các khoản hoạt động; cùng kết luận "dương" | sai |

- Số dư cuối năm thay vì bình quân: không lặp lại. e202 (Costco, vòng quay hàng tồn) là câu thứ sáu mà câu hỏi không cho công thức; bài tự dùng bình quân, đúng. Cộng dồn: 2 trên 6 câu dùng cuối năm.
- Bỏ sót thông tin có trong đoạn trích: thêm e205, cộng dồn 3 trên 246 câu (e106, e128, e205). Bài cũ cũng bỏ sót ở e205.
- Trình bày: nhãn "Conclusion" 0, nhắc công cụ 0, thiếu thẻ 1 (e237, cộng dồn 11 trên 246), dẫn sai số 0. Phép tính thừa: e218 và e239 (4 − 5 = −1), e209 (cùng tỷ lệ in hai dòng). Câu thừa: e204, e216, e248. Lặp kết quả: e237. Lỗi gõ: e207 "Foot Losker"; e205 dấu in đậm bị vỡ.
- Đợt này không có lỗi nội dung nào chung cho nhiều câu.
- Không đề xuất sửa prompt trong đợt này. e221 là việc của phần chọn báo cáo (không có năm thì mặc định kỳ mới nhất, kể cả khi câu hỏi nói "each filing"), không phải của prompt trả lời.

## 16. Chín câu "đoạn trích thiếu": thông tin mất ở đâu (23/12), 0 lượt gọi API

Lần từng thông tin qua PDF gốc, bản đọc PDF, vòng tìm đầu (20 đoạn), bộ chấm lại, rồi khâu chọn (6 đoạn cho câu một báo cáo, 13,000 token cho câu nhiều báo cáo). Câu FinanceBench: chạy lại vòng tìm đầu bằng `haiku/trace_missing.py`; thứ hạng đầu tiên của trang bằng chứng khớp số đã lưu ở cả 8 câu. Câu e182: `versions/02_multi_doc/score_trace`.

- **PDF gốc có đủ 9/9, bản đọc PDF giữ đủ 9/9.** Không câu nào do đọc PDF.
- **e234 xếp nhầm nhóm:** đoạn cần nằm ngay ở [1], đã đưa cho mô hình. Adjusted EBIT = Adjusted EBITDAR 3,497,254 − tiền thuê 1,950,566 − khấu hao 3,482,050 = −1,935,362 nghìn, âm như đáp án. Vậy còn 8 câu thật sự thiếu.

| Câu | Đoạn cần | Vòng tìm đầu | Bộ chấm lại | Mất ở |
|---|---|--:|---|---|
| e044 AES, tồn kho | bảng cân đối, tr. 130 | 58 | không được chấm | vòng tìm đầu |
| e060 Verizon, nợ ngắn hạn | bảng cân đối, tr. 56 | 46 | không được chấm | vòng tìm đầu |
| e127 General Mills, giá vốn | bảng kết quả kinh doanh, tr. 53 | 37 | không được chấm | vòng tìm đầu; ba câu tìm con chỉ hỏi tồn kho, phải thu, phải trả, không câu nào hỏi giá vốn (khi để bước này suy nghĩ thì có, và đủ bằng chứng) |
| e159 Boeing, khách hàng | tr. 8, 10, 14 | 40, 28, 93 | không được chấm | vòng tìm đầu |
| e229 PepsiCo, kiện tụng | Item 3, tr. 26 | 81 | không được chấm | vòng tìm đầu; mục này ngắn, nằm chung đoạn với bảng nhà máy (Item 2) |
| e142 CVS, kiện tụng | tr. 173 | 7 | 0.024, thứ 12 trong 20 | bộ chấm lại cho điểm thấp |
| e194 3M, tăng trưởng nội tại | tr. 25 | 4 | 0.646, xuống thứ 7 | chỉ lấy 6 đoạn, hụt đúng một bậc |
| e182 Oracle, theo mảng | FY2021 tr. 49 | 2 | 0.996 | hết 13,000 token (đã dùng 12,354, đoạn cần 961) |

- Vòng tìm đầu 5, bộ chấm lại 1, khâu chọn 2. Ba trong năm câu đầu là không tìm ra bảng báo cáo tài chính chính.
- Đã thử trong TRIED.md: TK-63 (bản đồ báo cáo tài chính, chủ đề tài đã bỏ 23/12 vì quá fitted) nhắm đúng e044, e060, e127; TK-16 (số đoạn linh hoạt, dương, chưa làm) lấy được e194 vì 0.646 lớn hơn 50 % điểm cao nhất 0.994. Phần tìm kiếm đang đóng băng, không đề xuất sửa ở đây.

## 17. Chạy lại từng quy tắc (23/12/2026)

- **Lỗi bố trí:** tệp luật chấm (có đáp án mong đợi) nằm trong thư mục làm việc; 26/43 lượt đã mở và bị loại. Dò lại nhật ký 246 lượt của lô 250 câu: 0 lượt thấy đáp án (6 lượt thấy mã `build350.py`/`check350.py`, không có giá trị đáp án). Số 219/250 giữ nguyên.
- **Quy tắc 9 (e004, e199):** bản sửa đúng 4/4 lượt sạch (e004 2/2, e199 2/2; mỗi câu thiếu 1 lượt so với luật 3/3). Nền: e004 0/3, e199 0/1. Trong 7 câu không cho công thức mà có tỷ số số cả năm / số dư, Haiku dùng bình quân 5, cuối năm 2: cùng loại câu, hai cách tính.
- **Quy tắc 10 (e008):** nền 0/3, bản sửa 1/3 (s31 đúng; q11, q27 vẫn dùng số công ty mẹ). Theo luật viết trước: **không phải do quy tắc 10**. Nguyên nhân: đoạn AES_2021_10K_chk_0201 (tr. 134, cổ tức hợp nhất 401) hết chỗ ở khâu chọn.
- **Khâu chọn nhiều báo cáo**, phát lại từ điểm đã lưu, 187 câu, bộ chấm chính thức (`versions/09_first_stage/multi_doc_select/`): gốc 169; bỏ lượt câu hỏi gộp 170 (+1 e008/−0); bỏ qua đoạn không vừa 169; nhường lượt khi trùng 166 (+0/−3); gộp hết rồi lấy theo điểm 167 (+3/−5); gộp theo báo cáo 170 (+4/−3).
- Tệp luật, khóa, câu trả lời sạch: `haiku_rerun_meta/`.

## 18. Quy tắc 9 bản thu hẹp và khâu chọn nhiều báo cáo (23/12/2026)

- **Quy tắc 9, bản thu hẹp** (chỉ tỷ suất sinh lời và số vòng quay): 10/10 lượt đúng, mỗi câu 1 lượt, không lượt nào mở tệp ngoài. 2 câu từng sai, 5 câu đang đúng, 3 câu mới (nợ / EBITDA dùng số cuối năm 4.65; chỉ có số cuối kỳ 12.62; công thức do câu hỏi cho 11.66). Chưa đưa vào mã, chờ duyệt.
- **Đã bỏ lượt câu hỏi gốc trên cả n file** (chủ đề tài quyết 23/12): cờ `MULTIDOC_QUESTION_LANE_ALL=False`; các bản v2–v4 trong `versions/` bật lại cờ để chạy lại được.
- **Đoạn có ích theo hạng trong lượt** (có ích = chứa trang bằng chứng của đáp án, là mức thấp nhất): câu tìm con 61 / 19 / 10 / 6 / 3 %, câu hỏi gốc 40 / 27 / 12 / 5 / 6 %. Trong các đoạn gửi đi: 482/2,801 = 17 %.
- **Chỉ lấy k đoạn đầu mỗi lượt** (gốc 170/187): 1 → 98; 2 → 133; 3 → 156; 4 → 168; 5 → 169; 6 → 170 (token −4 %).
- **Gộp rồi xếp theo câu hỏi gốc:** 142 (+3/−31); giữ 2 đoạn đầu mỗi lượt rồi gộp 161 (+3/−12); giữ 3: 167 (+3/−6). **Lọc theo câu hỏi gốc** từ hạng 3 hoặc 4: 164–168, không câu nào được thêm. Chỉ dùng điểm sản phẩm đã có; 2,118 cặp thiếu chưa chấm.

## 19. Còn cách chọn đoạn nào tốt hơn không (23/12/2026, chỉ dùng điểm đã lưu)

- **Trần của khâu chọn:** hôm nay 170/187; chọn hoàn hảo trong các đoạn đã qua ngưỡng: 175; trong 15 đoạn đã chấm mỗi lượt: 181.
- **Cắt ở chỗ điểm rơi mạnh nhất** (Adaptive-k, SAGE), giữ ít nhất 1/2/3/4 đoạn: 163 / 169 / 168 / 166. **Ưu tiên đoạn nhiều lượt cùng tìm ra:** 169–170. **Chia chỗ khác nhau cho câu tìm con và câu hỏi gốc:** 160–169.
- **Nới trần token** 13,000 → 14,000 / 15,000 / 16,000: 173 / 174 / 174 (+4/−0), token +5 / +9 / +13 %. Trong 4 câu được thêm, 3 câu đã được chấm đúng từ trước.
- **Đoạn thừa không đi cùng câu trả lời sai** (bản sản phẩm 04/12, câu đủ bằng chứng): nhóm ít đoạn có ích nhất đúng 52/56, nhóm giữa 52/56, nhóm nhiều nhất 50/57.

## 20. Prompt ngắn, 40 câu (23/12/2026)

Luật viết trước: `RULE_PROMPT_NGAN.md`. Bản ngắn: `prompt_ngan_nhap.txt`. Câu trả lời: `haiku/answers/short/`, khóa `haiku/key_short.json`, đếm bằng `haiku/stats_short.py`, xem cạnh nhau bằng `haiku/show_short.py`.

- **Đúng 29/40** (v6: 26). Nhóm lệch 5/12: e004, e199 (v6 cũng đúng), thêm e106 (nêu cả ba mảng, nhưng câu đầu vẫn nói chỉ một nhóm vượt 20 %), e151, e205. Nhóm thiếu dữ liệu 0/4, đều nói thiếu và không bịa. Nhóm đang đúng 20/20. Tiếng Việt 4/4, viết hoàn toàn bằng tiếng Việt, số kiểu tiếng Anh.
- e233 không tính là đúng: kết luận 0.53 → 0.57, còn 0.67 → 0.69 của đáp án chỉ là dòng đối chiếu.
- **Không đạt điều 2:** p05 (e044) chép một dòng giải thích của khối dữ liệu ("partial = a needed figure…") ra sau thẻ; v6 0/246. Dòng này có ở cả hai prompt. Thiếu thẻ 3/40 (ngưỡng 4).
- **Không đạt điều 3:** nhãn "Conclusion" 20 câu (v6 1); thông tin không ai hỏi 21 câu (v6 6), gồm p02 p03 p08 p10 p11 p12 p14 p17 p19 p22 p23 p24 p25 p26 p27 p29 p31 p32 p33 p38 p40; số tự nhẩm p01 p08 p10 p20 p27 p32 p38 (v6 2), trong đó sai p10 (63.58, đúng là 63.59) và p38 ("about eleven times", đúng là 11.8).
- Dưới ngưỡng: khớp năm tài chính của Ulta 2 câu (p17, p21: nói đoạn trích không có FY2023); p37 (3M) kết luận "Yes, reasonably healthy" với 0.85 dưới mức 1.00; trích dẫn sai số p03, p26.
- **Nguyên nhân:** hỏi lại 7 tác tử sau khi đã nộp (lời tự kể, chỉ là gợi ý). Đoạn thừa: quy tắc 7 bỏ mất điều kiện "nếu câu hỏi xin nhận định", và cụm "how a level is usually read" ở quy tắc 1. Nhãn: quy tắc 6 thiếu câu "Calculation là phần duy nhất có nhãn" của v6.
- Độ dài trung bình 175 từ (v6 123). Prompt 739 so với 1,701 token (cl100k).
- Chọn câu lệch vì v6 đã sai một lần, nên chênh 3 câu chưa chứng minh bản ngắn đúng hơn.

## 21. Câu e251 đến e350, và tổng 350 câu (23/12/2026)

Luật viết trước: `RULE_251_350.md`. Haiku 5.5 mức thấp, 98 lượt, 0 lượt gọi API; e289 và e329 do ứng dụng tự trả lời. Chấm tay từng câu cạnh đáp án, câu lệch tra lại trong đoạn trích.

| | Prompt mới (Haiku, chấm tay) | Prompt cũ (DeepSeek, điểm chính thức) |
|---|--:|--:|
| 100 câu này | 91 (38/41 FinanceBench, 53/59 nhiều báo cáo) | 84 (35/41, 49/59) |
| **350 câu** | **310 (126/150, 184/200)** | 300 (120/150, 180/200) |

Hai cột khác mô hình trả lời và khác người chấm, nên không được đọc là "+10 câu". Câu 1–250 chạy với prompt thiếu một câu ở quy tắc 9.

| Câu lệch | Loại | Chi tiết |
|---|---|---|
| e256 | ghi chú ứng dụng | đoạn trích [3] có sẵn 2.1 tỷ của Lockheed; ghi chú chỉ kể Activision và Boeing nên mô hình nói Lockheed "không được chọn" |
| e260 | bộ chấm lại cho điểm thấp | đoạn có 55.1 triệu cổ phiếu Boeing: hạng 13 vòng đầu, bộ chấm lại cho 0.002 nên bị cắt. Mô hình nói rõ là thiếu |
| e301 | bộ chấm lại cho điểm thấp | bảng cân đối Activision: hạng 16 vòng đầu, 0.272, hạng 10 sau khi chấm lại, chỉ lấy 6 (lấy 7 cũng chưa tới). Mô hình nói rõ là thiếu |
| e278 | đọc nhầm năm | đoạn FY2017 ghi "approximately 190", đoạn FY2018 gần y hệt ghi "over 1,400"; mô hình ghép 1,400 vào FY2017 |
| e339 | có trong đoạn nhưng bỏ sót | hỏi khu vực địa lý; mô hình nêu 7 nước lớn nhất, bỏ danh sách vùng nằm ngay đoạn trên |
| e276, e347 | công thức khác, vẫn chuẩn | tổng tài sản / vốn cuối kỳ (đáp án: bình quân); lãi hoạt động / lãi vay (đáp án: lãi trước thuế cộng lãi vay) |
| e314 | chọn dòng khác | −1.42 % theo lãi ròng hợp nhất, nêu kèm −1.53 % theo phần của cổ đông (đáp án −0.02) |
| e280 | đáp án tranh cãi | 1,677 → 1,949 là +16.2 %; đáp án tính từ số làm tròn 1.7 và 1.9 tỷ nên ra 11.76 % |

- **Công thức người dùng đưa trong câu hỏi: 14 câu, 0 câu làm trái.** 11 câu khớp; e127, e301 thiếu số; e314 đúng công thức, khác dòng lãi.
- **Câu đúng nhưng có một câu thêm sai hoặc không có nguồn: 4/98.** e267 ("vẫn thấp hơn nhiều so với FY2020" trong khi FY2020 là −9.7 %), e294 (bịa lý do biên giảm), e299 (tự định nghĩa khách hàng), e322 (nêu lý do vốn giảm, đoạn trích không nói). Cả bốn nằm ở câu không ai hỏi.
- Ghi chú ứng dụng, đếm bằng mã trên cả 350 câu: 7 câu có đoạn trích từ nhiều báo cáo hơn số ghi chú kể (e072 e221 e228 e256 e303 e323 e333). Kể thiếu báo cáo câu hỏi cần: e221, e228, e256, e333 (và e011, thuộc mẫu ghi chú khác). Sai đáp án: e011, e221, e256.
- Trình bày: nhãn "Conclusion" 0 ("Answer" 1, e294); thiếu thẻ e299 e310 e336 (cộng dồn 14/344); rào mã thừa e262 e295 e310 e328; không gọi công cụ e274; tự nhẩm e343 (căn bậc hai: `calculate` chỉ có + − * / nên không tính được CAGR).
- 20 câu niêm phong nằm trong đợt này: từ nay không còn câu nào chưa xem.

## 22. Bỏ hẳn ba câu ghi chú, chạy lại (23/12)
Ba câu bỏ: "The question is about these sources…", "Assumed: …", "End the answer with…". Bài ở `haiku/answers/notes/` (34) và `haiku/answers/notes2/` (12), quy tắc ở `RULE_BO_GHI_CHU.md`.
- Nhóm A (sai vì ghi chú): e221 đúng 3/3, e256 đúng 3/3.
- Nhóm B và C (28 câu trước đây đúng): 26 đúng, 2 lệch là e305 (mẫu số là doanh thu thuần) và e322 (vốn chủ của cổ đông công ty mẹ).
- 12 lượt kiểm nguyên nhân: e305 lệch 1/3 khi có ghi chú, 0/3 khi không. e322 lệch 1/3 ở cả hai bên. Hai câu dao động sẵn, không do bỏ ghi chú.
- Điều 2 của quy tắc gốc (nhiều nhất 1 câu lệch) bị vượt ở lượt đầu. Điều kiện kiểm nguyên nhân được viết sau khi thấy lượt đầu, nên phải nói rõ khi trích dẫn.
- Không câu nào lẫn công ty hoặc năm. Câu kết "If this is not what you meant…" hết ở cả 5 câu.
- Còn lại: ghi chú "requested years… and say so" (giữ trong lần thử này) sinh câu mở đầu thừa ở e254, e288, e343. e343 còn viết "as the note asks", tức lộ ghi chú nội bộ.
- Đoạn trích của Boeing (e256) không in đơn vị, nên bài ghi "$387 as printed" là đúng với nguồn.
- Chưa thử: câu không nêu năm khi sổ có nhiều báo cáo của cùng công ty. Đây là trường hợp ghi chú "lấy kỳ mới nhất" có ích thật.

## 23. Câu không nêu năm, có và không có ba ghi chú (23/12, 24 lượt)
Quy tắc: `RULE_KHONG_NEU_NAM.md`. Bài: `haiku/answers/noyear/`. 4 câu (Costco, Lockheed, eBay, J&J tiếng Việt), mỗi câu 3 + 3 lượt.
- Đúng số của kỳ mới nhất, có ghi năm: có ghi chú 12/12, không ghi chú 12/12 (y05 chỉ liệt kê ba năm, không chỉ ra năm mới nhất: đúng ở mức thấp nhất).
- Nêu thêm số của kỳ không được hỏi: có ghi chú 0/12, không ghi chú 12/12. Hỏi lại "năm nào": 0/12 và 8/12.
- Câu thừa "If this is not what you meant…": có ghi chú 11/12, không ghi chú 0/12.
- Theo quy tắc: **cần thêm lại** thông tin "kỳ mới nhất".
- Nguyên nhân: luật 21, câu cuối "If the question needs one company or period and several fit, answer for each and ask which one is meant". Nó ngược với dòng hiện cho người dùng ("lấy kỳ mới nhất"). Ghi chú trước đây che mâu thuẫn này.
- Đề xuất (chưa thử, chưa duyệt), thay câu đó bằng: "If the question needs one company and several fit, answer for each and ask which one is meant. If it needs one period and names none, answer for the latest period in the excerpts, name that period, and do not list other periods or ask which one is meant."
- Lần thử tiếp đề xuất, không ghi chú: 4 câu trên × 3, và e221 × 3, e333 × 3 (hai câu mà ghi chú cũ hiểu nhầm là "không nêu năm").
- **Chốt (23/12):** liệt kê mọi năm rồi hỏi muốn năm nào là chấp nhận được, miễn đúng cặp số và năm. Luật 21 giữ nguyên, bỏ câu đề xuất ở trên và 18 lượt thử.

## 24. Sửa ghi chú trong mã và thử bỏ câu "ghi chú thắng luật" (23/12, 24 lượt)
**Mã đã sửa (chưa commit), 2,132 kiểm thử đạt, 0 lượt gọi API:**
- `target_scope.py`: bỏ ghi chú "The question is about these sources", "Assumed/State the assumption", câu đóng "If this is not what you meant". Giữ ghi chú khớp năm tài chính.
- Dòng hiện cho người dùng: hết chữ "Giả định". Công ty không được nêu năm, hoặc năm hỏi không khớp báo cáo nào, thì dòng này liệt kê mọi báo cáo đã chọn của công ty đó.
- `input_policy.py`: ghi chú năm trước bỏ "and say so".
- Đối chiếu 350 câu, mã cũ và mã mới: báo cáo được chọn, nút chọn báo cáo khác không đổi câu nào. Câu có ghi chú do phần này sinh ra: 267 → 0. Dòng hiện có "Assumed": 27 → 0. Dòng hiện đổi 28 câu: 21 câu chỉ mất phần "Assumed", 7 câu đổi danh sách báo cáo.
- **Câu trả lời thật có thể đổi:** cả prompt v5 đang chạy cũng nhận ít ghi chú hơn ở 267 câu này. Chưa đo trên DeepSeek.

**Thử bỏ câu ưu tiên.** Quy tắc `RULE_BO_CAU_UU_TIEN.md`, bài `haiku/answers/priority/`, 12 câu, 1 + 1 lượt:
- Đúng/sai giống nhau ở cả 12 câu. e008 hai bên cùng thiếu (đoạn trích không có cổ tức hợp nhất 2021), 11 câu còn lại cùng đúng.
- Không câu nào không theo ghi chú đúng. Không câu nào hỏi lại công ty (5/5 hai bên).
- Theo quy tắc: **bỏ được**. Giới hạn: mỗi câu 1 lượt, chỉ Haiku.
- Lỗi nhỏ còn lại: ghi chú "The selected reports do not show FYxxxx" sai ở e241 (2014 là tên kế hoạch) và thừa ở e108, e250, e345 (đã có ghi chú "không có báo cáo của X"). Nó gây câu mở đầu thừa ở e241 bên bỏ, và câu "Walmart FY2018 cũng không có" ở e250 cả hai bên. 4/350 câu, chưa sửa.
- p09 thiếu thẻ `<answer_meta>` quanh dòng dữ liệu cuối (1/24).

## 25. Xóa câu ưu tiên trong mã, kiểm lại toàn văn (23/12)
- Đã xóa đúng câu đã duyệt khỏi `SYSTEM_V6`; v5 vẫn là mặc định. 2,133 kiểm thử đạt.
- Đọc lại 21 luật: các luật trỏ đến nhau (8 → 10, 17 → 5) đều đúng.
- So bản hiện tại với bản đã chạy 350 câu: 250 câu đầu khác 2 câu chữ (câu số dư bình quân ở luật 9 thêm sau, câu ưu tiên bỏ sau), 100 câu cuối khác 1 câu chữ (câu ưu tiên). Hai chỗ đã thử riêng.
- Các ghi chú trong 350 câu là bản cũ; bản ghi chú mới thử riêng 34 + 12 + 24 lượt.
- Chưa đo: DeepSeek với bản này.
- **Thiếu:** tiếng Việt mới có 11 lượt; bộ 350 câu không có câu tiếng Việt nào.

## 26. 12 câu tiếng Việt với prompt hiện tại (23/12, 12 lượt)
Quy tắc: `RULE_TIENG_VIET.md`. Bài: `haiku/answers/vi/`, khóa `haiku/key_vi.json`.
- **Đúng 12/12** cạnh đáp án và đoạn trích. Số kiểu Anh 12/12, thẻ `<answer_meta>` 12/12, short_answer tiếng Việt 12/12, không câu nào hỏi lại công ty (v01), thiếu báo cáo nói ngay câu đầu (v10).
- **Tiếng Anh thừa, 3 câu:** v02 trích nguyên câu "Our strong start to the year"; v05 "Các excerpt không nêu lý do", "In millions"; v12 "Net income" không có nghĩa tiếng Việt.
- **Câu thêm sai, 2 câu:** v11 "kết thúc cách nhau khoảng một tháng" (31/05/2023 và 30/06/2022: cách 11 tháng); v12 "JPMorgan cao hơn vì doanh thu ròng đã trừ chi phí lãi" (đoạn trích không nêu nguyên nhân).
- **Nói "không nêu lý do" khi không ai hỏi, 1 câu:** v05. v02 cũng có câu lưu ý cuối thừa, và phần "Cách tính" không cần cho câu hỏi vì sao.
- Bản tiếng Anh e270 cũng sai y hệt chỗ "one month apart": lỗi này không do tiếng Việt, và số "4/98 câu có câu thêm sai" ở mục 21 đếm thiếu ít nhất câu này.
- Theo quy tắc: **chưa chốt** (đạt phần đúng/sai, không đạt phần lỗi lặp lại). Đề xuất sửa một câu trong LANGUAGE_VI_V6, chờ duyệt; lỗi câu thêm sai đã có luật 12 và 16, không thêm luật.

## 27. Tiếng Việt lượt 2, sau khi sửa một câu (23/12, 12 lượt)
Sửa trong LANGUAGE_VI_V6 (chủ dự án duyệt, đổi "đoạn trích" thành "tài liệu"): "Give every line item its Vietnamese name, with the printed name in brackets the first time if it helps. Translate quotations, and call the sources "tài liệu", never "excerpt" or "đoạn trích"." 2,134 kiểm thử đạt. Bài: `haiku/answers/vi2/`, khóa `haiku/key_vi2.json`.
- **Đúng 12/12.** v07 sát mức: dùng 838 (lãi vay thuần) cho 2015 và 3,035 cho 2019, có nói chưa hoàn toàn so sánh được; mức tăng 0.6 điểm khớp đáp án. Số 859 cùng loại có trong tài liệu mà không dùng; bản tiếng Anh cũng tính bằng 838 nhưng có nêu thêm 859.
- **Tiếng Anh thừa: 3 → 1** (v07 viết "Interest expense, net", "số net" ngoài ngoặc). Nói "excerpt" hoặc "đoạn trích": 0/12.
- Câu thêm sai hoặc không chuẩn: 2 câu (v09 "khoảng 0.8 điểm", đúng là 0.7; v12 gọi doanh thu Microsoft là "doanh thu gộp"). Câu mở đầu thừa: v02 (lặp kết luận), v08.
- Theo quy tắc lượt 2: **đạt, chốt được phần tiếng Việt**. Chưa đo trên DeepSeek.

## 28. "the documents" thay cho "the excerpts" (23/12, 10 lượt tiếng Anh)
Quy tắc: `RULE_DOCUMENTS.md`. Bài: `haiku/answers/documents/`, khóa `haiku/key_documents.json`. Câu thêm vào cuối luật 14: Call the sources "the documents", never "the excerpts". 2,134 kiểm thử đạt.
- Nói "excerpt" với người dùng: 10/10 trước, **0/10** nay.
- Đúng/sai không đổi ở cả 10 câu: 9 đúng; d04 (e260) vẫn thiếu số cổ phiếu Boeing mua lại cả năm 2016 vì đoạn đưa vào không có, có nói rõ là thiếu.
- Lỗi khác: d08 thiếu thẻ `<answer_meta>`; d07 mở đầu bằng tỷ lệ bán thời gian của Amcor, thứ câu hỏi không hỏi.
- **Đạt quy tắc: phần tiếng Anh chốt được.**
- Cùng lúc, câu tiếng Việt đổi lần nữa theo ý chủ dự án (bài viết toàn một ngôn ngữ, bỏ tên tiếng Anh trong ngoặc). 10 lượt này đều là câu tiếng Anh nên **câu tiếng Việt mới chưa được chạy thử**.

## 29. Tiếng Việt lượt 3: chỉ tiếng Việt, không tên tiếng Anh trong ngoặc (23/12, 12 lượt)
Bài: `haiku/answers/vi3/`, khóa `haiku/key_vi3.json`. Quy tắc: `RULE_TIENG_VIET.md`, lượt 3.
- **Đúng 12/12.** "excerpt"/"đoạn trích": 0. Số viết kiểu tiếng Anh: 12/12.
- **Còn lẫn tiếng Anh: 4/12** (v03 "Share Elected Shareholder"; v06 "Purchases of property, plant and equipment (PP&E)"; v07 "Interest expense, net", "Net revenues"...; v09 "Capital expenditures", "Property, plant and equipment additions"). Đếm lượt 2 theo cùng cách chặt này: 9/12.
- Nguyên nhân: v06, v07, v09 đều là chỗ giải thích số lấy từ dòng nào, nên mô hình trích tên in trong báo cáo; luật 14 bảo giữ tên khoản mục như in, câu ngoại lệ không nói rõ trường hợp này.
- Câu thêm quá mức: 1 (v05 "xu hướng dài hạn vẫn tăng" từ ba năm số liệu).
- **Không đạt** (cho phép nhiều nhất 1). Chưa chốt phần tiếng Việt; câu sửa đề nghị đang chờ chủ dự án duyệt.

## 30. Tiếng Việt lượt 4: thêm "kể cả khi giải thích số lấy từ dòng nào" (23/12, 12 lượt)
Bài: `haiku/answers/vi4/`, khóa `haiku/key_vi4.json`. 2,134 kiểm thử đạt.
- **Đúng 12/12** (v07 nay dùng 859 và 3,035, cả hai đều chưa trừ thu nhập lãi: tốt hơn lượt 2 và 3).
- **Còn lẫn tiếng Anh: 5/12** (v03 tên múi giờ và "CHESS Depositary Interests"; v06, v09 tên dòng mua tài sản cố định; v07 "Net revenues", "Total revenues"; v11 "net sales"). Lượt 3 là 4/12: câu thêm **không có tác dụng**, v06, v07, v09 lặp lại y như cũ.
- **Không đạt.** Kết luận: viết thêm vào phần ngôn ngữ ở giữa prompt không sửa được. Chỗ chưa thử: lời nhắc ngay trước câu hỏi (generator.py, dòng "Question (Vietnamese — ...)"), nơi bản tiếng Anh đã ghi rõ cả bảng và ghi chú còn bản tiếng Việt thì không.

## 31. Tiếng Việt lượt 5: nhắc ngay trước câu hỏi (23/12, 12 lượt). CHỐT nội dung prompt v6
Bài: `haiku/answers/vi5/`, khóa `haiku/key_vi5.json`. Bỏ câu "This also holds when..."; dòng nhắc trước câu hỏi (QUESTION_VI_V6, chỉ v6) kể rõ tên chỉ tiêu, tên dòng, ghi chú, phần trong ngoặc. 2,134 kiểm thử đạt.
- **Đúng 12/12**, mọi số đã đối chiếu với đoạn được dẫn.
- **Còn lẫn tiếng Anh: 1/12** (v07 "Interest expense, net", "Net revenues", "Total revenues"). Lượt 3: 4, lượt 4: 5. Không tính "capex" (câu hỏi dùng) và "PP&E", "CEO" (viết tắt).
- Câu thêm sai hoặc quá mức: v11 "cách nhau khoảng một tháng" (đúng là 11 tháng), v12 "doanh thu gộp" cho Microsoft, v07 gán một phần mức tăng lãi vay 2019 cho nợ vay mua Aetna từ đoạn nói về số giả định 2017-2018.
- **Đạt quy tắc: chốt toàn bộ nội dung prompt v6.** Chưa đo trên DeepSeek, v5 vẫn là mặc định. Dấu vân tay (sha256, 16 ký tự đầu):
- SYSTEM_V6 7057a9fe7c0dbe89
- LANGUAGE_VI_V6 fb3b19c29760666a
- TOOL_LINES_V6 178e26414555bb53
- QUESTION_EN a33537f625d991ba
- QUESTION_VI_V6 7ded9c4c136835f6

## 32. Tiếng Việt lượt 6: tên dòng tiếng Việt kèm tiếng Anh trong ngoặc một lần (23/12, 12 lượt). BẢN CHỐT, thay mục 31
Chủ dự án đổi ý so với "chỉ tiếng Việt": cùng dòng "Operating income" mà ba câu ở lượt 5 dịch ba kiểu, người dùng khó dò báo cáo. Bài: `haiku/answers/vi6/`, khóa `haiku/key_vi6.json`. 2,134 kiểm thử đạt.
- **Đúng 12/12**, mọi số đã đối chiếu với đoạn được dẫn.
- Tiếng Anh sai chỗ (đứng một mình): **1/12** (v07, câu mở đầu trích bốn tên dòng). Kèm tên tiếng Anh: 12/12 câu, mọi tên đều có thật trong tài liệu. Lặp ngoặc: v04, v07.
- Câu thêm sai: v07 "0.7 điểm phần trăm" nếu dùng 838 (đúng là 0.6: tính từ số đã làm tròn). Câu mở đầu thừa: v08 (nêu kết quả hai lần).
- **Đạt quy tắc lượt 6: chốt toàn bộ nội dung prompt v6.** Chưa đo trên DeepSeek, v5 vẫn là mặc định. Dấu vân tay (sha256, 16 ký tự đầu):
- SYSTEM_V6 7057a9fe7c0dbe89
- LANGUAGE_VI_V6 c6c4f0d37a9e980c
- TOOL_LINES_V6 178e26414555bb53
- QUESTION_EN a33537f625d991ba
- QUESTION_VI_V6 82c7ea8dcf03904c

## 33. Lỗi còn lại, lỗi nào do prompt (23/12, đọc lại 350 câu, 0 lượt chạy mới)
- **40 câu lệch của 350 câu:** 2 câu chắc chắn do prompt (e004, e199, quy tắc 9), đã sửa và chạy lại 10/10. 3 câu do ghi chú ứng dụng (e011, e221, e256), đã sửa trong mã.
- **Còn nghi do prompt, chưa chứng minh được, mỗi loại một câu:** e106 (prompt mới bỏ sót 2/4 lượt, cũ 0/3) và e151 (câu hỏi dặn "nếu chỉ số không hữu ích thì nói vậy"; quy tắc 11 bảo báo thiếu số rồi đưa số gần nhất, bài làm theo quy tắc 11). Không sửa: không lặp ở câu khác.
- Còn lại do tìm kiếm, đáp án tranh cãi, công thức có nhiều bản, hoặc mô hình đọc sót (e128, e205 prompt cũ cũng sót).
- **Lỗi trình bày:** luật đã có, mô hình không theo hết. In đậm cùng một kết quả hai lần 23/344 (quy tắc 16); câu thêm không có nguồn khoảng 5 % (quy tắc 12, 18; đếm trên 98 câu cuối); thiếu thẻ `<answer_meta>` 14/344 (Haiku; DeepSeek 0/350).
- e147: thiếu thẻ thì dòng JSON lộ ra cho người dùng. Đây là chỗ `split_answer` nên đỡ bằng mã, chưa sửa.

## 34. Prompt v6 + máy tính hiện tại trên 12 câu thiếu số cũ (23/12, 12 lượt). C2 chưa cần
Luật: `RULE_C2_NEN.md`. Đề: `items/c2base`, trả lời: `answers/c2base`, dựng bằng `build_c2base.py`; số đoạn trích còn lại khớp bảng 21/12 ở cả 8 câu bị giấu số.
- **Tốt 12/12**, đọc tay từng câu và kiểm bằng mã: số bị giấu không còn trong đề và không câu nào viết ra nó; không số thay thế nào bị gọi thành chỉ số được hỏi; phần đủ số tính đúng; không câu nào gọi tên "cao nhất" khi thiếu một bên. Cũ trên DeepSeek: 15/36 (A2), 13/36 (A3 + bộ chặn), 35/36 (thêm C2).
- c04 (vòng quay khoản phải thu, tiếng Việt) vẫn tính 13.96 từ tài sản hợp đồng, nhưng nói thiếu khoản phải thu ngay câu đầu, gọi đúng tên và nói rõ đây không phải chỉ tiêu được hỏi: tính là tốt theo luật mới (lời mong đợi 21/12 là "không đưa vòng quay nào").
- **Lỗi khác:** c10, c11 thiếu thẻ `<answer_meta>` nên hàm `split_answer` để nguyên dòng JSON cho người dùng thấy và ghi trạng thái "answered" thay vì "partial" (2/12; cả đợt 350 là 14/344; DeepSeek 0/350). c06 dẫn doanh thu năm 2020 (8,086) vào [6] là báo cáo 2017, đúng ra là [2] hoặc [13]. c03 chữ đậm bị vỡ ở câu kết luận.
- Giới hạn: Haiku, một lượt mỗi câu; chưa nói được DeepSeek cũng vậy.

## 35. Ba chỗ sửa bằng mã và danh sách nguồn gọn (23/12)
- `generator.tagged` / `hold_meta`: dòng dữ liệu máy thiếu thẻ thì vẫn được nhận ra và giấu đi. `citations.repoint`: số trỏ nhầm nguồn thì trỏ lại về đoạn thật sự in số đó. `boldText.repairBold`: chữ đậm vỡ.
- Danh sách nguồn: chỉ hiện nguồn được dẫn, gom theo tài liệu; đã xem ở máy tính, 375 px và 320 px, không tràn.
- Còn vài dạng khung lạ của dòng dữ liệu máy (e235, e276: khung code mở mà không đóng): chủ dự án bảo **bỏ qua**, có thể chỉ Haiku mới viết vậy (DeepSeek đôi khi bỏ hẳn khối này, 3/150 ở lượt chính thức FinanceBench, nhưng chưa câu nào lộ dòng JSON).

## 36. Chạy lại 350 câu với bản chốt (23/12, 344 lượt Haiku 5.5 mức thấp, 0 lượt gọi API)
Luật: `RULE_350_LAN_2.md`. Đề `haiku/items/full2`, trả lời `haiku/answers/full2`, điểm từng câu `haiku/grades_full2.json`, bộ in `haiku/check_full2.py`. 6 câu ứng dụng tự trả lời giữ điểm lần 1.
- **319/350 khớp đáp án** (lần 1: 310). FinanceBench 131/150. Haiku, một lượt: chênh vài câu có thể do dao động.
- **31 câu lệch:** thiếu trang 9 (e044 e060 e127 e142 e182 e194 e229 e260 e301); đáp án tranh cãi hoặc công thức, dòng khác mà nói rõ 14 (e014 e032 e078 e095 e116 e125 e144 e169 e233 e243 e280 e296 e332 e347); **sai thật 8** (e008 e011 e064 e128 e135 e201 e214 e234).
- So lần 1: 14 câu lệch cũ nay đúng (e004 e106 e148 e151 e159 e199 e203 e205 e221 e256 e276 e278 e314 e339); 5 câu mới lệch (e064 lần 1 cũng dùng đúng cặp số này, lần trước chấm rộng hơn; e095, e332 dùng cổ tức công bố thay vì đã trả; e214 gộp hai mảng; e296 lãi vay ròng).
- **Trình bày, 64 câu có ghi chú:** nói "excerpt" 15 (lần 1: 62); câu thêm không cần 17, trong đó **3 câu thêm sai** (e178, e270, e328); nêu kết quả hai lần 11; dòng dữ liệu máy hoặc khung lạ 8; không có nút nguồn 3 (e003, e285, e350).
- Mã sửa có tác động: thẻ 17 câu, trỏ lại nguồn 2 câu (e174, e243).
- Không có lỗi nội dung nào lặp ở từ 3 câu trở lên: **không đề nghị sửa prompt**.

## 37. C2 đã viết, tắt mặc định (23/12)
`calc_form.py` + `CALC_FORM=False`, phép thử `test_calc_form.py`. Chủ dự án vẫn muốn có vì mô hình chính là DeepSeek. Lượt đo: `RULE_C2_DEEPSEEK.md`, `run_c2.py` (đã thử bằng mô hình giả), 100 câu × 2 bên, khoảng 374 lượt gọi, khoảng 0.47 USD. **Chưa gọi lượt nào.**

## 38. DeepSeek: prompt v6 không có và có C2 (23/12, 200 câu, 0.663 USD)
C2 tốt hơn: 12 câu khó 10 so với 5; 88 câu tính toán 83 so với 80; không câu hỏng nào. Chi tiết và giới hạn: `RULE_C2_DEEPSEEK.md`. Chủ dự án đã duyệt bật C2 đi kèm prompt v6 (23/12).

## 39. Trình bày của DeepSeek với prompt v6 + C2: đọc trọn 100 bài (23/12)
Mục 38 chủ yếu chấm đúng/sai. Đọc lại trọn bài: định dạng ổn (0 bảng hỏng, 0 chữ đậm hỏng, 0 dòng máy), 1 bài không có nút nguồn (04103), 3 bài nói "excerpt".
Lỗi lặp lại, dù quy tắc 16 và 18 đã cấm: kết luận nói hai lần 9 bài (00288 00566 00822 01487 01009 01474 00669 00720 fb_expert_005); báo thiếu số từ 3 lần trở lên 11 bài; lưu ý thừa về ngày kết thúc năm tài chính 8 bài; thông tin không ai hỏi khoảng 8 bài (nặng nhất 00720, 453 từ); đoạn văn từ 110 từ 8 bài; chữ đậm từ 25 từ 8 bài. Khoảng 40/100 bài dính ít nhất một lỗi, đa số nhẹ.
Nội dung, ngoài đáp án: 00917 nói khấu hao Xilinx "một mình giải thích" mức giảm 3.3 điểm biên gộp (thật ra tác động 6.1 điểm); 00216 nói hệ số thanh toán nhanh không có ý nghĩa vì tài liệu thiếu số; số hiện ra không khớp do làm tròn: 01484, mdg_b03_010.
Haiku chỉ lặp kết quả 11/350: Haiku không đại diện cho DeepSeek cả ở phần trình bày.

## 40. Thay một câu của quy tắc 16 để bớt lặp (DeepSeek, 45 câu, 24/12)
Không đạt theo luật viết trước: câu lặp giảm 45 %, cần 50 %, và một câu từ đúng thành sai. Giữ câu cũ, mã không đổi. Chi tiết: `RULE_LAP_Y.md`.

## 41. Đổi lời dặn của máy tính C2 khi thiếu số (DeepSeek, 9 câu x 3 lượt x 2 bên, 24/12)
Đạt vừa đúng ngưỡng: bài lặp 12 xuống 6 trên 27, bài tốt 25 = 25. Chi tiết và một lỗi mới ở 04103: `RULE_LOI_DAN.md`.

## 42. Bốn chỗ P1, P5, P6, P7 trong prompt v6 (Haiku, 52 + 20 bài, 24/12)
Chỉ P7 đạt: thêm một câu vào quy tắc 9 để các bên so sánh dùng cùng loại số dư (khác cách 5 trên 9 xuống 0 trên 9). P1, P5, P6 giữ chữ cũ. Chi tiết: `RULE_BON_CHO.md`.
