"""G3: which of the selected documents a question is about, decided by code (no model call).

1. @file mentions (sent as document ids, not parsed from the text) are the strongest signal: exactly those documents. A company or
   year in the text that the tagged documents do not have is not a reason to stop: the answer covers the tagged documents and says
   what it could not cover.
2. Otherwise the companies the question names (catalog names: entity, aliases, initials, ticker; catalog_route.names) and its years
   go through target_resolver.resolve. Several documents for one target -> a default by rule (latest period; resolve already
   prefers the 10-K), stated in `understood`, with the other documents as `alternatives`. Never a blocking question.
3. No company named: no decision here (the planner chooses among the selected documents).
"""
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from app.modules.query_router.catalog_route import candidate_docs, clause_periods, company_key, company_matches, name_report_quarters, question_years, quarter_pairs, quarters_named, year_uncertain
from app.modules.query_router.target_resolver import Filing, Target, alignment_note, resolve

FISCAL = re.compile(r"\bfy\s?\d{2,4}\b|\bfiscal\b|năm tài chính", re.I)
CALENDAR = re.compile(r"\bcalendar\b|năm dương lịch", re.I)
# "a year earlier" / "prior year" next to a named year also needs the year before (the earlier report)
RELATIVE = re.compile(r"\b(?:a|one) year (?:earlier|before|ago)\b|\b(?:previous|prior|preceding) (?:fiscal )?year\b|\bthe year before\b|"
                      r"\byear[- ]over[- ]year\b|\byoy\b|năm trước|cùng kỳ năm", re.I)
LINK = r"(?:and|or|vs\.?|versus|with|against|và|với|hay)"  # the words that list one company after another
# a report type the question names: only that type of the company's documents, when it has one
FORMS = {"8-K": re.compile(r"\b8-?K\b", re.I), "10-Q": re.compile(r"\b10-?Q\b", re.I), "10-K": re.compile(r"\b10-?K\b", re.I),
         "earnings release": re.compile(r"\b(?:earnings|press) release\b", re.I)}


@dataclass
class ScopeDoc:
    document_id: str
    label: str  # "Company | form | FY2024" (orchestrator.document_label)
    card: Dict  # orchestrator.catalog_card (entity, aliases, ticker, ...)
    filing: Filing
    years_covered: List[int] = field(default_factory=list)


@dataclass
class TargetDecision:
    document_ids: List[str] = field(default_factory=list)  # documents the search is forced to; empty = the planner chooses
    understood: str = ""  # shown above the answer
    alternatives: List[Dict[str, str]] = field(default_factory=list)  # [{"document_id", "label"}] other documents that also match
    notes: List[str] = field(default_factory=list)  # for the answer prompt
    rule: str = "none"  # mentions | resolved | none
    from_later: bool = False  # a year is read from a later report's comparative column (the input policy's note for it is then left out)


# The note for what the line above the answer already shows (prompt review 19/11, problem 2: answers opened by repeating it)
SHOWN = "Shown to the user above your answer, so use it and do not repeat it: "


def _named(question: str, docs: Sequence[ScopeDoc]) -> List[ScopeDoc]:
    matches = company_matches(question, [d.card for d in docs])
    return [docs[i] for i in sorted(matches)]


def understood_line(labels: Sequence[str], vi: bool, extra: str = "") -> str:
    """The line shown above an answer: the documents the question was understood to be about (chosen by code here, or by the planner)."""
    listed = "; ".join(labels)
    return (f"Tôi hiểu câu hỏi về: {listed}." if vi else f"I understood the question as about: {listed}.") + (f" {extra}" if extra else "")


def no_company_line(labels: Sequence[str], vi: bool) -> str:
    """The line above an answer to a question naming no company when the planner searched only some of the selected companies (B2, 26/11): it says so,
    and the chooser right under it lets the user pick another company."""
    listed = "; ".join(labels)
    return (f"Câu hỏi không nêu tên công ty; tôi hiểu là về: {listed}. Muốn hỏi công ty khác, hãy chọn ngay bên dưới." if vi else
            f"The question names no company; I understood it as about: {listed}. To ask about another company, pick it just below.")


_ABOUT = {True: "Tôi hiểu câu hỏi về: ", False: "I understood the question as about: "}


def merge_understood(asked: str, understood: str, vi: bool) -> str:
    """One line for how the question was understood: the standalone question a follow-up was rewritten into (or that a click asks again), then the
    documents and assumptions of `understood` (understood_line). Said once, above the answer, not again inside it (system test 18/11, D5)."""
    if not asked:
        return understood
    head = f"Tôi hiểu câu hỏi là: “{asked}”" if vi else f"I understood the question as: “{asked}”"
    if not understood:
        return head + "."
    if understood.startswith(_ABOUT[vi]):
        return head + (", về: " if vi else ", about: ") + understood[len(_ABOUT[vi]):]
    return f"{head}. {understood}"


def _understood(docs: Sequence[ScopeDoc], vi: bool, extra: str = "") -> str:
    return understood_line([d.label for d in docs], vi, extra)


