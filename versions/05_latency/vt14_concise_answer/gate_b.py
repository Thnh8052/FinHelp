"""VT-14 Stage 2a (Option B — Layer 2): refined round-1 `first_tool_choice` gate (zero edits to backend/).

Root cause fixed:
- Production `calculator._CALC_VETO` mixes true calculation/comparison/derived-metric triggers with plain
  financial-statement nouns (`revenue`, `capex`, `assets`, `debt`, `millions`, `votes`, `best` matching "Best Buy"),
  forcing `tool_choice="required"` on 332/350 (94.9%) E2E questions—causing dummy tool calls, fabricated arithmetic
  on printed figures (e.g. `03882` Amcor Net AR -> `-216.0`), and +1 wasted LLM round on direct lookups.
- Production `calculator._CALC_VETO` also omits Vietnamese math cues (`vốn lưu động`, `hệ số`, `thanh khoản`),
  accidentally relaxing 4/20 VI calculation questions (`00005`, `00070`, `00080`, `00222`) to `None`.

Design:
1. `_STRICT_MATH_VETO` -> ALWAYS `"required"`: every arithmetic, derived metric, ratio, margin, average, change,
   growth, comparison, ranking, multi-period, or formula cue (EN + VI, including VI bug fixes; excludes `"Best Buy"`
   and `"best of your abilities"`, and `"most recent"`).
2. Otherwise relax to `None` (`tool_choice="auto"`, tools remain available if scale conversion or unexpected math is
   needed) ONLY when the question matches:
   - `_QUAL_FORM_V2`: clearly qualitative / explanatory / list / yes-no questions without math cues, OR
   - `_DIRECT_LOOKUP_FORM` (without `_MULTI_PART_GUARD`): single-line-item direct financial lookup on standard
     printed FS lines for a single period (EN + VI).
"""
from __future__ import annotations

import re
from typing import Optional

_STRICT_MATH_VETO = re.compile(
    r"(?:"
    # Arithmetic / derived metrics / aggregation / formulas / schedules
    r"\b(?:sum|average|avg|mean|median|per\s+(?:share|employee|unit|store|customer|user)|percent\w*|%|ratio|margin|times|multiple|intens\w*|"
    r"fcf|free\s+cash|ebitda|ebitdar?|roic|roa|roe|eps|turnover|days|conversion|working\s+capital|coverage|leverage|payout|yield|tax\s+rate|"
    r"defined\s+as|define\s+\w+\s+as|computed\s+as|excluding|minus|less\s+(?:capex|capital)|net\s+of|difference|spread|gap|yoy|year[- ]over[- ]year|cagr|bps|basis\s+point|percentage\s+point|"
    r"consistent|fluctuat\w*|proportion\w*|share\s+of|how\s+many|number\s+of|count|bankrupt\w*|liquidat\w*|maturit\w*|obligation\w*|commitment\w*|backlog|borrow\w*|sensitivity|"
    # Comparison / ranking / change / trend / drivers
    r"compare|versus|vs\.?|higher|lower|more\s+than|more\b|less\b|rank|highest|lowest|largest|smallest|least|biggest|worst|exceed|earliest|fastest|slowest|"
    r"(?<!most\s)\bmost\b(?!\s+recent\b)|"
    r"(?!best\s+buy\b)(?!best\s+of\s+your\s+abilities\b)\bbest\b|"
    r"change\w*|grow\w*|increas\w*|decreas\w*|drop\w*|rise|rose|fall|fell|improv\w*|declin\w*|differ\w*|drove|driver\w*|accelerat\w*|stable|trend|forecast\w*|rais\w*|cut\b|"
    # Multi-year / range cues
    r"between\s+(?:fy|q[1-4]|fiscal|year|20\d\d|19\d\d)|from\s+(?:fy\s*)?(?:19|20)\d\d\s+to\s+(?:fy\s*)?(?:19|20)\d\d|"
    r"(?:two|three|2|3|4|5)[- ]?year\b|(?:19|20)\d\d\s*[-–—]\s*(?:fy\s*)?(?:19|20)\d\d|"
    r"three\s+main\s+companies|top\s+\d+|votes?\s+against)\b"
    # Vietnamese math / derived / comparison / change cues (fixes HEAD missing vốn lưu động, hệ số, thanh khoản)
    r"|(?:trung\s+bình|bình\s+quân|tỷ\s+lệ|tỷ\s+số|hệ\s+số|tỷ\s+trọng|phần\s+trăm|biên|lần|bội\s+số|thâm\s+dụng|"
    r"vốn\s+lưu\s+động|thanh\s+khoản|thuế\s+suất|tốc\s+độ|kép|cagr|dpo|dio|dso|ccc|ebitda|ebit|fcf|roa|roe|roic|"
    r"so\s+sánh|cao\s+hơn|thấp\s+hơn|lớn\s+hơn|nhỏ\s+hơn|xếp\s+hạng|nhất|thay\s+đổi|tăng|giảm|chênh\s+lệch|cải\s+thiện|biến\s+động|"
    r"được\s+định\s+nghĩa|trừ\s+capex|điểm\s+phần\s+trăm|số\s+lượng|bao\s+nhiêu\s+%)"
    r")",
    re.I,
)

