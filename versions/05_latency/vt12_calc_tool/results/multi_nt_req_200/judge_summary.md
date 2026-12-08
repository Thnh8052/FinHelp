# Judge (gpt-6-luna) on production multi-doc answers

Judged: 200 of 200

| Label | Count |
|---|---|
| correct | 180 |
| incorrect | 19 |
| not_answered | 1 |

Machine grader passes: 178

| Behaviour | correct | incorrect | not_answered |
|---|---|---|---|
| answer | 147 | 18 | 1 |
| answer_all | 6 | 0 | 0 |
| answer_latest | 9 | 0 | 0 |
| clarify_or_answer_all | 5 | 1 | 0 |
| flag_out_of_scope | 7 | 0 | 0 |
| not_available | 6 | 0 | 0 |

## Disagreements with the machine grader (22)

| id | judge | machine | judge note |
|---|---|---|---|
| mdg_b01_014 | correct | fail | All three counts match the reference, Costco’s growth is correctly given as 63 units, and Walmart’s 647 was correctly identified as the largest. |
| mdg_b03_011 | incorrect | pass | The reference uses FY2015 gross interest expense of $859M, yielding 0.56% and a 0.62-point increase; the system uses net interest expense of $838M and reports 0.55% and 0.64 points. |
| mdg_b04_002 | correct | fail | It gives the matching headcount decline and net sales figures, with net sales per employee rising from about $366K to $544K (about 48.5%). |
| mdg_b04_008 | incorrect | pass | The backlog figures largely match, but the requested Lockheed-to-BDS ratio is wrong: it should be about 2.52×, not 3.42×. |
| fb_expert_003 | correct | fail | The answer gives the $10.5 billion Camp fire charge, the $5.5 billion SB 901 asset and its $7.5 billion less $2.0 billion determination, and AES’s $1,575 million impairment expense, which matches the reference within tolerance. |
| mdg_sup_020 | incorrect | pass | It excludes short-term investments and marketable securities, giving ratios of 0.16 and 1.25 and a difference of 1.09 instead of the reference values 1.47, 1.93, and 0.46. |
| mdg_b05_006 | incorrect | pass | It gives declared-dividend payout ratios of 57.7% and 58.3%, not the reference’s cash-dividend-paid ratios of 56.26% and 56.84%, despite noting those figures separately. |
| fb_expert_004 | correct | fail | It includes Activision Blizzard’s approximately $4.4 billion debt, all five Boeing annual payment amounts, and Lockheed Martin’s approximately $2.1 billion expected 2020 benefit. |
| mdg_b21_001 | correct | fail | It gives the FY2017 and FY2020 balances and effective-rate amounts, and identifies the IRS transfer-pricing closing agreement and its $437 million reduction. |
| mdg_b07_005 | incorrect | pass | The ratios and increase match, but the answer uses $2,504 million for FY2017 operating cash flow instead of the reference’s $2,489 million. |
| mdg_sup_026 | incorrect | pass | The reference requires average assets divided by average stockholders’ equity, yielding 3.57x in FY2021, 2.98x in FY2023, and a −0.59x change; the answer instead uses year-end total equity and reports different figures. |
| fb_expert_011 | incorrect | pass | The figures, shares, and definitions match, but the closing claim that both years have the same revenue types contradicts the reference: FY2020 no longer lists value-added services. |
| mdg_b11_004 | correct | fail | The answer matches the headcount decline of about 3.1% and the increase in net revenue per employee from about $716K to $851K, or 18.9%. |
| mdg_b13_001 | correct | fail | The answer gives the correct highest-to-lowest ranking and matching year-over-year revenue growth rates for all four companies. |
| mdg_b13_002 | correct | fail | The answer gives the correct highest-to-lowest ranking and matching net profit margins for all four companies. |
| mdg_b13_012 | incorrect | pass | It gives the correct revenue growth and operating-margin change, but also labels +13.0 percentage points as a margin change, contradicting the reference’s +11.29-point increase. |
| mdg_b15_001 | correct | fail | The answer gives all three companies in the reference ranking order, with margins matching within rounding. |
| mdg_b16_001 | correct | fail | It covers all three FY2018 companies and gives the reference ranking: Adobe, AMD, then Amazon, with matching operating margins. |
| mdg_b16_007 | incorrect | pass | The conclusion that AMD’s quick ratio improved matches, but the reported ratios (1.28 and 1.36) do not match the reference values (1.08 and 1.21). |
| mdg_sup_029 | incorrect | pass | It divides operating cash flow by net income rather than operating income, so both ratios differ from the reference values of 1.10 and 1.04. |
| mdg_b19_004 | correct | fail | It gives the FY2014–FY2016 operating income figures, identifies the FY2015 goodwill impairment, and calculates adjusted FY2015 operating income consistently with the reference. |
| fb_expert_020 | correct | fail | It gives approximately $4.4 billion of 2017 long-term debt and $1.5 billion available under the 2020 revolving credit facility, noting the facility was undrawn. |
