"""File routing by code, no LLM: the R5 rules and the "the selected documents do not have it" router, on catalog lines
(entity, aliases, ticker, doc_type, period, years_covered) or fallback name_candidates. Supports general English financial
reports globally (both SEC filings and international IFRS / annual reports) while keeping ordinary prose from false matches.
"""
from functools import lru_cache
import re
import unicodedata

# Shared corporate legal designators (US + UK/EU/Asia IFRS/general financial reports).
LEGAL_WORDS = frozenset(
    "the and of inc incorporated corp corporation company co ltd limited plc llc lp llp "
    "sa nv ag se bv gmbh srl pty kk oyj ab spa berhad bhd tbk holdings holding group international".split()
)
STOP = LEGAL_WORDS | {"&"}
YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")  # not \b: "FY2015" has no word boundary before the year
# A quarter and its year, in English ("Q2 2023", "second quarter of fiscal year 2023") and Vietnamese ("quý 2 năm 2023", "quý II/2023",
# "quý hai năm tài chính 2023"; diacritics optional). Group 1 = the quarter word, group 2 = the year.
QPAIR = re.compile(r"(q[1-4]|first|second|third|fourth|qu[ýy]\s*(?:[1-4]|iv|i{1,3}|một|hai|ba|tư|bốn))"
                   r"(?:\s*quarter)?\s*(?:of\s*|của\s*)?(?:(?:fiscal|n[ăa]m|t[àa]i\s*ch[íi]nh)\s*)*(?:year\s*)?(?:fy)?\s*[/-]?\s*((?:19|20)\d{2})")
QNUM = {"q1": 1, "q2": 2, "q3": 3, "q4": 4, "first": 1, "second": 2, "third": 3, "fourth": 4,
        "1": 1, "2": 2, "3": 3, "4": 4, "i": 1, "ii": 2, "iii": 3, "iv": 4, "một": 1, "hai": 2, "ba": 3, "tư": 4, "bốn": 4}  # the last row: what follows "quý"


def _fold(s):
    """Strip combining accents so international names ("L'Oréal", "Nestlé", "Moët") match ASCII queries ("L'Oreal", "Nestle")."""
    s = unicodedata.normalize("NFKD", s or "").replace("’", "'").replace("ß", "ss")
    return "".join(ch for ch in s if not unicodedata.combining(ch))


# A fiscal year in two digits: "FY22", "FY'22", "fiscal '22", "năm tài chính 22". Only after these words, and not "FY 10-K", "fiscal 52 weeks".
_SHORT_FY = re.compile(r"(\bfy\s?['’]?|\b(?:fiscal(?:\s+year)?|năm\s+tài\s+chính)\s+['’]?)(\d{2})(?![\d%]|[.,]\d|[\s-]*(?:[kq]|months?|weeks?|tháng|tuần)\b)", re.I)
# A figure of four digits that looks like a year: an amount ("2050 triệu USD", not "in 2022 USD"), or a count after a word that measures ("hơn 2000 nhân viên")
_AMOUNT = re.compile(r"(?<!\d)(?:19|20)\d{2}(?=\s*(?:%|(?:triệu|tỷ|tỉ|nghìn|ngàn|million|billion|thousand|usd|vnd|đồng|dollars?)\b))", re.I)
_YEAR_WORD = re.compile(r"(?:\b(?:in|during|since|fy|fiscal|year|năm|chính)|(?:19|20)\d{2}\s*(?:and|or|vs\.?|và|với|hay|,|-|–))\s*$", re.I)
_COUNT = re.compile(r"(\b(?:than|over|under|about|around|approximately|nearly|almost|least|most|has|have|had|employs?|employed|hired|opened|closed|"
                    r"hơn|trên|dưới|khoảng|gần|có|đạt|vượt|đủ|tuyển|mở|đóng)\s+)(?:19|20)\d{2}(?=\s+(?:nhân viên|người|lao động|cửa hàng|employees|people|workers|stores)\b)", re.I)


# Other ways to write a quarter (R3, 23/12), read as "Q2" / "Q2 2023": "2nd quarter", "2Q23", "Q2'23", "Q2FY23", "second-quarter", "quí 2", "quý thứ hai"
_SHORT_YEAR = r"['’]?(\d{2})(?![\d%]|[.,]\d|\s*%)"
_Q_FORMS = [
    (re.compile(r"\b([1-4])\s?(?:st|nd|rd|th)[\s-]+(?:fiscal\s+)?quarter\b", re.I), r"Q\1"),
    (re.compile(rf"\b([1-4])Q{_SHORT_YEAR}", re.I), r"Q\1 20\2"),
    (re.compile(r"\b([1-4])Q(?=\W|(?:19|20)\d{2}|fy|$)", re.I), r"Q\1 "),
    (re.compile(r"\bQ([1-4])\s?['’](\d{2})(?!\d)", re.I), r"Q\1 20\2"),
    (re.compile(r"\bQ([1-4])(?=fy)", re.I), r"Q\1 "),
    (re.compile(r"\b(first|second|third|fourth)-(?=quarter\b)", re.I), r"\1 "),
    (re.compile(r"\bqu[íi]\s+(?=(?:th[ứu]\s+)?(?:[1-4]|iv|i{1,3}|một|nhất|hai|ba|tư|bốn)(?!\w))", re.I), "quý "),
    *((re.compile(rf"\bqu[ýy]\s+th[ứu]\s+(?:{names})(?!\w)", re.I), f"quý {n}") for n, names in ((1, "1|nh[ấa]t"), (2, "2|hai"), (3, "3|ba"), (4, "4|t[ưu]"))),
]


