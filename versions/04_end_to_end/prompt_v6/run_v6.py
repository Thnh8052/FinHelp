"""Prompt v6 against v5 on the 350 questions (RULE.md, written before the run). v6 comes with its calculator form (C2).

  python run_v6.py <main folder> dry                          calls and cost, 0 calls
  python run_v6.py <main folder> live  --run 1 --max-usd 1.0  DeepSeek answers, the prompts take turns, PAID, resumable
  python run_v6.py <main folder> judge --run 1 --max-usd 0.3  gpt-6-luna: right or wrong, PAID, resumable
  python run_v6.py <main folder> regrade --max-usd 0.1        the answers of 13/12 graded with today's judge, PAID, resumable
  python run_v6.py <main folder> read  --run 1                the answers with the gold, shuffled, without the name of their side, 0 calls
  python run_v6.py <main folder> report                       the rule applied to every finished run, 0 calls

App code: this checkout's backend/. Questions, request builder and judges: the official run of 13/12 (worktree eval-baselines). Excerpts: the same run for
FinanceBench, excerpts_today.json (build_excerpts.py) for the several-report questions, whose search changed on 23/12.
"""
import argparse
import asyncio
import contextvars
import hashlib
import json
import os
import random
import re
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

HERE = Path(__file__).resolve().parent
CODE = HERE.parents[2] / "backend"
DATA = Path(os.environ.get("FINHELP_DATA") or (sys.argv[1] if len(sys.argv) > 1 else ".")).resolve()  # the folder holding backend/.env and the data
VERSIONS = DATA / ".claude" / "worktrees" / "eval-baselines" / "versions"
E2E = VERSIONS / "04_end_to_end"
OFFICIAL = {"fb": E2E / "results" / "single_tag", "gold": E2E / "results" / "multi_tag"}
UNLISTED = HERE.parent / "fix_trials" / "results" / "unlisted_trial2.jsonl"  # the unlisted-company check with its wording of 23/12
OLD_SEEN = ("experiments/vt15_answer_quality", "versions/05_latency/vt14_concise_answer")
GOLD_SHOWN = ("answer", "justification", "behavior", "answer_spec")  # what the hand reading shows of a gold record
ARMS, RESULTS = ("v5", "v6"), HERE / "results"
MARGIN = 5  # RULE.md, 24/12: two equal prompts differ by up to 10-15 of 344 answers from one run to the next
BLOCK = 20  # questions one prompt answers before the other: prompt and calculator are one setting for the whole process, and v6 has its own calculator (C2)

sys.path[:0] = [str(CODE), str(E2E), str(VERSIONS)]
_cwd = os.getcwd()
os.chdir(DATA / "backend")  # the settings read backend/.env (keys, prices); nothing here prints it
try:
    from app.core.config import settings  # noqa: E402
    from app.modules.generation import calculator, generator, llm_client  # noqa: E402
    from app.modules.generation.answer_check import policy, review  # noqa: E402
    from app.modules.query_router import input_policy, planner  # noqa: E402
    _dispatch, _form = calculator.dispatch_tool, calculator.run_form  # before e2e: importing it swaps in a two-argument tracer of its own
    import e2e  # noqa: E402
    import judge as judge_mod  # noqa: E402
finally:
    os.chdir(_cwd)
_TRACE = contextvars.ContextVar("v6_tool_trace", default=None)

JUDGE_OLD = judge_mod.SYSTEM  # the wording of 13/12; the owner loosened three sentences on 24/12 (RULE.md). The file of the official run is not touched
for _old, _new in (
        ("Key facts are the figures and the\n  conclusion (yes/no, higher/lower, which company, the ranking order), and the items when the reference lists items.",
         "Key facts are what the question asks for: its figures, its\n  conclusion (yes/no, higher/lower, which company, the ranking order), and the items when the reference lists items.\n"
         "  A figure or detail that the reference adds and the question does not ask for may be missing."),
        ("or differs only by rounding,", "or differs only by rounding (also when it is calculated from rounded inputs),"),
        ('an answer that uses another accepted definition is still "incorrect".',
         'an answer whose figures differ because it uses another accepted definition is still "incorrect"; when its figures match, it is "correct".')):
    assert judge_mod.SYSTEM.count(_old) == 1, _old
    judge_mod.SYSTEM = judge_mod.SYSTEM.replace(_old, _new)
