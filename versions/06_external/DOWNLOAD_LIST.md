# Danh sách PDF cần tải (09/12)

Cách đặt tên và chỗ lưu ghi ở từng bảng. Quy tắc chung:
- Tải PDF thật, không in HTML ra PDF.
- Nguồn nào cũng được (trang quan hệ cổ đông, annualreports.com, EDGAR), miễn **đúng công ty và đúng năm**.
- Sau khi tải, tôi kiểm bằng `t2_check.py` (T2) hoặc so với năm tài chính trong `doc_periods.tsv` (Multi-Doc).

## 1. T2-RAGBench — 35 báo cáo còn thiếu (đã có 5/40)

Lưu vào `versions/_data/external/t2ragbench/reports/<bộ>/<tên file>`.

- **FinQA**: báo cáo thường niên / 10-K đầy đủ (có báo cáo tài chính, thường hơn 100 trang). "Năm" là năm trong bộ dữ liệu: thường là năm phát hành, tức báo cáo cho năm tài chính trước đó. Nếu không chắc, tải cả hai năm kề nhau, file thứ hai thêm đuôi `_alt`.
- **TAT-DQA**: báo cáo thường niên 2019. Tên công ty viết theo kiểu đường dẫn của annualreports.com (`https://www.annualreports.com/Company/<tên>`).

| # | Bộ | Công ty | Mã | Năm | Số câu | Tên file |
|---|---|---|---|---|---|---|
| 1 | FinQA | AES Corporation | AES | 2001 | 6 | `AES Corporation_2001.pdf` |
| 2 | FinQA | Adobe Inc. | ADBE | 2008 | 6 | `Adobe Inc._2008.pdf` |
| 3 | FinQA | Altria | MO | 2014 | 6 | `Altria_2014.pdf` |
| 4 | FinQA | American Airlines Group | AAL | 2013 | 6 | `American Airlines Group_2013.pdf` |
| 5 | FinQA | American Tower | AMT | 2006 | 6 | `American Tower_2006.pdf` |
| 6 | FinQA | American Tower | AMT | 2007 | 6 | `American Tower_2007.pdf` |
| 7 | FinQA | American Tower | AMT | 2012 | 7 | `American Tower_2012.pdf` |
| 8 | FinQA | Ball Corporation | BLL | 2010 | 6 | `Ball Corporation_2010.pdf` |
| 9 | FinQA | CME Group | CME | 2017 | 6 | `CME Group_2017.pdf` |
| 10 | FinQA | Citigroup | C | 2009 | 8 | `Citigroup_2009.pdf` |
| 11 | FinQA | Entergy | ETR | 2004 | 8 | `Entergy_2004.pdf` |
| 12 | FinQA | Entergy | ETR | 2016 | 9 | `Entergy_2016.pdf` |
| 13 | FinQA | Goldman Sachs | GS | 2012 | 8 | `Goldman Sachs_2012.pdf` |
| 14 | FinQA | Goldman Sachs | GS | 2013 | 10 | `Goldman Sachs_2013.pdf` |
| 15 | FinQA | International Paper | IP | 2006 | 10 | `International Paper_2006.pdf` |
| 16 | FinQA | Lockheed Martin | LMT | 2014 | 9 | `Lockheed Martin_2014.pdf` |
| 17 | FinQA | PNC Financial Services | PNC | 2012 | 10 | `PNC Financial Services_2012.pdf` |
| 18 | FinQA | Snap-on | SNA | 2007 | 9 | `Snap-on_2007.pdf` |
| 19 | FinQA | Union Pacific Corporation | UNP | 2011 | 6 | `Union Pacific Corporation_2011.pdf` |
| 20 | TAT-DQA | Woolworths-Limited | — | 2019 | 6 | `Woolworths-Limited_2019.pdf` |
| 21 | TAT-DQA | aci-worldwide-inc | — | 2019 | 9 | `aci-worldwide-inc_2019.pdf` |
| 22 | TAT-DQA | adtran-inc | — | 2019 | 6 | `adtran-inc_2019.pdf` |
| 23 | TAT-DQA | american-tower-corporation | — | 2019 | 10 | `american-tower-corporation_2019.pdf` |
| 24 | TAT-DQA | cornerstone-ondemand-inc | — | 2019 | 10 | `cornerstone-ondemand-inc_2019.pdf` |
| 25 | TAT-DQA | fitbit-inc | — | 2019 | 6 | `fitbit-inc_2019.pdf` |
| 26 | TAT-DQA | jack-in-the-box-inc | — | 2019 | 10 | `jack-in-the-box-inc_2019.pdf` |
| 27 | TAT-DQA | kemet-corporation | — | 2019 | 6 | `kemet-corporation_2019.pdf` |
| 28 | TAT-DQA | marin-software-inc | — | 2019 | 6 | `marin-software-inc_2019.pdf` |
| 29 | TAT-DQA | maxlinear-inc | — | 2019 | 9 | `maxlinear-inc_2019.pdf` |
| 30 | TAT-DQA | national-storage-reit | — | 2019 | 9 | `national-storage-reit_2019.pdf` |
| 31 | TAT-DQA | navios-maritime-holdings-inc | — | 2019 | 9 | `navios-maritime-holdings-inc_2019.pdf` |
| 32 | TAT-DQA | netapp-inc | — | 2019 | 10 | `netapp-inc_2019.pdf` |
| 33 | TAT-DQA | plexus-corp | — | 2019 | 9 | `plexus-corp_2019.pdf` |
| 34 | TAT-DQA | stmicroelectronics | — | 2019 | 6 | `stmicroelectronics_2019.pdf` |
| 35 | TAT-DQA | tata-consultancy-services-ltd | — | 2019 | 6 | `tata-consultancy-services-ltd_2019.pdf` |