_QUAL_FORM_V2 = re.compile(
    r"(?:"
    r"^\s*(?:who|where|name|list|describe|explain|summarize|outline|identify|why)\b"
    r"|^\s*(?:when\s+(?:did|was|were|will)|on\s+what\s+date)\b"
    r"|^\s*(?:is|are|was|were|has|have|does|do|did)\b"
    r"|^\s*(?:what|which)\s+(?:was|is|are|were)?\s*(?:the\s+)?(?:key|primary|main|major|nature|purpose|outcome|limitations?|industry|sector|business|products?|services?|geograph\w*|markets?|segments?|risks?|polic\w*|accounting|auditor|independent\s+registered|firm|events?|acquisitions?|debt\s+securities|critical\s+audit|opioid|litigation|legal)\b"
    r"|^\s*(?:as\s+of|in\s+(?:their|its)|at\s+the|under\s+asc)\b[^?]*,\s*(?:is|are|has|have|does|do|did|what|who|where|why|how\s+did)\b"
    r"|^\s*how\s+did\s+.+\s+(?:define|allocate|record)\b"
    r"|^\s*(?:ai|ở\s+đâu|kể\s+tên|liệt\s+kê|mô\s+tả|giải\s+thích|tóm\s+tắt|khi\s+nào|vào\s+ngày\s+nào|tại\s+sao)\b"
    r"|(?:có\s+.+\s+không\b)"
    r")",
    re.I,
)

_PRINTED_ITEM = (
    r"(?:total\s+)?(?:revenues?|net\s+(?:sales|revenues?|income|earnings|ar|accounts?\s+receivable|property,?\s*plant,?\s*(?:and|&)\s*equipment|pp&e|ppne)|"
    r"sales|cost\s+of\s+(?:goods\s+sold|revenue|sales)|cogs|gross\s+profit|operating\s+(?:income|profit)|"
    r"capex|capital\s+expenditure\w*|cash\s+dividends?\s+paid|dividends?\s+paid|pay\s+out\s+in\s+cash\s+dividends|"
    r"cash\s+(?:flow\s+)?(?:from|provided\s+by)\s+operating\s+activities|cash\s+from\s+operations|operating\s+cash\s+flow|"
    r"total\s+(?:assets|current\s+assets|liabilities|current\s+liabilities|stockholders'?\s+equity|shareholders'?\s+equity)|"
    r"inventories|accounts?\s+payable|trade\s+receivables|accounts?\s+receivable|"
    r"property,?\s*plant,?\s*(?:and|&)\s*equipment(?:,?\s*net)?|net\s+pp&e|restructuring\s+costs?|"
    # Vietnamese printed FS line items
    r"doanh\s+thu(?:\s+thuần)?|giá\s+vốn(?:\s+hàng\s+bán)?|lợi\s+nhuận\s+(?:gộp|hoạt\s+động|ròng|sau\s+thuế)|"
    r"chi\s+tiêu\s+vốn|capex|chi\s+đầu\s+tư\s+tài\s+sản\s+cố\s+định|"
    r"tổng\s+(?:tài\s+sản|tài\s+sản\s+ngắn\s+hạn|nợ\s+phải\s+trả|nợ\s+ngắn\s+hạn)|"
    r"hàng\s+tồn\s+kho|khoản\s+phải\s+(?:thu|trả)(?:\s+thuần)?|tài\s+sản\s+cố\s+định\s+ròng)"
)

_DIRECT_LOOKUP_FORM = re.compile(
    rf"(?:"
    rf"(?:what\s+(?:is|was|were)|how\s+much)\b[^?]{{0,140}}\b{_PRINTED_ITEM}\b"
    rf"|\b{_PRINTED_ITEM}\b[^?]{{0,120}}(?:là\s+bao\s+nhiêu)"
    rf")",
    re.I,
)

_MULTI_PART_GUARD = re.compile(
    r"(?:\band\s+(?:how\s+much|what|which|when)\b|\b(?:and|&)\s+(?:cost\s+of|net\s+income|operating|revenue|sales)\b|"
    r"\b(?:each\s+of|both\s+companies)\b)",
    re.I,
)


def first_tool_choice_v2(question: str) -> Optional[str]:
    """Return 'required' for every calculation/comparison/derived-metric question; None (auto) for clear qualitative or single-line direct lookups."""
    if not question or _STRICT_MATH_VETO.search(question):
        return "required"
    if _QUAL_FORM_V2.search(question):
        return None
    if _DIRECT_LOOKUP_FORM.search(question) and not _MULTI_PART_GUARD.search(question):
        return None
    return "required"