def full_periods(text):
    """The question as the period rules read it: quarters in one form, two-digit fiscal years in four digits, a figure that looks like a year masked.
    Only the rules read this text; the models get the question as typed."""
    for form, plain in _Q_FORMS:
        text = form.sub(plain, text or "")
    text = _SHORT_FY.sub(lambda m: m.group(1).rstrip("'’") + ("20" if int(m.group(2)) < 50 else "19") + m.group(2), text or "")
    text = _COUNT.sub(r"\1####", text)
    return _AMOUNT.sub(lambda m: m.group(0) if _YEAR_WORD.search(text[:m.start()]) else "####", text)


_VI_Q = r"(?:[1-4]|iv|i{1,3}|một|hai|ba|tư|bốn)"
_EN_Q = r"(?:first|second|third|fourth)"
_QUARTERS = re.compile(
    rf"(?<!\w)(?:(q[1-4])(?!\w)|({_EN_Q})(?=(?:\s*(?:,|and|or|to|vs\.?)\s*(?:the\s+)?{_EN_Q})*[\s-]+(?:fiscal\s+)?quarters?\b)"
    rf"|qu[ýy]\s*({_VI_Q}(?:\s*(?:,|và|với|hay|hoặc|-)\s*{_VI_Q}(?![\w/]|\s*(?:triệu|tỷ|công ty|báo cáo)))*)(?!\w))")


def quarters_named(text):
    """Every quarter the text names, with or without a year, in order: "Q1 and Q2", "quý 1, 2 và 3"."""
    out = []
    for q, ordinal, vi in _QUARTERS.findall(full_periods(text).lower()):
        out += [QNUM[g] for g in (re.findall(_VI_Q, vi) if vi else [q or ordinal])]
    return list(dict.fromkeys(out))


def quarter_pairs(text):
    """Every (year, quarter) the text names, in order, each once: "Q2 2023" and "quý 2 năm 2023" are both (2023, 2)."""
    text = full_periods(text)
    return list(dict.fromkeys((int(y), QNUM[re.sub(r"^qu[ýy]\s*", "", q)]) for q, y in QPAIR.findall(text.lower())))


_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_MONTH = "(?P<month>" + "|".join(rf"{m[:3]}(?:{m[3:]})?" if m[3:] else m for m in _MONTHS) + r")\.?"
_LENGTH = r"(?:quarter|half|period|(?:three|six|nine|thirteen|twenty[- ]six|thirty[- ]nine|3|6|9|13|26|39)\s+(?:months?|weeks?))"
_VI_LENGTH = r"(?:quý|kỳ|(?:ba|sáu|chín|3|6|9)\s+tháng)"
_ENDED = [re.compile(p, re.I) for p in (
    rf"\b{_LENGTH}\s+(?:that\s+)?end(?:ed|ing)\s+(?:on\s+)?{_MONTH}\s*(?P<day>\d{{1,2}})?(?:st|nd|rd|th)?\s*,?\s+(?P<year>(?:19|20)\d{{2}})(?!\d)",
    rf"\b{_LENGTH}\s+(?:that\s+)?end(?:ed|ing)\s+(?:on\s+)?(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s+{_MONTH}\s*,?\s+(?P<year>(?:19|20)\d{{2}})(?!\d)",
    rf"(?<!\w){_VI_LENGTH}\s+kết thúc\s+(?:vào\s+)?(?:(?:ngày\s+)?(?P<day>\d{{1,2}})\s*(?:/|-|tháng)\s*|tháng\s+)(?P<month>\d{{1,2}})\s*(?:/|-|năm)\s*(?P<year>(?:19|20)\d{{2}})(?!\d)")]
_FIRST_MONTHS = [(re.compile(p, re.I), q) for p, q in (
    (r"\bfirst\s+(?:half|six\s+months|6\s+months)\s+of\s+(?:the\s+)?((?:fiscal\s+)?(?:year\s+)?(?:fy\s?)?)((?:19|20)\d{2})(?!\d)", 2),
    (r"\bfirst\s+(?:nine|9)\s+months\s+of\s+(?:the\s+)?((?:fiscal\s+)?(?:year\s+)?(?:fy\s?)?)((?:19|20)\d{2})(?!\d)", 3),
    (r"(?<!\w)(?:(?:sáu|6)\s+tháng\s+đầu|n[ửu]a\s+đầu)\s+(?:của\s+)?((?:năm\s+)?(?:tài chính\s+)?)((?:19|20)\d{2})(?!\d)", 2),
    (r"(?<!\w)(?:chín|9)\s+tháng\s+đầu\s+(?:của\s+)?((?:năm\s+)?(?:tài chính\s+)?)((?:19|20)\d{2})(?!\d)", 3),
    (r"\b(?:h1|1h)\s?((?:fy\s?)?)((?:19|20)\d{2})(?!\d)", 2))]