def _hint(vi: bool) -> str:
    return ("End the answer with one short sentence telling the user that if this is not what they meant, they can tag the right file "
            "with @ or name the company / year." + (" Write that sentence in Vietnamese." if vi else ""))


def from_mentions(question: str, docs: Sequence[ScopeDoc], mentions: Sequence[str], vi: bool, shown: bool = True) -> TargetDecision:
    tagged = [d for d in docs if d.document_id in set(mentions)]
    tagged_keys = {company_key(d.filing.company) for d in tagged}
    others = sorted({d.card.get("entity") or d.label for d in _named(question, docs) if company_key(d.filing.company) not in tagged_keys})
    covered = {y for d in tagged for y in ([d.filing.fiscal_year] if d.filing.fiscal_year else []) + d.years_covered}
    missing_years = sorted(y for y in question_years(question) if covered and y not in covered)
    gaps = others + [f"FY{y}" for y in missing_years]
    out = TargetDecision([d.document_id for d in tagged], rule="mentions")
    if gaps:
        what = ", ".join(gaps)
        out.understood = _understood(tagged, vi, (f"(Câu hỏi nhắc {what}, nhưng không có trong file được tag.)" if vi else
                                                  f"(The question mentions {what}, which the tagged files do not cover.)"))
        out.notes.append(f"Answer ONLY for the tagged sources ({'; '.join(d.label for d in tagged)}). The question also mentions {what}, which "
                         + ("the tagged sources do not cover; this is shown to the user above your answer, so do not repeat it, and give no figures for it."
                            if shown else "the tagged sources do not cover: say so in one sentence, without figures for it."))
        out.notes.append(_hint(vi))
    else:
        out.understood = _understood(tagged, vi)
        out.notes.append(f"The user tagged these sources: {'; '.join(d.label for d in tagged)}. Answer for them.")
    return out


def _unmatched_names(question: str, docs: Sequence[ScopeDoc]) -> List[str]:
    """Capitalised terms (not ordinary words) that no selected document's catalog names: "TD" when the catalog only says
    "The Toronto-Dominion Bank" and no ticker was confirmed."""
    from app.modules.query_router.planner import CatalogEntry, name_candidates  # local import: planner imports the LLM client

    return name_candidates(question, [CatalogEntry(d.document_id, d.filing.company, d.filing.form, "", "") for d in docs])


def _lists_an_unmatched_name(question: str, docs: Sequence[ScopeDoc]) -> bool:
    """A name no catalog carries written next to a listing word: "Pepsi and Coke", "RBC vs TD", "BofA, JPMorgan"."""
    return any(re.search(rf"(?:\b{LINK}|,)\s+(?:of\s+|của\s+)?{re.escape(t)}(?!\w)|(?<!\w){re.escape(t)}(?:['’]s)?(?:\s+{LINK}\b|,)", question, re.I)
               for t in _unmatched_names(question, docs))


