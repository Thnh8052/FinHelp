# Báo Cáo Spot-Check Ngẫu Nhiên 30 Câu Hỏi (Demo Kiểm Tra Xác Suất)

- **Seed lấy mẫu phân tầng cố định:** `20261130` (15 câu FB150 + 15 câu tập `test` Gold v2).
- **Tỷ lệ đạt mẫu rút kiểm tra:** Single-Doc `v3/R3f` (`compl@6`): **12/15** | Multi-Doc `v4` (`page_compl`): **13/15**.

| # | Nhánh | ID | Phân loại | Baseline (`v0`) | Final (`v3`/`v4`) | Context Cov | Gold Pages | Câu hỏi |
| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :--- | :--- |
| 1 | `single_doc` | `financebench_id_00407` | `novel-generated` | PASS | **PASS** | PASS | `MGMRESORTS_2023Q2:p11` | Which type of debt received the largest investment among the short term investments for MGM in H1 FY2023? |
| 2 | `single_doc` | `financebench_id_00438` | `domain-relevant` | PASS | **PASS** | PASS | `ADOBE_2022:p54` | Does Adobe have an improving operating margin profile as of FY2022? If operating margin is not a usefu... |
| 3 | `single_doc` | `financebench_id_00566` | `domain-relevant` | FAIL | **FAIL** | FAIL | `VERIZON_2022:p77` | Has Verizon increased its debt on balance sheet between 2022 and the 2021 fiscal period? |
| 4 | `single_doc` | `financebench_id_00585` | `novel-generated` | PASS | **PASS** | PASS | `BOEING_2022:p55` | How does Boeing's effective tax rate in FY2022 compare to FY2021? |
| 5 | `single_doc` | `financebench_id_00724` | `novel-generated` | FAIL | **PASS** | PASS | `Pfizer_2023Q2:p38` | For Pfizer, which geographic region had the biggest drop in Q22023 year over year revenues (on a perce... |
| 6 | `single_doc` | `financebench_id_00822` | `novel-generated` | PASS | **PASS** | PASS | `FOOTLOCKER_2022:p2` | Were there any board member nominees who had substantially more votes against joining than the other n... |
| 7 | `single_doc` | `financebench_id_01091` | `domain-relevant` | PASS | **PASS** | PASS | `BOEING_2022:p113` | Has Boeing reported any materially important ongoing legal battles from FY2022? |
| 8 | `single_doc` | `financebench_id_01319` | `domain-relevant` | PASS | **PASS** | PASS | `AES_2022:p132` | What is the quantity of restructuring costs directly outlined in AES Corporation's income statements f... |
| 9 | `single_doc` | `financebench_id_01328` | `domain-relevant` | FAIL | **FAIL** | FAIL | `PEPSICO_2022:p78` | What is the quantity of restructuring costs directly outlined in Pepsico's income statements for FY202... |
| 10 | `single_doc` | `financebench_id_01928` | `novel-generated` | FAIL | **PASS** | PASS | `AMCOR_2023Q4:p12` | What Was AMCOR's Adjusted Non GAAP EBITDA for FY 2023 |
| 11 | `single_doc` | `financebench_id_03069` | `metrics-generated` | FAIL | **PASS** | PASS | `AMD_2015:p56, AMD_2015:p60` | Answer the following question as if you are an equity research analyst and have lost internet connecti... |
| 12 | `single_doc` | `financebench_id_03849` | `metrics-generated` | FAIL | **PASS** | PASS | `MGMRESORTS_2020:p65, MGMRESORTS_2020:p67` | What is the FY2018 - FY2020 3 year average of capex as a % of revenue for MGM Resorts? Answer in units... |
| 13 | `single_doc` | `financebench_id_04080` | `metrics-generated` | FAIL | **PASS** | PASS | `NIKE_2021:p59, NIKE_2021:p61` | When primarily referencing the income statement and the statement of financial position, what is the F... |
| 14 | `single_doc` | `financebench_id_06272` | `metrics-generated` | FAIL | **PASS** | PASS | `COCACOLA_2022:p63, COCACOLA_2022:p66` | What is Coca Cola's FY2022 dividend payout ratio (using total cash dividends paid and net income attri... |
| 15 | `single_doc` | `financebench_id_10420` | `metrics-generated` | FAIL | **FAIL** | FAIL | `AES_2022:p130, AES_2022:p132` | Based on the information provided primarily in the statement of financial position and the statement o... |
| 16 | `multi_doc` | `fb_expert_012` | `cross_company_multi_year` | FAIL | **PASS** | PASS | `americanwaterworks_2019:p37, pg_e:p10, pg_e:p186` | What debt maturities and sinking fund payments did American Water Works expect for 2020, 2021 and 2022... |
| 17 | `multi_doc` | `mdg_b04_003` | `cross_year` | FAIL | **PASS** | PASS | `lockheedmartin_2015:p69, lockheedmartin_2019:p61` | Did Lockheed Martin increase its long-term debt between FY2015 and FY2019? State the long-term debt in... |
| 18 | `multi_doc` | `mdg_b04_005` | `cross_company` | FAIL | **FAIL** | FAIL | `lockheedmartin_2015:p3, lockheedmartin_2019:p3, boeing_2016:p106` | What percentage of revenue came from the U.S. Government for Lockheed Martin in 2015 and 2019 and for ... |
| 19 | `multi_doc` | `mdg_b04_017` | `full_cross` | FAIL | **PASS** | PASS | `lockheedmartin_2015:p70, lockheedmartin_2015:p67, lockheedmartin_2019:p62, lockheedmartin_2019:p59, boeing_2016:p54, boeing_2016:p51` | Compare the operating cash flow margin of Lockheed Martin in FY2015, Lockheed Martin in FY2019 and Boe... |
| 20 | `multi_doc` | `mdg_b05_006` | `cross_year` | FAIL | **PASS** | PASS | `americanwaterworks_2018:p94, americanwaterworks_2018:p92, americanwaterworks_2019:p89, americanwaterworks_2019:p87` | How did American Water Works' dividend payout ratio change between FY2018 and FY2019? |
| 21 | `multi_doc` | `mdg_b06_011` | `cross_year` | PASS | **PASS** | PASS | `pg_e:p8, pg_e:p6` | When did PG&E Corporation and the Utility file for Chapter 11 protection, and what was the defined Eme... |
| 22 | `multi_doc` | `mdg_b07_005` | `cross_year` | FAIL | **FAIL** | PASS | `aes_2017:p113, aes_2021:p134` | How did AES's dividend-to-operating-cash-flow ratio change between FY2017 and FY2021? |
| 23 | `multi_doc` | `mdg_b11_001` | `cross_year` | PASS | **PASS** | PASS | `activisionblizzard_2017:p43, activisionblizzard_2020:p32` | How did Activision Blizzard's average monthly active users (MAUs) in the fourth quarter change between... |
| 24 | `multi_doc` | `mdg_b11_010` | `underspecified` | FAIL | **PASS** | PASS | `activisionblizzard_2020:p61` | What was the revenue of the video game publisher in the selected filings for its most recent fiscal ye... |
| 25 | `multi_doc` | `mdg_b14_002` | `cross_year` | FAIL | **PASS** | PASS | `corning_2016:p81, corning_2023q2:p5` | How did Corning's Long-term debt-to-equity ratio change between December 31, 2016 and June 30, 2023? |
| 26 | `multi_doc` | `mdg_b14_003` | `single_doc` | PASS | **PASS** | PASS | `corning_2023q2:p27` | In the three months ended June 30, 2023, how did net sales of Corning's Optical Communications and Dis... |
| 27 | `multi_doc` | `mdg_b14_004` | `single_doc` | FAIL | **PASS** | PASS | `corning_2023q2:p5` | Has Corning's current ratio improved or declined between December 31, 2022 and June 30, 2023? |
| 28 | `multi_doc` | `mdg_b19_003` | `cross_company` | FAIL | **PASS** | PASS | `mgmresorts_2016:p38, boeing_2016:p21` | How did net revenues of MGM Resorts' MGM China segment and revenues of Boeing's Defense, Space & Secur... |
| 29 | `multi_doc` | `mdg_b19_007` | `cross_company` | FAIL | **PASS** | PASS | `boeing_2016:p105, mgmresorts_2016:p2` | What are the reportable segments of Boeing and of MGM Resorts for FY2016, and which of the two compani... |
| 30 | `multi_doc` | `mdg_b21_001` | `cross_year` | FAIL | **PASS** | PASS | `activisionblizzard_2017:p135, activisionblizzard_2020:p107, activisionblizzard_2020:p105` | For Activision Blizzard in FY2017 and FY2020, what were the gross unrecognized tax benefits at each ye... |