def name_report_quarters(text, filings):
    """The question with a period end ("the quarter ended June 30, 2023") or the first months of a year ("6 tháng đầu năm 2023") written as the quarter of
    the report that prints them, when `filings` has it. Only to CHOOSE the report: a six-month figure is that report's year-to-date column, not its
    quarter, so nothing else may read this text. The date decides, not the calendar (NIKE's quarter ended November 30, 2023 is its Q2 of fiscal 2024)."""
    quarterly = [f for f in filings if f.fiscal_quarter and f.fiscal_year]

    def by_end(m):
        month, day = m["month"].lower(), m["day"]
        month = int(month) if month.isdigit() else next(n for n, name in enumerate(_MONTHS, 1) if name.startswith(month))
        end = f"{m['year']}-{month:02d}" + (f"-{int(day):02d}" if day else "")
        pairs = {(f.fiscal_quarter, f.fiscal_year) for f in quarterly if (f.period_end or "").startswith(end)}
        return "Q{} {}".format(*pairs.pop()) if len(pairs) == 1 else m.group(0)

    text = re.sub(r"\b(h1|1h)['’]?(\d{2})(?!\d)", r"\1 20\2", text or "", flags=re.I)
    for ended in _ENDED:
        text = ended.sub(by_end, text)
    for first, q in _FIRST_MONTHS:
        text = first.sub(lambda m, q=q: f"Q{q} {m.group(1)}{m.group(2)}" if any((f.fiscal_quarter, f.fiscal_year) == (q, int(m.group(2))) for f in quarterly) else m.group(0), text)
    return text


# Ordinary words of a financial question: never a company name on their own
QUESTION_WORDS = frozenset("""
how which what who whom whose when where why in on at of for by from to between among using based please compare calculate determine true false
explain describe give show list tell is are was were did do does can could would should the a an and or as if its their this that these
those over during across per with within without also both each either neither all any some more most less least not no yes
gaap ifrs usd vnd eur sec form eps ebit ebitda roe roa roic fcf cfo ceo cogs sga capex opex yoy qoq ytd fy q1 q2 q3 q4 us uk eu
net total income revenue revenues sales assets liabilities equity cash flow profit margin annual quarterly quarter year years fiscal
company companies corporation inc corp ltd plc group holdings percent percentage absolute change changed growth rate ratio larger
higher lower bigger greater largest highest lowest reported report reports amount share shareholders statement statements balance sheet
january february march april may june july august september october november december
assume answer here round roughly approximately address has have had given consider suppose identify find provide state note estimate
evaluate analyze analyse assess summarize summarise define you your we our i it he she they there then so but however although while
since because after before about above below into out up down than too very much many few other another such like just only even still
operating free fixed gross return earnings debt current working capital interest depreciation amortization inventory accounts long short
average days turnover quick dividend dividends expenses expense cost costs price prices stock stocks segment segments region regions
dpo dso dio ar ap ppne ppe pp&e p&l m&a roce nopat wacc cagr npv irr pe pb ev
doanh loi tong so hay cho theo trong nam quy tai bao cac nhung mot cua nao bao nhieu cong ty hoi tinh
""".split())
# Words that are part of many company names but say nothing alone: "general and administrative" is not General Motors
ORDINARY = QUESTION_WORDS | frozenset("""
general american america americas national first united states home bank banks financial motor motors air airlines lines canada toronto delta
health care beauty water works foot square materials applied advanced micro devices systems intelligent platform platforms digital solar energy
gas oil power electric technology technologies software communications services solutions industries products global world pacific atlantic
north south east west southwest best buy target block gap visa chase wells mills martin johnson george being depot pdf key cat low fast gold pay bill
consolidated principal public progressive southern northern dollar service business management data supply payment payments instruments trust brands
one two third fifth new york ball news processing machines automatic storage booking parcel street tower apply shall inter
""".split())
PREFIX_MIN_LEN, PREFIX_MIN_COVER = 4, 0.7  # "Pepsi" covers 71 % of "pepsico", "Intel" only 62 % of "intelsat"
TYPO_MIN_LEN = 5  # one wrong letter, never the first (Meilisearch's rule for one typo)
_PROSE_BIGRAMS = frozenset({("capital", "one"), ("new", "york"), ("year", "one"), ("third", "quarter")})

# Investor nicknames/shorthands that differ from the legal stem, keyed by company_key(entity) so subsidiaries keep distinct identity
# ("Coca-Cola Consolidated, Inc." has key "cocacolaconsolidated" and will never falsely claim "Coke").
# Tuple entries: (alias_text, strict_uppercase_if_short_or_ambiguous).
_GLOBAL_NICKNAMES = {
    "cocacola": (("coke", False), ("coca", False)),
    "johnsonjohnson": (("j&j", False), ("jnj", False)),
    "proctergamble": (("p&g", False),),
    "bankofamerica": (("bofa", False),),
    "jpmorganchase": (("jpm", True),),
    "goldmansachs": (("gs", True),),
    "morganstanley": (("ms", True),),
    "generalelectric": (("ge", True),),
    "citigroup": (("citi", True), ("citibank", False)),
    "alphabet": (("google", False), ("youtube", False)),
    "metaplatforms": (("facebook", False), ("fb", True)),
    "amazoncom": (("aws", True),),
    "amazon": (("aws", True),),
    "microsoft": (("azure", False),),
    "infosys": (("infy", False),),
    "taiwansemiconductormanufacturing": (("tsmc", False),),
    "lvmhmoethennessylouisvuitton": (("louis vuitton", False), ("lv", True)),
    "glaxosmithkline": (("gsk", False),),
    "bp": (("bp", True),),
}