for _id, _r in json.loads((HERE / "excerpts_today.json").read_text(encoding="utf-8")).items():
    e2e._v4_rows()[_id].update(chunks=_r["chunks"], docs_searched=_r["docs"])  # what today's search sends, for both prompts


def _traced(name, arguments, source=""):
    """The calculator itself, each call kept with the answer being written (a context variable: several answers are written at once)."""
    result = _dispatch(name, arguments, source)
    if _TRACE.get() is not None:
        _TRACE.get().append({"name": name, "arguments": arguments, "result": result})
    return result


def _traced_form(arguments, source=""):
    reply, filled = _form(arguments, source)
    if _TRACE.get() is not None:
        _TRACE.get().append({"name": "calculate", "arguments": arguments, "result": reply, "filled": filled})
    return reply, filled


calculator.dispatch_tool, calculator.run_form = _traced, _traced_form
settings.GENERATION_PROMPT = "v5"  # the app's default is v6 since 24/12; each arm sets its own prompt and puts v5 back
assert (settings.GENERATION_PROMPT, settings.ANSWER_MODE, settings.OUTPUT_POLICY_ENABLED) == ("v5", "tool", True)
assert all(Path(m.__file__).is_relative_to(CODE) for n, m in list(sys.modules.items()) if n.startswith("app.") and getattr(m, "__file__", None)), "not this checkout's backend"

OLD_NOTE = "The question also asks about "


def todays_notes(notes, question, unlisted):
    """The official run's notes with production's note of today about a company no selected report belongs to (that runner keeps a copy of the old one)."""
    if not any(n.startswith(OLD_NOTE) for n in notes):
        return notes
    return input_policy.with_unlisted([n for n in notes if not n.startswith(OLD_NOTE)], planner.whole_names(question, unlisted))


def _lines(path):
    return [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()] if Path(path).exists() else []


# ------------------------------------------------------------------ the questions
def requests(set_name, row, unlisted):
    """{arm: request}: the same excerpts and notes, the messages built by each prompt."""
    out = {}
    for arm in ARMS:
        settings.GENERATION_PROMPT = arm
        try:
            req = e2e.build_request(e2e.MULTI, row, unlisted) if set_name == "gold" else e2e.build_request("production_single_doc_nothink", row)
            if any(n.startswith(OLD_NOTE) for n in req["notes"]) and req["chunks"]:
                notes = todays_notes(req["notes"], row["question"], unlisted)
                many = len({c["document_id"] for c in req["chunks"]}) > 1
                req = {**req, "notes": notes, "messages": generator.build_messages(generator.build_context(req["chunks"]), row["question"], many, notes)}
        finally:
            settings.GENERATION_PROMPT = "v5"
        out[arm] = req
    return out


def load_items():
    unlisted = {r["id"]: r["unlisted"] for r in _lines(UNLISTED) if r["arm"] == "approved" and r["set"] == "gold_v2"}
    rows = [("fb", r) for r in e2e.load_fb150()] + [("gold", r) for r in e2e.load_gold_v2()]
    seen = {r["id"] for d in OLD_SEEN for f in (DATA / d).rglob("*.jsonl") if "splitter" not in f.parts for r in _lines(f) if isinstance(r, dict) and "id" in r}
    return [{"id": r["financebench_id"], "set": s, "question": r["question"], "gold": r, "seen": r["financebench_id"] in seen,
             "req": requests(s, r, unlisted.get(r["financebench_id"], []))} for s, r in rows]


def fixed(item):
    return not item["req"]["v5"]["messages"]


def tools(arm):
    return [calculator.FORM_TOOL, calculator.COMPARE_TOOL] if arm == "v6" and settings.CALC_FORM else calculator.TOOLS