## 2. Multi-Doc-2025 — 115 bản 10-K

Lưu vào `versions/_data/external/multidoc2025/pdf/<TICKER>_<năm>.pdf`. Phải là **Form 10-K đầy đủ** của **năm tài chính** ghi ở cột "Kết thúc năm tài chính" (đọc từ chính file gốc của bộ dữ liệu). Cột "Ưu tiên":
- **1** = cần cho S4, phần đề xuất chạy trước (48 file);
- **2** = thêm nếu chạy S5 (42 file);
- **3** = chỉ cần cho S3, phần đề xuất không chạy (25 file).

| # | File | Công ty (tên đăng ký) | Năm TC | Kết thúc năm tài chính | Ưu tiên | Số câu dùng |
|---|---|---|---|---|---|---|
| 1 | `AAPL_2024.pdf` | Apple Inc. | 2024 | September 28 | 1 | 17 |
| 2 | `ABBV_2024.pdf` | AbbVie Inc. | 2024 | December 31 | 1 | 13 |
| 3 | `ABT_2024.pdf` | Abbott Laboratories | 2024 | December 31 | 1 | 10 |
| 4 | `ALB_2024.pdf` | ALBEMARLE CORPORATION | 2024 | December 31 | 1 | 1 |
| 5 | `AMD_2024.pdf` | ADVANCED MICRO DEVICES, INC. | 2024 | December 28, 2024 | 1 | 13 |
| 6 | `AVGO_2024.pdf` | Broadcom Inc. | 2024 | November 3 | 1 | 7 |
| 7 | `BA_2024.pdf` | BOEING CO | 2024 | December 31 | 1 | 3 |
| 8 | `BLK_2024.pdf` | BlackRock, Inc. | 2024 | December 31 | 1 | 2 |
| 9 | `CCI_2024.pdf` | CROWN CASTLE INC | 2024 | December 31 | 1 | 5 |
| 10 | `CHTR_2024.pdf` | Charter Communications, Inc. | 2024 | December 31, 2024 | 1 | 8 |
| 11 | `CL_2024.pdf` | COLGATE-PALMOLIVE COMPANY | 2024 | December 31 | 1 | 8 |
| 12 | `COP_2024.pdf` | — | 2024 | December 31 | 1 | 7 |
| 13 | `COST_2024.pdf` | COSTCO WHOLESALE CORP /NEW | 2024 | September 1, 2024 | 1 | 1 |
| 14 | `CVX_2024.pdf` | Chevron Corp | 2024 | December 31 | 1 | 2 |
| 15 | `DE_2024.pdf` | DEERE & CO | 2024 | October 27, 2024 | 1 | 1 |
| 16 | `DIS_2024.pdf` | WALT DISNEY CO/ | 2024 | 9/28/2024 | 1 | 17 |
| 17 | `DLR_2024.pdf` | — | 2024 | 2024-12-31 | 1 | 1 |
| 18 | `D_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 1 |
| 19 | `ECL_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 8 |
| 20 | `EOG_2024.pdf` | EOG RESOURCES, INC. | 2024 | December 31 | 1 | 14 |
| 21 | `GE_2024.pdf` | GENERAL ELECTRIC COMPANY | 2024 | December 31 | 1 | 9 |
| 22 | `GS_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 11 |
| 23 | `IFF_2024.pdf` | INTERNATIONAL FLAVORS & FRAGRANCES INC | 2024 | December 31 | 1 | 1 |
| 24 | `JPM_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 5 |
| 25 | `KO_2024.pdf` | COCA COLA CO | 2024 | December 31 | 1 | 5 |
| 26 | `LLY_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 28 |
| 27 | `MO_2024.pdf` | ALTRIA GROUP, INC. | 2024 | December 31 | 1 | 7 |
| 28 | `MRK_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 1 |
| 29 | `MSFT_2024.pdf` | MICROSOFT CORPORATION | 2024 | June 30, 2024 | 1 | 20 |
| 30 | `NEM_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 1 |
| 31 | `NFLX_2024.pdf` | Netflix, Inc. | 2024 | December 31 | 1 | 13 |
| 32 | `NKE_2024.pdf` | NIKE, Inc. | 2024 | MAY 31 | 1 | 2 |
| 33 | `NVDA_2024.pdf` | NVIDIA CORP | 2024 | January 28 | 1 | 21 |
| 34 | `O_2024.pdf` | REALTY INCOME CORPORATION | 2024 | December 31 | 1 | 4 |
| 35 | `PEP_2024.pdf` | PepsiCo, Inc. | 2024 | December 28 | 1 | 8 |
| 36 | `PG_2024.pdf` | PROCTER & GAMBLE CO | 2024 | June 30 | 1 | 28 |
| 37 | `PM_2024.pdf` | PHILIP MORRIS INTERNATIONAL INC. | 2024 | December 31 | 1 | 13 |
| 38 | `PSX_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 11 |
| 39 | `SBUX_2024.pdf` | Starbucks Corporation | 2024 | September 29, 2024 | 1 | 2 |
| 40 | `SLB_2024.pdf` | SCHLUMBERGER LIMITED/NV | 2024 | December 31 | 1 | 18 |
| 41 | `SO_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 1 |
| 42 | `TMO_2024.pdf` | THERMO FISHER SCIENTIFIC INC. | 2024 | December 31 | 1 | 9 |
| 43 | `T_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 11 |
| 44 | `UNH_2024.pdf` | UnitedHealth Group Incorporated | 2024 | December 31, 2024 | 1 | 9 |
| 45 | `UPS_2024.pdf` | — | 2024 | (xem bìa 10-K) | 1 | 4 |
| 46 | `VLO_2024.pdf` | VALERO ENERGY CORP/TX | 2024 | December 31 | 1 | 1 |
| 47 | `VZ_2024.pdf` | Verizon Communications Inc. | 2024 | December 31 | 1 | 3 |
| 48 | `WMT_2024.pdf` | WALMART INC. | 2024 | January 31 | 1 | 1 |
| 49 | `AAPL_2022.pdf` | Apple Inc. | 2022 | September 24 | 2 | 7 |
| 50 | `AMT_2022.pdf` | American Tower Corporation | 2022 | December 31 | 2 | 7 |
| 51 | `AMT_2024.pdf` | American Tower Corporation | 2024 | December 31 | 2 | 7 |
| 52 | `APD_2022.pdf` | AIR PRODUCTS AND CHEMICALS, INC. | 2022 | 30 September | 2 | 2 |
| 53 | `APD_2024.pdf` | AIR PRODUCTS AND CHEMICALS, INC. | 2024 | 30 September | 2 | 2 |
| 54 | `AVGO_2022.pdf` | Broadcom Inc. | 2022 | October 30 | 2 | 5 |
| 55 | `BAC_2022.pdf` | Bank of America Corporation | 2022 | December 31 | 2 | 4 |
| 56 | `BAC_2024.pdf` | Bank of America Corporation | 2024 | December 31 | 2 | 4 |
| 57 | `CAT_2022.pdf` | CATERPILLAR INC | 2022 | December 31 | 2 | 1 |
| 58 | `CAT_2024.pdf` | CATERPILLAR INC | 2024 | December 31 | 2 | 1 |
| 59 | `CCI_2022.pdf` | CROWN CASTLE INC | 2022 | December 31 | 2 | 2 |
| 60 | `DD_2022.pdf` | DUPONT DE NEMOURS, INC. | 2022 | December 31 | 2 | 9 |
| 61 | `DD_2024.pdf` | DUPONT DE NEMOURS, INC. | 2024 | December 31 | 2 | 9 |
| 62 | `DIS_2022.pdf` | WALT DISNEY CO/ | 2022 | 10/1/2022 | 2 | 7 |
| 63 | `DUK_2022.pdf` | DUKE ENERGY CORPORATION | 2022 | December 31 | 2 | 3 |
| 64 | `DUK_2024.pdf` | — | 2024 | (xem bìa 10-K) | 2 | 3 |
| 65 | `ECL_2022.pdf` | — | 2022 | (xem bìa 10-K) | 2 | 7 |
| 66 | `GE_2022.pdf` | — | 2022 | (xem bìa 10-K) | 2 | 8 |
| 67 | `GS_2022.pdf` | — | 2022 | (xem bìa 10-K) | 2 | 9 |
| 68 | `HON_2022.pdf` | — | 2022 | (xem bìa 10-K) | 2 | 3 |
| 69 | `HON_2024.pdf` | — | 2024 | (xem bìa 10-K) | 2 | 3 |
| 70 | `JPM_2022.pdf` | — | 2022 | (xem bìa 10-K) | 2 | 3 |
| 71 | `LIN_2022.pdf` | LINDE PLC | 2022 | December 31 | 2 | 1 |
| 72 | `LIN_2024.pdf` | LINDE PLC | 2024 | December 31 | 2 | 1 |
| 73 | `LLY_2022.pdf` | — | 2022 | (xem bìa 10-K) | 2 | 9 |
| 74 | `META_2022.pdf` | Meta Platforms, Inc. | 2022 | December 31 | 2 | 4 |
| 75 | `META_2024.pdf` | Meta Platforms, Inc. | 2024 | December 31 | 2 | 4 |
| 76 | `MSFT_2022.pdf` | MICROSOFT CORPORATION | 2022 | June 30, 2022 | 2 | 9 |
| 77 | `NEE_2022.pdf` | NEXTERA ENERGY INC | 2022 | December 31, 2022 | 2 | 8 |
| 78 | `NEE_2024.pdf` | NEXTERA ENERGY INC | 2024 | December 31, 2024 | 2 | 8 |
| 79 | `NFLX_2022.pdf` | Netflix, Inc. | 2022 | December 31 | 2 | 7 |
| 80 | `NVDA_2022.pdf` | NVIDIA CORP | 2022 | January 30 | 2 | 9 |
| 81 | `PEP_2022.pdf` | PepsiCo, Inc. | 2022 | December 31, 2022 | 2 | 7 |
| 82 | `PFE_2022.pdf` | — | 2022 | (xem bìa 10-K) | 2 | 5 |
| 83 | `PFE_2024.pdf` | — | 2024 | (xem bìa 10-K) | 2 | 5 |
| 84 | `PG_2022.pdf` | PROCTER & GAMBLE CO | 2022 | June 30, 2022 | 2 | 10 |
| 85 | `PLD_2022.pdf` | — | 2022 | (xem bìa 10-K) | 2 | 2 |
| 86 | `PLD_2024.pdf` | — | 2024 | (xem bìa 10-K) | 2 | 2 |
| 87 | `UNH_2022.pdf` | UnitedHealth Group Incorporated | 2022 | December 31, 2022 | 2 | 5 |
| 88 | `UPS_2022.pdf` | — | 2022 | (xem bìa 10-K) | 2 | 1 |
| 89 | `WFC_2022.pdf` | WELLS FARGO & COMPANY/MN | 2022 | (xem bìa 10-K) | 2 | 6 |
| 90 | `WFC_2024.pdf` | WELLS FARGO & COMPANY/MN | 2024 | (xem bìa 10-K) | 2 | 6 |
| 91 | `AAPL_2023.pdf` | Apple Inc. | 2023 | September 30 | 3 | 4 |
| 92 | `AMT_2023.pdf` | American Tower Corporation | 2023 | December 31 | 3 | 3 |
| 93 | `BAC_2023.pdf` | Bank of America Corporation | 2023 | December 31 | 3 | 1 |
| 94 | `COP_2022.pdf` | ConocoPhillips | 2022 | December 31 | 3 | 5 |
| 95 | `COP_2023.pdf` | ConocoPhillips | 2023 | December 31 | 3 | 5 |
| 96 | `DD_2023.pdf` | DUPONT DE NEMOURS, INC. | 2023 | December 31 | 3 | 2 |
| 97 | `DIS_2023.pdf` | WALT DISNEY CO/ | 2023 | 9/30/2023 | 3 | 5 |
| 98 | `ECL_2023.pdf` | — | 2023 | (xem bìa 10-K) | 3 | 1 |
| 99 | `GE_2023.pdf` | GENERAL ELECTRIC COMPANY | 2023 | December 31 | 3 | 5 |
| 100 | `GS_2023.pdf` | — | 2023 | (xem bìa 10-K) | 3 | 5 |
| 101 | `LLY_2023.pdf` | — | 2023 | (xem bìa 10-K) | 3 | 5 |
| 102 | `MCD_2022.pdf` | McDONALD’S CORPORATION | 2022 | December 31, 2022 | 3 | 6 |
| 103 | `MCD_2023.pdf` | McDONALD’S CORPORATION | 2023 | December 31, 2023 | 3 | 6 |
| 104 | `MCD_2024.pdf` | McDONALD’S CORPORATION | 2024 | December 31, 2024 | 3 | 6 |
| 105 | `META_2023.pdf` | Meta Platforms, Inc. | 2023 | December 31 | 3 | 2 |
| 106 | `MSFT_2023.pdf` | MICROSOFT CORPORATION | 2023 | June 30, 2023 | 3 | 4 |
| 107 | `NEE_2023.pdf` | NEXTERA ENERGY INC | 2023 | December 31, 2023 | 3 | 5 |
| 108 | `NFLX_2023.pdf` | Netflix, Inc. | 2023 | December 31 | 3 | 5 |
| 109 | `NVDA_2023.pdf` | NVIDIA CORP | 2023 | January 29 | 3 | 6 |
| 110 | `PEP_2023.pdf` | PepsiCo, Inc. | 2023 | December 30, 2023 | 3 | 3 |
| 111 | `PFE_2023.pdf` | — | 2023 | (xem bìa 10-K) | 3 | 2 |
| 112 | `PG_2023.pdf` | PROCTER & GAMBLE CO | 2023 | June 30, 2023 | 3 | 6 |
| 113 | `SLB_2022.pdf` | SCHLUMBERGER LIMITED/NV | 2022 | December 31, 2022 | 3 | 6 |
| 114 | `SLB_2023.pdf` | SCHLUMBERGER LIMITED/NV | 2023 | December 31 | 3 | 6 |
| 115 | `WFC_2023.pdf` | WELLS FARGO & COMPANY/MN | 2023 | (xem bìa 10-K) | 3 | 4 |