_AUDITOR_GUARD = re.compile(
    r"\b(?:deloitte|ernst\s*(?:&|and)\s*young|kpmg|pricewaterhouse|pwc|grant\s+thornton|bdo|mazars|rsm|baker\s+tilly)\b", re.I
)
SUBSIDIARIES = re.compile(r"\b(?:(?:and|&)\s+)?(?:its\s+)?(?:consolidated\s+)?subsidiar(?:y|ies)(?:\s+companies)?\b", re.I)
_DOTTED_LEGAL = re.compile(r"\b(?:p\.l\.c\.?|s\.a\.?|n\.v\.?|b\.v\.?|s\.r\.l\.?|l\.l\.?[cp]\.?)(?!\w)", re.I)


def _strip_dotted_legal(s):
    s = _fold(s)
    s = re.sub(r"\b([A-Za-z])\.(?=[A-Za-z](?:\.|\b))", r"\1", s)  # p.l.c. -> plc, s.a. -> sa
    return s


def company_words(name):
    """The words of a company name without its legal form: "NIKE, Inc. and Subsidiaries" -> ["nike"], "Intelsat S.A." -> ["intelsat"].
    "&" separates words like "and" does ("Johnson & Johnson" = "Johnson and Johnson")."""
    s = SUBSIDIARIES.sub(" ", _strip_dotted_legal(name).lower())
    return [w for w in re.findall(r"[^\W_]+", s) if w not in LEGAL_WORDS]


def company_key(name):
    """Same key = same company: the words written together, so "Wal-Mart" and "Walmart" agree. Exact equality only: "Coca-Cola"
    and "Coca-Cola Consolidated" are two companies. A renamed company (Wal-Mart Stores -> Walmart) needs its aliases."""
    return "".join(company_words(name))


def _bare(name):
    """A catalog name without its "and Subsidiaries" tail or dotted foreign legal suffix."""
    return SUBSIDIARIES.sub(" ", _DOTTED_LEGAL.sub(" ", _fold(name or "")))


def plain_words(s):
    s = re.sub(r"['’]s\b", "", _fold(s).lower())  # possessive: "A.R.G.C.'s" -> "A.R.G.C."
    return re.findall(r"[a-z0-9&]+", s)


def words(s):
    """Lower-case words, plus every run of single letters written together: "A.R.G.C. Limited" -> a, r, g, c, argc, limited."""
    f = re.sub(r"['’]s\b", "", _fold(s).lower())
    runs = re.findall(r"(?:\b[a-z]\b[^a-z0-9&]*){2,}", f)
    return plain_words(s) + ["".join(re.findall(r"[a-z]", r)) for r in runs]


def joined(ws):
    """Words plus every two neighbours written together: "WAL-MART STORES" -> wal, mart, walmart, ..."""
    return set(ws) | {a + b for a, b in zip(ws, ws[1:])}


def name_tokens(entity):
    return {w for w in joined(words(_bare(entity))) if w not in STOP and len(w) >= 3}


def _auto_shorthands(entity):
    """Generate "j&j"/"jnj" from "X & Y" (without stop words) and "bofa" from "Bank of America"."""
    cleaned = _bare(entity).lower()
    out = []
    m = re.match(r"^\s*([a-z]+)\s*(?:&|and)\s*([a-z]+)\s*$", re.sub(r"[,.;]", "", cleaned))
    if m and m.group(1) not in STOP and m.group(2) not in STOP:
        a, b = m.group(1)[0], m.group(2)[0]
        out.extend([(f"{a}&{b}", False), (f"{a}n{b}", False)])
    raw_ws = [w for w in re.findall(r"[a-z]+", cleaned) if w not in LEGAL_WORDS - {"of"}]
    if len(raw_ws) == 3 and raw_ws[1] == "of" and raw_ws[0] not in LEGAL_WORDS and raw_ws[2] not in LEGAL_WORDS:
        out.append((f"{raw_ws[0][0]}of{raw_ws[2][0]}", False))
    return out


def _nickname_specs(card):
    specs = []
    for src in [card.get("entity")] + list(card.get("aliases") or []):
        if not src:
            continue
        k = company_key(src)
        specs.extend(_GLOBAL_NICKNAMES.get(k, ()))
        specs.extend(_auto_shorthands(src))
    return list(dict.fromkeys(specs))