def from_names(question: str, docs: Sequence[ScopeDoc], vi: bool, shown: bool = True) -> TargetDecision:
    named = _named(question, docs)
    if not named or _lists_an_unmatched_name(question, docs):  # "Pepsi and Coke": forcing an incomplete subset would hide the other report from the planner
        return TargetDecision()
    # If any empty-entity doc in scope matches via fallback `name_candidates`, leave the full scope to the planner rather than forcing around it
    empty_docs = [d for d in docs if not (d.card.get("entity") or "").strip()]
    if empty_docs and candidate_docs(question, [d.document_id for d in empty_docs], {d.document_id: d.card for d in empty_docs}):
        return TargetDecision()

    question = name_report_quarters(question, [d.filing for d in named])
    by_id = {d.document_id: d for d in docs}
    basis = "fiscal" if FISCAL.search(question) else ("calendar" if CALENDAR.search(question) else "unspecified")
    cards_list = [d.card for d in docs]
    per_idx = clause_periods(question, cards_list)
    idx_by_id = {d.document_id: i for i, d in enumerate(docs)}
    rel = bool(RELATIVE.search(question))

    companies = list(dict.fromkeys(d.filing.company for d in named))
    targets, matched_resolutions = [], []
    forms = [f for f, rx in FORMS.items() if rx.search(question)]
    has_form = {company_key(d.filing.company) for d in docs if d.filing.form in forms}
    filings = [d.filing for d in docs if not forms or company_key(d.filing.company) not in has_form or d.filing.form in forms]

    chosen, alternatives, assumptions = [], [], []
    # quarters written without their own year ("Q1 and Q2 2023", "doanh thu quý 1"); with several companies only when no quarter has one (whose is it?)
    quarters = quarters_named(question) if len({company_key(c) for c in companies}) == 1 or not quarter_pairs(question) else []
    replaces: Dict[str, str] = {}  # alternative -> the chosen document it would replace (same company, other period or report)
    for c in companies:
        ck = company_key(c)
        c_docs = [d for d in docs if company_key(d.filing.company) == ck]
        cy = set().union(*(per_idx.get(idx_by_id[d.document_id], (set(), []))[0] for d in c_docs))
        cp = list(dict.fromkeys(p for d in c_docs for p in per_idx.get(idx_by_id[d.document_id], (set(), []))[1]))
        if rel:
            cy |= {y - 1 for y in cy}
        asked_years = cy | {y for y, _ in cp}
        written = len(cp)
        for q in (q for q in quarters if q not in {x for _, x in cp}):
            held = [d.filing.fiscal_year for d in c_docs if d.filing.fiscal_quarter == q and d.filing.fiscal_year and (not asked_years or d.filing.fiscal_year in asked_years)]
            if held:
                cp += [(y, q) for y in (sorted(set(held)) if asked_years else [max(held)])]
                if not asked_years:
                    assumptions.append(f"{c} FY{max(held)} Q{q} " + ("(câu hỏi không nêu năm: lấy năm mới nhất)" if vi else "(no year asked: the latest one)"))
        if len(cp) > written:  # in order of time, the quarters that got their year here included
            cp.sort()
        c_annual = sorted(cy - {y for y, _ in cp}) or ([None] if not cp else [])
        c_targets = [Target(c, y, basis, q) for y, q in cp] + [Target(c, y, basis) for y in c_annual]
        targets.extend(c_targets)
        res_list = resolve(c_targets, filings)
        matched_resolutions.extend(res_list)
        for r in res_list:
            ids = [i for i in r.document_ids if i in by_id]
            if r.target.year is not None:
                # Safe filter relaxation: never hide unverified/rule-year filings of the matched company
                uncertain_ids = [d.document_id for d in c_docs if year_uncertain(d.card) and d.document_id not in ids]
                ids.extend(uncertain_ids)
            if not ids and r.target.year and r.target.quarter is None:  # no report of that year: the earliest later report of the company that shows it (comparative column)
                later = sorted((d for d in c_docs if r.target.year in d.years_covered), key=lambda d: d.filing.fiscal_year or 0)
                if later:
                    ids = [later[0].document_id]
                    assumptions.append(f"FY{r.target.year} " + (f"lấy từ cột so sánh của {later[0].label}" if vi else f"from the comparative column of {later[0].label}"))
            if not ids:
                continue  # period missing: input_policy refuses years no source covers; the answer says what it lacks
            if len(ids) > 1:
                ids.sort(key=lambda i: (year_uncertain(by_id[i].card), by_id[i].filing.fiscal_year or 0, by_id[i].filing.period_end or ""), reverse=True)
                alternatives += [i for i in ids[1:] if i not in alternatives]
                replaces.update({i: ids[0] for i in ids[1:] if i not in replaces})
                assumptions.append(f"{by_id[ids[0]].label} " + ("(mới nhất trong các file khớp)" if vi else "(the latest of the matching files)"))
            elif r.rule == "no year: latest filing" and len(c_docs) > 1:
                assumptions.append(f"{by_id[ids[0]].label} " + ("(câu hỏi không nêu năm: lấy kỳ mới nhất)" if vi else "(no year asked: the latest period)"))
                others = [d.document_id for d in c_docs if d.document_id != ids[0]]
                alternatives += others
                replaces.update({i: ids[0] for i in others if i not in replaces})
            if ids[0] not in chosen:
                chosen.append(ids[0])
    if not chosen:
        return TargetDecision()
    out = TargetDecision(chosen, rule="resolved", from_later=any("FY" in a and ("comparative column" in a or "cột so sánh" in a) for a in assumptions),
                         alternatives=[{"document_id": i, "label": by_id[i].label,
                                        "document_ids": list(dict.fromkeys(i if c == replaces.get(i) else c for c in chosen))}
                                       for i in alternatives if i not in chosen])
    note = alignment_note(matched_resolutions, filings, vi)
    extra = " ".join(x for x in (("Giả định: " if vi else "Assumed: ") + "; ".join(assumptions) + "." if assumptions else "", note) if x)
    out.understood = _understood([by_id[i] for i in chosen], vi, extra)
    out.notes.append(f"The question is about these sources: {'; '.join(by_id[i].label for i in chosen)}. Answer for them.")
    if shown and (assumptions or note):  # the understood line says it: the model is told, not asked to say it again
        out.notes.append(SHOWN + " ".join(x for x in ("Assumed: " + "; ".join(assumptions) + "." if assumptions else "", note) if x))
    else:  # no line above the answer (a part of a message with several questions): the answer says it
        if assumptions:
            out.notes.append("State the assumption in one short sentence at the start: " + "; ".join(assumptions) + ".")
        if note:
            out.notes.append("Say how the fiscal years were aligned: " + note)
    if assumptions and out.alternatives:  # "tag the right file" only when another file can be tagged; not for a year read from the comparative column of the only report (D5)
        out.notes.append(_hint(vi))
    return out


def decide_targets(question: str, docs: Sequence[ScopeDoc], mentions: Optional[Sequence[str]], vi: bool, shown: bool = True) -> TargetDecision:
    """`shown`: the answer has the understood line above it (a part of a message with several questions has none)."""
    if mentions:
        return from_mentions(question, docs, mentions, vi, shown)
    return from_names(question, docs, vi, shown)