def sent(item, arm):
    """(messages, system of the closing conversation, key)."""
    base = item["req"][arm]["messages"]
    msgs, closing = generator.tool_messages(base), generator.tool_messages(base, tools=False)[0]["content"]
    return msgs, closing, hashlib.sha256(json.dumps([settings.DEFAULT_LLM_MODEL, msgs, closing, tools(arm)], ensure_ascii=False).encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ answers
def finish(raw, req):
    """What the user is shown, as orchestrator._write_checked and split_answer do it."""
    cleaned = policy.clean(raw, req["chunks"])
    found = review.run_checks(cleaned, req["chunks"], [], req["lang"])
    blocked = review.has_hard(found)
    text, meta = generator.split_answer(policy.blocked(req["lang"], True) if blocked else policy.wording(cleaned, req["chunks"]))
    return {"answer_shown": text, "status": (meta or {}).get("status"), "short_answer": (meta or {}).get("short_answer"), "meta_valid": bool((meta or {}).get("valid")),
            "outcome": "blocked" if blocked else "accepted", "findings": [{"check": f.check, "text": f.text, "note": f.note} for f in found], "words": len(text.split())}


async def ask(item, arm):
    """One answer. Whatever goes wrong, what was paid for is in the record: the raw answer, the tokens, the calculator calls."""
    msgs, closing, key = sent(item, arm)
    calls, trace, raw, error, t0 = [], [], None, None, time.perf_counter()
    t1, t2 = llm_client.REQUEST_CALLS.set(calls), _TRACE.set(trace)
    try:
        raw = await calculator.answer(msgs, purpose="answer", first_tool_choice=calculator.first_tool_choice(item["question"]), closing_system=closing)
    except Exception as exc:  # an unreachable model, a cut reply or a fault of ours: written down, the question is asked again by a later call of this command
        error = f"{type(exc).__name__}: {getattr(exc, 'code', '') or exc}"[:300]
    finally:
        llm_client.REQUEST_CALLS.reset(t1)
        _TRACE.reset(t2)
    usage = {k: sum(c.get(k, 0) for c in calls) for k in llm_client.TOKEN_KEYS}
    rec = {"id": item["id"], "set": item["set"], "arm": arm, "key": key, "question": item["question"], "answer_raw": raw, "error": error, "tool_trace": trace,
           "calls": [{k: c.get(k) for k in ("seconds", "attempts", "status", "finish_reason", "thinking")} for c in calls], "usage": usage,
           "cost_usd": e2e.cost_usd(usage), "seconds": round(time.perf_counter() - t0, 2), "written_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if raw is None:
        return rec
    if not raw:  # as generate_answer: an empty reply becomes the fixed "not found" sentence
        said = generator.refusal(item["question"])
        rec["empty"], raw = True, said + "\n" + generator.META_OPEN + json.dumps({"status": "not_found", "short_answer": said, "citations": []}) + generator.META_CLOSE
    try:
        return {**rec, **finish(raw, item["req"][arm])}
    except Exception as exc:
        return {**rec, "finish_error": f"{type(exc).__name__}: {exc}"[:300]}


def load(run, arm, name="answers.jsonl"):
    """The last finished record of each question."""
    ok = {"answers.jsonl": lambda r: r.get("answer_raw") is not None, "judge.jsonl": lambda r: r.get("grade")}[name]
    return {r["id"]: r for r in _lines(RESULTS / f"run{run}" / arm / name) if ok(r)}


def todo(items, run):
    """(question, arm) not answered yet with today's prompt; the arm that goes first changes from question to question."""
    done = {a: load(run, a) for a in ARMS}
    pairs = [(i, a) for n, i in enumerate(x for x in items if not fixed(x)) for a in (ARMS if n % 2 == 0 else ARMS[::-1])]
    return [(i, a) for i, a in pairs if done[a].get(i["id"], {}).get("key") != sent(i, a)[2]]


def pick(items, ids):
    """The questions named by the end of their id, comma-separated; a name that fits no question, or two, stops the run."""
    names = [n.strip() for n in ids.split(",")]
    found = {n: [i["id"] for i in items if i["id"].endswith(n)] for n in names}
    if wrong := {n: f for n, f in found.items() if len(f) != 1}:
        sys.exit(f"--ids: not exactly one question for {wrong}")
    chosen = {f[0] for f in found.values()}
    return [i for i in items if i["id"] in chosen]


async def run_live(items, run, max_usd, concurrency=8, limit=None):
    spent, in_a_row, sem = 0.0, 0, asyncio.Semaphore(concurrency)

    async def one(item, arm):
        nonlocal spent, in_a_row
        async with sem:
            if spent >= max_usd or in_a_row >= 5:  # five failures in a row: no balance, no network, a fault of ours
                return None
            rec = await ask(item, arm)
            spent += rec["cost_usd"]
            in_a_row = in_a_row + 1 if rec.get("error") or rec.get("finish_error") else 0
            folder = RESULTS / f"run{run}" / arm
            folder.mkdir(parents=True, exist_ok=True)
            with open(folder / "answers.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            return rec

    left, recs = todo(items, run)[:limit], []
    order = {i["id"]: n // BLOCK for n, i in enumerate(items)}
    try:
        for block in range(len(items) // BLOCK + 1):
            for arm in ARMS if block % 2 == 0 else ARMS[::-1]:
                settings.GENERATION_PROMPT = arm
                recs += await asyncio.gather(*(one(i, a) for i, a in left if a == arm and order[i["id"]] == block))
    finally:
        settings.GENERATION_PROMPT = "v5"
    print(f"written {sum(bool(r and r['answer_raw'] is not None) for r in recs)}, failed {sum(bool(r and r['error']) for r in recs)}, not asked (cap, or 5 failures in a row) {sum(r is None for r in recs)} "
          f"| first errors {[(r['id'], r.get('error') or r.get('finish_error')) for r in recs if r and (r.get('error') or r.get('finish_error'))][:3]} | spent {spent:.4f} USD of {max_usd}")


# ------------------------------------------------------------------ grades
def run_judge(items, run, max_usd, workers=8):
    post, lock, spent, failed = judge_mod.http_post(judge_mod.api_key()), Lock(), [0.0], []

    def one(job):
        item, arm, rec = job
        if spent[0] >= max_usd:
            return
        try:
            got = {**judge_mod.judge_one(item["gold"], rec, post), "arm": arm, "answer_key": hashlib.sha256(rec["answer_shown"].encode()).hexdigest()}
        except RuntimeError as exc:  # the judge gave up on this answer: a later call of this command tries it again
            failed.append(f"{item['id']} {arm}: {str(exc)[:80]}")
            return
        with lock:
            spent[0] += got["usd"]
            with open(RESULTS / f"run{run}" / arm / "judge.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(got, ensure_ascii=False) + "\n")

    jobs = []
    for arm in ARMS:
        ans, done = load(run, arm), load(run, arm, "judge.jsonl")
        jobs += [(i, arm, r) for i in items for r in [ans.get(i["id"])] if r and done.get(i["id"], {}).get("answer_key") != hashlib.sha256(r["answer_shown"].encode()).hexdigest()]
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, jobs))
    print(f"to judge {len(jobs)}, failed {len(failed)} | spent {spent[0]:.4f} USD of {max_usd}", failed[:5])


def official_answers():
    return {r["id"]: r for f in OFFICIAL.values() for r in _lines(f / "answers.jsonl")}


def official_grades():
    """The answers of 13/12 as today's judge grades them."""
    return {j["id"]: j for j in _lines(RESULTS / "regrade" / "judge.jsonl") if j.get("grade")}


def regrade_official(items, max_usd, workers=8):
    """The stored answers of 13/12 once more, with today's judge; an answer that has its grade is not asked again."""
    post, lock, done, ans = judge_mod.http_post(judge_mod.api_key()), Lock(), official_grades(), official_answers()
    (RESULTS / "regrade").mkdir(parents=True, exist_ok=True)
    spent = [sum(j["usd"] for j in done.values())]

    def one(item):
        if spent[0] >= max_usd:
            return
        got = judge_mod.judge_one(item["gold"], ans[item["id"]], post)
        with lock:
            spent[0] += got["usd"]
            with open(RESULTS / "regrade" / "judge.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(got, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, [i for i in items if i["id"] not in done]))
    print(f"graded {len(official_grades())} of {len(items)} | spent {spent[0]:.4f} USD of {max_usd}")


def write_reading(items, run, page=20):
    """read/read_NN.md: every answer with its question, gold and notes under a label that does not say which side wrote it; read_key.json holds the names and is
    opened after the grades are written. The two answers of a question are in different halves; the excerpts of a question are in read/excerpts/."""
    folder, key_file = RESULTS / f"run{run}" / "read", RESULTS / f"run{run}" / "read_key.json"
    if key_file.exists():
        sys.exit(f"{key_file} exists: its labels may already carry grades")
    ans, rnd = {a: load(run, a) for a in ARMS}, random.Random(run)
    pairs = [(i, ARMS if rnd.random() < .5 else ARMS[::-1]) for i in items if all(i["id"] in ans[a] for a in ARMS)]
    order = []
    for half in (0, 1):
        rnd.shuffle(pairs)
        order += [(i, arms[half]) for i, arms in pairs]
    (folder / "excerpts").mkdir(parents=True, exist_ok=True)
    key = {f"A{n:03d}": [i["id"], a] for n, (i, a) in enumerate(order, 1)}
    texts = []
    for label, (i, a) in zip(key, order):
        gold = {k: x for k, x in i["gold"].items() if k in GOLD_SHOWN and x}
        texts.append(f"# {label} | {i['id']}\n\n**Question:** {i['question']}\n\n**Gold:** {json.dumps(gold, ensure_ascii=False)}\n\n**Notes:** {i['req'][a]['notes']}\n\n---\n\n"
                     f"{ans[a][i['id']]['answer_shown']}\n")
    for n in range(0, len(texts), page):
        (folder / f"read_{n // page + 1:02d}.md").write_text("\n\n==========\n\n".join(texts[n:n + page]), encoding="utf-8")
    for i, _ in pairs:
        (folder / "excerpts" / f"{i['id']}.txt").write_text(generator.build_context(i["req"]["v6"]["chunks"]), encoding="utf-8")
    key_file.write_text(json.dumps(key), encoding="utf-8")
    print(f"{len(texts)} answers in {folder}")


# ------------------------------------------------------------------ the rule (RULE.md)
def decide(runs):
    """runs: [{arm: {"fb": right, "gold": right, "broken": n}}], one per finished run."""
    mean = lambda arm, k: statistics.mean(r[arm][k] for r in runs)  # noqa: E731
    first = runs[0]
    total = lambda a: first[a]["fb"] + first[a]["gold"]  # noqa: E731
    stop = total("v6") < total("v5") - 10 or first["v6"]["fb"] < 119  # 115 and 120, moved up by 4 with the looser judge of 24/12 (RULE.md)
    both = lambda a: mean(a, "fb") + mean(a, "gold")  # noqa: E731
    checks = {"FinanceBench >= 124": mean("v6", "fb") >= 124, f"total at most {MARGIN} below v5": both("v6") >= both("v5") - MARGIN,
              "broken answers not above v5": mean("v6", "broken") <= mean("v5", "broken")}
    return "stop" if stop else "pass" if all(checks.values()) else "unclear", checks


def score(items, run, official):
    """{arm: numbers} of a run, or None while an answer or a grade is missing. A fixed reply counts with its official grade on both sides."""
    out = {}
    for arm in ARMS:
        ans, right = load(run, arm), load(run, arm, "judge.jsonl")
        live = [i for i in items if not fixed(i)]
        if any(i["id"] not in d for i in live for d in (ans, right)):
            return None
        good = {i["id"]: (official if fixed(i) else right)[i["id"]]["grade"] == "correct" for i in items}
        rec, secs = [ans[i["id"]] for i in live], sorted(ans[i["id"]]["seconds"] for i in live)
        out[arm] = {"fb": sum(good[i["id"]] for i in items if i["set"] == "fb"), "gold": sum(good[i["id"]] for i in items if i["set"] == "gold"),
                    "broken": sum(bool(r.get("empty")) or not r["answer_shown"].strip() or r["outcome"] == "blocked" or calculator.TOOL_MARKUP in r["answer_raw"] for r in rec),
                    "bad metadata": sum(not r["meta_valid"] for r in rec),
                    "words median": statistics.median(r["words"] for r in rec), "over 250 words": sum(r["words"] > 250 for r in rec),
                    "Notes section": sum(bool(re.search(r"^\W*(Notes?|Lưu ý|Ghi chú)\b", r["answer_shown"], re.M | re.I)) for r in rec),
                    "wrong written steps": sum(any(f["check"] == "arithmetic" for f in r["findings"]) for r in rec),
                    "seconds median": statistics.median(secs), "seconds p90": secs[int(.9 * len(secs))], "USD": round(sum(r["cost_usd"] for r in rec), 3), "good": good}
    return out


def report(items):
    official = official_grades()  # of the fixed replies: the same judge as the other answers
    runs = [s for s in (score(items, r, official) for r in (1, 2, 3)) if s]
    if not runs:
        print("no finished run")
        return
    for n, s in enumerate(runs, 1):
        print(f"run {n}")
        for k in s["v5"]:
            if k != "good":
                print(f"  {k:22s} v5 {s['v5'][k]:>8}   v6 {s['v6'][k]:>8}")
        diff = [i for i in items if s["v5"]["good"][i["id"]] != s["v6"]["good"][i["id"]]]
        print(f"  graded differently: v6 right {sum(s['v6']['good'][i['id']] for i in diff)}, v5 right {sum(s['v5']['good'][i['id']] for i in diff)} | "
              f"to read by hand: {[(i['id'][-8:], 'v6 right' if s['v6']['good'][i['id']] else 'v5 right') for i in diff if i['seen']]} | not opened before, counted only: {sum(not i['seen'] for i in diff)}")
    print(*decide(runs), sep="\n")


def dry(items):
    live = [i for i in items if not fixed(i)]
    done = {r["id"]: r for f in OFFICIAL.values() for r in _lines(f / "answers.jsonl")}
    same = sum(i["req"]["v5"]["request_sha"] == done[i["id"]]["request_sha"] and i["req"]["v5"]["notes"] == done[i["id"]]["notes"] for i in live)
    tok = {a: statistics.mean(e2e._prompt_tokens(sent(i, a)[0]) for i in live) for a in ARMS}
    answers, rounds = sum(done[i["id"]]["cost_usd"] for i in live), sum(done[i["id"]].get("attempts") or 0 for i in live)
    judge = sum(j.get("usd", 0) for f in OFFICIAL.values() for j in _lines(f / "judge_luna.jsonl"))
    print(f"questions {len(items)}, fixed replies {[i['id'] for i in items if fixed(i)]} | asked {len(live)} | v5 request the same as on 13/12: {same}")
    print(f"same excerpts in both arms: {all(i['req']['v5']['chunks'] == i['req']['v6']['chunks'] and i['req']['v5']['notes'] == i['req']['v6']['notes'] for i in items)}")
    print(f"input tokens a round, mean: { {a: round(t) for a, t in tok.items()} } | opened in earlier trials: {sum(i['seen'] for i in items)}")
    print(f"one run, both prompts: {2 * len(live)} answers (about {2 * rounds} DeepSeek calls) {2 * answers:.2f} USD, {2 * len(live)} right/wrong grades {2 * judge:.2f} USD "
          f"| total about {2 * (answers + judge):.2f} USD | left to answer in run 1: {len(todo(items, 1))}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("data_root")
    ap.add_argument("mode", choices=("dry", "live", "judge", "regrade", "read", "report"))
    ap.add_argument("--run", type=int, choices=(1, 2, 3), default=1)
    ap.add_argument("--set", choices=("fb", "gold"), help="live: only this question set")
    ap.add_argument("--limit", type=int, help="live: at most this many answers (a pilot; its answers count in the run)")
    ap.add_argument("--ids", help="only these questions: ends of ids, comma-separated (pilot30.txt)")
    ap.add_argument("--max-usd", type=float, default=0.0)
    args = ap.parse_args()
    if args.mode in ("live", "judge", "regrade") and args.max_usd <= 0:
        sys.exit("--max-usd is needed: this mode is paid")
    loaded = load_items()
    if args.ids:
        loaded = pick(loaded, args.ids)
    if args.mode == "live":
        asyncio.run(run_live([i for i in loaded if args.set in (None, i["set"])], args.run, args.max_usd, limit=args.limit))
    elif args.mode == "judge":
        run_judge(loaded, args.run, args.max_usd)
    elif args.mode == "regrade":
        regrade_official(loaded, args.max_usd)
    elif args.mode == "read":
        write_reading(loaded, args.run)
    else:
        {"dry": dry, "report": report}[args.mode](loaded)