def names(card):
    """Name tokens of a catalog line: entity + aliases (+ joined neighbours) + initials + ticker + safe global nicknames."""
    toks = name_tokens(card.get("entity")).union(*[name_tokens(a) for a in card.get("aliases") or []])
    initials = "".join(w[0] for w in words(_bare(card.get("entity"))) if w not in STOP and len(w) >= 3)
    ticker = _fold(card.get("ticker") or "").lower()
    nicks = {n for n, _ in _nickname_specs(card) if " " not in n}
    return toks | ({initials} if len(initials) >= 3 else set()) | ({ticker} if len(ticker) >= 2 else set()) | nicks


def _one_edit(a, b):
    """The two different words are one letter apart: one replaced, added, removed, or two neighbours swapped."""
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return len(a) != len(b) and (a[i + 1:] == b[i:] or a[i:] == b[i + 1:]) or len(a) == len(b) and (a[i + 1:] == b[i + 1:] or a[i + 1] == b[i] and a[i] == b[i + 1] and a[i + 2:] == b[i + 2:])


@lru_cache(maxsize=2048)
def _code_rx(code):
    return re.compile(rf"(?<![\w&]){re.escape(code.upper())}(?![\w&])")


@lru_cache(maxsize=2048)
def _cap_rx(toks):
    name = r"\W+(?:(?:of|and|the|&)\W+)?".join(f"{t[0].upper()}(?i:{re.escape(t[1:])})" for t in toks)
    return re.compile(rf"\b{name}\b" if len(toks) > 1 else rf"(?<=\S\s){name}\b|\b{name}['’]s\b")


def _written(code, fq, plain):
    """A ticker or initials: in capitals when short (< 3 chars) or an ordinary word ("KEY", "ALL", "GS", "BP"), in any case otherwise."""
    if code in ORDINARY or len(code) < 3:
        return bool(_code_rx(code).search(fq))
    return code in plain


def _capitalised(toks, fq):
    """A company whose whole name is ordinary words (Target, General Motors) needs capitals; a one-word name must also be inside the sentence or possessive."""
    return bool(_cap_rx(tuple(toks)).search(fq))


def _match_nickname(fq, plain, nick_specs):
    for alias, strict_upper, rx_pair in nick_specs:
        if " " in alias:
            if rx_pair[0].search(fq):
                return 2
            continue
        if strict_upper or len(alias) <= 2 or alias in ORDINARY:
            if rx_pair[0].search(fq):
                return 2
            continue
        if alias == "coke":
            casual = fq == fq.lower()
            if (casual and "coke" in plain) or rx_pair[0].search(fq):
                return 2
            continue
        if alias in plain or rx_pair[0].search(fq):
            return 2
    return 0


def _compile_nick(alias, strict_upper):
    if " " in alias:
        return (re.compile(rf"(?<!\w){re.escape(alias)}(?!\w)", re.I),)
    if strict_upper or len(alias) <= 2 or alias in ORDINARY:
        return (_code_rx(alias),)
    if alias == "coke":
        return (re.compile(r"(?<![\w&])Coke(?![\w&])|\bcoke['’]s\b"),)
    return (re.compile(rf"(?<![\w&]){re.escape(alias)}(?![\w&])", re.I),)


@lru_cache(maxsize=2048)
def _card_profile(entity, aliases, ticker):
    card = {"entity": entity, "aliases": list(aliases), "ticker": ticker or None}
    names_ = [_bare(n) for n in [entity] + list(aliases) if n]
    initials = "".join(w[0] for w in words(_bare(entity)) if w not in STOP and len(w) >= 3)
    tick = _fold(ticker or "").lower()
    parts = [[w for w in plain_words(n) if w not in STOP] for n in names_]
    part_specs = []
    for toks in parts:
        if toks:
            t_toks = tuple(toks)
            phrase = r"\W+(?:(?:of|and|the|&)\W+)?".join(re.escape(t) for t in toks)
            part_specs.append((t_toks, "".join(toks), all(t in ORDINARY for t in toks),
                               _cap_rx(t_toks), re.compile(rf"\b{phrase}['’]s\b", re.I)))
    distinctive = frozenset(w for n in names_ for w in words(n) if w not in STOP and w not in ORDINARY and len(w) >= 3)
    pairs = frozenset(a + b for toks in parts for a, b in zip(toks, toks[1:]) if a not in ORDINARY or b not in ORDINARY)
    heads = frozenset(toks[0] for toks in parts if toks)
    two_prefixes = tuple(_cap_rx(tuple(toks[:2])) for toks in parts if len(toks) > 2)
    nicks = tuple((a, su, _compile_nick(a, su)) for a, su in _nickname_specs(card))
    return initials, tick, tuple(part_specs), distinctive, pairs, heads, two_prefixes, nicks


def _question_prep(question):
    fq = _fold(question)
    plain = [w for w in plain_words(fq) if w not in STOP]
    plain_set = set(plain)
    grams = {"".join(plain[i:i + n]) for n in range(1, 5) for i in range(len(plain) - n + 1)} | set(words(fq))
    tokens = re.findall(r"[A-Za-z0-9&]+", re.sub(r"['’]s\b", "", fq))
    capitals = {t.lower() for t in tokens if t != t.lower()}
    first = tokens[0].lower() if tokens else ""
    casual = fq == fq.lower()
    asked = tuple(w for w in plain if w not in ORDINARY and (casual or w in capitals))
    return fq, plain_set, grams, capitals, first, casual, asked


def _level_prepped(prep, card):
    fq, plain, grams, capitals, first, casual, asked = prep
    initials, tick, part_specs, distinctive, pairs, heads, two_prefixes, nicks = _card_profile(
        str(card.get("entity") or ""),
        tuple(a for a in (card.get("aliases") or ()) if isinstance(a, str)),
        str(card.get("ticker") or ""),
    )
    if len(tick) >= 2 and _written(tick, fq, plain) or len(initials) >= 3 and _written(initials, fq, plain):
        return 1
    for toks, joined_toks, all_ord, cap_rx, poss_rx in part_specs:
        if len(toks) == 1 and len(toks[0]) < 3:
            if _written(toks[0], fq, plain):
                return 1
        elif all_ord:
            if cap_rx.search(fq):
                return 1
            if len(toks) >= 2 and joined_toks in grams and toks not in _PROSE_BIGRAMS and (casual or poss_rx.search(fq)):
                return 1
        elif joined_toks in grams:
            return 1
    if pairs & grams or any(t not in plain or casual or (t in capitals and (t in heads or t != first)) for t in distinctive & grams):
        return 2
    if any(rx.search(fq) for rx in two_prefixes):
        return 2
    if any(len(w) >= PREFIX_MIN_LEN and t.startswith(w) and len(w) / len(t) >= PREFIX_MIN_COVER for w in asked for t in distinctive):
        return 3
    if any(len(w) >= TYPO_MIN_LEN and w[0] == t[0] and w != t and _one_edit(w, t) for w in asked for t in distinctive):
        return 4
    return _match_nickname(fq, plain, nicks)


def _level(question, plain, grams, card):
    """How the question names this company: 1 full name, ticker or initials; 2 a distinctive word/nickname; 3 a beginning of one; 4 one letter off; 0 no."""
    return _level_prepped(_question_prep(question), card)


def company_matches(question, cards):
    """{index of a card: level (see _level)} for the catalog lines the question names; the one place a question is matched to company names.
    A false match forces the search onto the wrong filing, a missed one leaves the choice to the planner, so anything doubtful is not a match.
    A word one letter off counts only when it points at a single company."""
    prep = _question_prep(question)
    found = {i: lv for i, c in enumerate(cards) if (lv := _level_prepped(prep, c))}
    typos = {re.sub(r"[^a-z0-9]", "", (cards[i].get("entity") or "").lower()) for i, lv in found.items() if lv == 4}
    return {i: lv for i, lv in found.items() if lv < 4 or len(typos) == 1}


def years_of(card):
    """The year the period ends and the fiscal year the filing prints, when known."""
    m = YEAR.search(card.get("period") or "")
    return ({int(m[0])} if m else set()) | ({card["fiscal_year"]} if card.get("fiscal_year") else set())


YRANGE = re.compile(r"((?:19|20)\d{2})\s*(?:to|through|until|-|–|—)\s*(?:fy\s*|fiscal\s+(?:year\s+)?)?((?:19|20)\d{2})(?!\d)")


def question_years(question, ranges=False):
    """Years the question names; ranges: also the years inside "2023 to 2025" / "2023-2025" (a three-year trend needs 2024)."""
    question = full_periods(question)
    ys = {int(y) for y in YEAR.findall(question)}
    if ranges:
        for a, b in YRANGE.findall(question.lower()):
            if 0 < int(b) - int(a) <= 10:
                ys |= set(range(int(a), int(b) + 1))
    return ys


def named_docs(question, ws, cards):
    return [ws[i] for i in sorted(company_matches(question, [cards.get(d, {}) for d in ws]))]


def year_uncertain(card):
    """True when the filing's fiscal year came from unconfirmed rule extraction or was flagged unverified at upload."""
    confirmed = bool(card.get("catalog_confirmed"))
    if confirmed:
        return False
    return card.get("catalog_source") == "rule" or "fiscal_year" in (card.get("catalog_unverified") or ())


# "with" / "or" and the Vietnamese joining words split the clauses too (demo check 10/12: "Nike in FY2021 with Coca-Cola in FY2022" gave both
# years to both companies and a false "Assumed: FY2021 from the comparative column" line; gold v2 mdg_b20_001/005, mdg_b12_008). A clause naming
# no company joins the one before it (clause_periods), so a split inside one company's clause changes nothing.
_CLAUSE_SEP = re.compile(
    r"(?:\s*;\s*|\s*,\s*(?:and\b|while\b|whereas\b|còn\b|và\b)?|\s+\b(?:vs\.?|versus|compared\s+(?:to|with)|with|or|while|whereas)\b\s+|\s+\band\b\s+"
    r"|\s+(?:so\s+với|với|và|còn|hay|hoặc)\s+)",
    re.I,
)


def _is_trailing_shared_year(seg_text, seg_card):
    """True for short trailing modifiers ("and AMD in fiscal 2025"), False for full independent clauses ("and in how many lawsuits ... had J&J been named according to its FY2018 10-K?")."""
    if re.search(r"\b(?:its|their)\s+(?:fy|fiscal|(?:19|20)\d{2})\b", seg_text, re.I):
        return False
    m = YEAR.search(seg_text) or QPAIR.search(seg_text.lower())
    if not m:
        return False
    prefix = seg_text[: m.start()]
    comp_words = set(words(_bare(seg_card.get("entity")))) | name_tokens(seg_card.get("entity"))
    extra = [w for w in plain_words(prefix) if w not in comp_words and w not in STOP and w not in {"in", "for", "during", "of", "fiscal", "year", "fy", "q1", "q2", "q3", "q4", "first", "second", "third", "fourth", "quarter"}]
    return len(extra) <= 2


def clause_periods(question, cards_list, matched_all=None):
    """Per-company (years_set, quarter_pairs_list) across multi-clause questions.

    Fast path skips splitting whenever fewer than two distinct companies match or no year/quarter appears. When splitting runs, only tests
    against unique matched company templates (~2-3 cards instead of all cards) to stay sub-millisecond.
    """
    question = full_periods(question)
    global_y = question_years(question, ranges=True)
    global_qp = quarter_pairs(question)
    if matched_all is None:
        matched_all = company_matches(question, cards_list)
    if not matched_all or (not global_y and not global_qp):
        return {i: (set(global_y), list(global_qp)) for i in matched_all}

    rep_idx, rep_cards = [], []
    seen_ck = set()
    for i in sorted(matched_all):
        ck = company_key(cards_list[i].get("entity") or str(i))
        if ck not in seen_ck:
            seen_ck.add(ck)
            rep_idx.append(i)
            rep_cards.append(cards_list[i])
    if len(seen_ck) < 2:
        return {i: (set(global_y), list(global_qp)) for i in matched_all}

    segs = [s.strip() for s in _CLAUSE_SEP.split(question) if s.strip()]
    if len(segs) < 2:
        return {i: (set(global_y), list(global_qp)) for i in matched_all}
    seg_matches = [{rep_idx[k] for k in company_matches(seg, rep_cards)} for seg in segs]
    distinct = {company_key(cards_list[i].get("entity") or str(i)) for m in seg_matches for i in m}
    if len(distinct) < 2:
        return {i: (set(global_y), list(global_qp)) for i in matched_all}

    blocks = []
    lead_y, lead_qp = set(), []
    for seg, m in zip(segs, seg_matches):
        sy = question_years(seg, ranges=True)
        sqp = quarter_pairs(seg)
        keys = {company_key(cards_list[i].get("entity") or str(i)) for i in m}
        if not keys:
            if blocks:
                blocks[-1]["segs"].append(seg)
                blocks[-1]["y"] |= sy
                blocks[-1]["qp"] = list(dict.fromkeys(blocks[-1]["qp"] + sqp))
            else:
                lead_y |= sy
                lead_qp = list(dict.fromkeys(lead_qp + sqp))
        elif blocks and keys == blocks[-1]["keys"]:
            blocks[-1]["segs"].append(seg)
            blocks[-1]["indices"] |= m
            blocks[-1]["y"] |= sy
            blocks[-1]["qp"] = list(dict.fromkeys(blocks[-1]["qp"] + sqp))
        else:
            first = YEAR.search(seg) or QPAIR.search(seg.lower())
            leads = bool(first) and not company_matches(seg[: first.start()], [cards_list[i] for i in m])
            blocks.append({"segs": [seg], "keys": keys, "indices": set(m), "y": sy, "qp": sqp, "leads": leads})

    last_y_block = max((bi for bi, b in enumerate(blocks) if b["y"] or b["qp"]), default=-1)
    share_last = False
    if last_y_block == len(blocks) - 1 and last_y_block >= 0:
        lb = blocks[last_y_block]
        rep_card = cards_list[next(iter(lb["indices"]))]
        share_last = _is_trailing_shared_year(" ".join(lb["segs"]), rep_card)

    out = {}
    for idx in matched_all:
        ck = company_key(cards_list[idx].get("entity") or str(idx))
        own_bis = [bi for bi, b in enumerate(blocks) if ck in b["keys"]]
        if not own_bis:
            out[idx] = (set(global_y), list(global_qp))
            continue
        cy = set().union(*(blocks[bi]["y"] for bi in own_bis)) | lead_y
        cp = list(dict.fromkeys(p for bi in own_bis for p in blocks[bi]["qp"])) or list(lead_qp)
        if not cy and not cp and share_last and own_bis[0] < last_y_block:
            cy = set(blocks[last_y_block]["y"])
            cp = list(blocks[last_y_block]["qp"])
        elif not cy and not cp:  # no period of its own: the period written BEFORE the company of the clause before ("the FY2017 tax rate of Coca-Cola
            # and PepsiCo", "in FY2017: Coca-Cola or PepsiCo"), not one written after it ("J&J's FY2018 revenue, and CVS's goodwill": J&J's own year)
            prev = next((blocks[bi] for bi in range(own_bis[0] - 1, -1, -1) if blocks[bi]["y"] or blocks[bi]["qp"]), None)
            if prev and prev["leads"]:
                cy, cp = set(prev["y"]), list(prev["qp"])
        out[idx] = (cy, cp)
    return out


def candidate_docs(question, ws, cards):
    """Fallback matching against non-auditor `name_candidates` when a document's primary catalog entity is missing/unmatched."""
    out = []
    for d in ws:
        c = cards.get(d, {})
        cands = [n for n in (c.get("name_candidates") or []) if isinstance(n, str) and n.strip() and not _AUDITOR_GUARD.search(n)]
        if not cands:
            continue
        if any(company_matches(question, [{**c, "entity": cand, "aliases": []}]) for cand in cands):
            out.append(d)
    return out


def _filter_company_docs(co_docs, cards, cy, cp):
    """Filter one company's filings by its clause year/quarter, keeping comparative/uncertain filings cleanly instead of dropping the company."""
    if not cy and not cp:
        return list(co_docs)
    pair_years = {y for y, _ in cp}
    annual_y = cy - pair_years
    chosen = []
    for d in co_docs:
        c = cards.get(d, {})
        dy = years_of(c)
        dq = c.get("fiscal_quarter")
        fy = c.get("fiscal_year")
        if year_uncertain(c) or not dy:
            chosen.append(d)
            continue
        if cp and any((fy == y or y in dy) and (dq == q or dq is None) for y, q in cp):
            chosen.append(d)
            continue
        if annual_y and (dy & annual_y) and not cp:
            chosen.append(d)
            continue
        if annual_y and cp and (dy & annual_y) and dq is None:
            chosen.append(d)
    if chosen:
        return chosen
    # Comparative columns fallback ("AMD 2022" inside FY2024's table headers)
    comp = [d for d in co_docs if cy & set((cards.get(d, {}).get("years_covered") or []))]
    if comp:
        return comp
    # Safe relaxation: never drop a matched company completely just because period metadata did not match
    return list(co_docs)


def r5(question, ws, cards):
    """Filings the question names and of the year/quarter each clause asks. Relaxes on comparative columns, empty/unverified periods,
    and empty catalog entities (`name_candidates`); returns None when nothing in the scope matches (caller falls back to R4)."""
    qy = question_years(question, ranges=True)
    cards_list = [cards.get(d, {}) for d in ws]
    named = named_docs(question, ws, cards)
    if not named:
        rescued = candidate_docs(question, ws, cards)
        if rescued:
            named = rescued
        else:
            return [d for d in ws if years_of(cards.get(d, {})) & qy] or None
    else:
        # Also rescue any empty-entity catalog docs whose `name_candidates` match the question alongside named docs
        empty_ws = [d for d in ws if d not in named and not (cards.get(d, {}).get("entity") or "").strip()]
        if empty_ws:
            named = [d for d in ws if d in set(named) | set(candidate_docs(question, empty_ws, cards))]

    idx_by_doc = {d: i for i, d in enumerate(ws)}
    # Ensure candidate-rescued docs use their matched candidate temporarily for clause period extraction
    effective_cards = []
    for i, c in enumerate(cards_list):
        if (c.get("entity") or "").strip():
            effective_cards.append(c)
        else:
            cands = [n for n in (c.get("name_candidates") or []) if isinstance(n, str) and not _AUDITOR_GUARD.search(n)]
            effective_cards.append({**c, "entity": cands[0] if cands else ""})

    per_idx = clause_periods(question, effective_cards, matched_all={idx_by_doc[d]: 1 for d in named})
    groups = {}
    for d in named:
        i = idx_by_doc[d]
        ck = company_key(effective_cards[i].get("entity")) or d
        groups.setdefault(ck, []).append(d)

    out = []
    for ck, co_docs in groups.items():
        cy = set().union(*(per_idx.get(idx_by_doc[d], (qy, []))[0] for d in co_docs))
        cp = list(dict.fromkeys(p for d in co_docs for p in per_idx.get(idx_by_doc[d], (set(), []))[1]))
        out.extend(_filter_company_docs(co_docs, cards, cy, cp))
    seen = set(out)
    return [d for d in ws if d in seen] if out else named


def coverage(card):
    """Years with figures (table headers, period year, printed fiscal year); None = unknown, never used to refuse: no period (8-K), or
    no year read from the table headers (a scan whose columns read "30 4 09")."""
    m = YEAR.search(card.get("period") or "")
    if not m or not card.get("years_covered"):
        return None
    return set(card.get("years_covered") or []) | years_of(card)


def year_rule(question, ws, cards):
    """Missing years, then missing (quarter, fiscal year) pairs, among the filings of the companies the question names. A quarter is
    covered by that quarter's report or the annual report of that fiscal year; an unknown coverage or fiscal label never refuses."""
    qy = question_years(question)
    named = named_docs(question, ws, cards)
    if not named or not qy:
        return []
    cov = [coverage(cards.get(d, {})) for d in named]
    if any(c is None for c in cov):
        return []
    missing = [y for y in sorted(qy) if not any(y in c for c in cov)]
    for y, q in quarter_pairs(question):
        cs = [cards.get(d, {}) for d in named]
        has = any(c.get("fiscal_year") == y and c.get("fiscal_quarter") in (q, None) for c in cs)
        if not has and all(c.get("fiscal_year") for c in cs):
            missing.append(f"Q{q} FY{y}")
    return missing
