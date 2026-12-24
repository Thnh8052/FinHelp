"""VT-13 (RULE.md): python run.py dry | live. Results: results.jsonl (one line per answer, cached)."""
import asyncio, importlib.util, json, random, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
E2E = ROOT / ".claude/worktrees/eval-baselines/versions/04_end_to_end"
NEW = ROOT / ".claude/worktrees/tool-last-round/backend/app/modules/generation"
CAP = 0.20
sys.path.insert(0, str(E2E))
import e2e  # noqa: E402
from app.modules.generation import generator, llm_client  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


load("app.modules.generation.tool_func", NEW / "tool_func.py")
new = load("new_calculator", NEW / "calculator.py")
assert new.MAX_TOOL_ROUNDS == 7
RES = E2E / "results"
OUT = HERE / "results.jsonl"
rd = lambda p: {r["id"]: r for r in map(json.loads, open(p, encoding="utf8"))}  # noqa: E731
G = {r["financebench_id"]: r for r in e2e.load_fb150() + e2e.load_gold_v2()}
UNL = {i: r["unlisted"] for i, r in rd(RES / "multi_tag/unlisted.jsonl").items()}
RUN = {"multi_tag": e2e.MULTI, "single_tag": "production_single_doc_nothink", "paper_baseline": "paper_baseline"}
STORED = {k: rd(RES / k / "answers.jsonl") for k in RUN}


def request(config, i):
    req = e2e.build_request(RUN[config], G[i], UNL.get(i, []) if config == "multi_tag" else None)
    assert req["request_sha"] == STORED[config][i]["request_sha"], (config, i)
    return req


async def timed(coro):
    calls, t = [], time.perf_counter()
    token = llm_client.REQUEST_CALLS.set(calls)
    try:
        text, err = await coro, None
    except llm_client.LLMUnavailableError as exc:
        text, err = "", type(exc).__name__
    finally:
        llm_client.REQUEST_CALLS.reset(token)
    use = {k: sum(c.get(k, 0) for c in calls) for k in llm_client.TOKEN_KEYS}
    return text, {"error": err, "seconds": round(time.perf_counter() - t, 2), "calls": len(calls), "usage": use, "cost_usd": e2e.cost_usd(use),
                  "per_call": [(c["seconds"], c.get("prompt_tokens"), c.get("prompt_cache_hit_tokens"), c.get("completion_tokens")) for c in calls]}


def setup(req, q):
    msgs = generator.tool_messages(req["messages"])
    closing = msgs[0]["content"].replace(generator.CALC_LINES, "")
    assert closing != msgs[0]["content"]
    return msgs, closing, new.first_tool_choice(q)


async def whole(req, q, force=False):
    """The new loop as it is; `force`: every tool round must call a tool (the longest path the limit allows)."""
    msgs, closing, first = setup(req, q)
    trace, real_d, real_c = [], new.dispatch_tool, new.chat_completion
    new.dispatch_tool = lambda n, a, s="": (lambda r: (trace.append([n, a, r]), r)[1])(real_d(n, a, s))
    if force:
        new.chat_completion = lambda m, **k: real_c(m, **({**k, "tool_choice": "required"} if k.get("tools") else k))
    try:
        text, rec = await timed(new.answer(msgs, purpose="answer", first_tool_choice=first, closing_system=closing))
    finally:
        new.dispatch_tool, new.chat_completion = real_d, real_c
    return {"text": text, "trace": trace, **rec}


async def think(req, q):
    """Production's other answer mode: the v5 prompt, thinking on, no tools."""
    text, rec = await timed(llm_client.chat_completion(req["messages"], max_tokens=e2e.MAX_TOKENS, stream=True, purpose="answer"))
    return {"text": text, "trace": [], **rec}


async def cut(req, q):
    """One tool round, then both endings on the same history."""
    msgs, closing, _ = setup(req, q)
    src = "\n".join(str(m["content"]) for m in msgs if m["role"] == "user")
    m1, r1 = await timed(new.chat_completion(msgs, max_tokens=new.MAX_TOKENS, thinking=False, purpose="answer", tools=new.TOOLS, tool_choice="required", stream=True))
    hist, results, trace = [*msgs, {"role": "assistant", "content": m1["content"], "tool_calls": m1["tool_calls"]}], [], []
    for c in m1["tool_calls"]:
        n, a = c["function"]["name"], c["function"]["arguments"]
        r = new.dispatch_tool(n, a, src)
        trace.append([n, a, r])
        if "error" not in r:
            results.append(f"{json.loads(a)['expression']} = {r['value']}" if n == "calculate" else f"{n}: {json.dumps(r, ensure_ascii=False)}")
        hist.append({"role": "tool", "tool_call_id": c["id"], "content": json.dumps(r)})
    old, r2 = await timed(new.chat_completion(hist, max_tokens=new.MAX_TOKENS, thinking=False, purpose="answer", tools=new.TOOLS, tool_choice="none", stream=True))
    fresh, r3 = await timed(new.chat_completion(new._closing(msgs, closing, results), max_tokens=new.MAX_TOKENS, thinking=False, purpose="answer", stream=True))
    old = old if isinstance(old, str) else old["content"]
    return {"text": fresh, "old_text": old, "trace": trace, "first": r1, "old": r2, "new": r3, "cost_usd": r1["cost_usd"] + r2["cost_usd"] + r3["cost_usd"]}


def plan():
    rng = random.Random(20261219)
    many = {c: sorted(i for i, r in STORED[c].items() if (r.get("attempts") or 0) in (3, 4)) for c in ("single_tag", "multi_tag")}
    t2 = [(c, i) for c in many for i in rng.sample(many[c], 6)]
    t1 = [("multi_tag", "mdg_b08_003"), ("multi_tag", "mdg_sup_029"), ("paper_baseline", "financebench_id_04103"), ("paper_baseline", "financebench_id_01487")]
    jobs = [("T2", c, i, 0) for c, i in t2]
    jobs += [("T1", c, i, k) for k in range(3) for c, i in t1]
    jobs += [("T3", *t2[0], 0), ("T3", *t2[6], 0)]
    return jobs + [("T4", "paper_baseline", "financebench_id_04103", k) for k in range(3)] + [("T4", *t2[0], 0), ("T4", *t2[6], 0)]


async def main(mode):
    done = {(r["test"], r["config"], r["id"], r["rep"]): r for r in map(json.loads, open(OUT, encoding="utf8"))} if OUT.exists() else {}
    jobs, spent, est = plan(), sum(r["cost_usd"] for r in done.values()), 0.0
    for t, c, i, k in jobs:
        req = request(c, i)
        n = e2e._prompt_tokens(req["messages"])
        guess = {"T1": n * .3e-6 * 1.6 + 5 * n * .006e-6 + .0011, "T2": n * .6e-6 + .0020, "T3": n * .6e-6 + 7 * n * .006e-6 + .0020, "T4": n * .3e-6 + .0042}[t]
        est += guess
        if mode == "dry" or (t, c, i, k) in done:
            continue
        if spent + guess * 1.5 > CAP:
            print("cap reached, stop before", t, i); break
        r = await (cut(req, G[i]["question"]) if t == "T2" else think(req, G[i]["question"]) if t == "T4" else whole(req, G[i]["question"], force=t == "T3"))
        rec = {"test": t, "config": c, "id": i, "rep": k, "question": G[i]["question"], **r}
        spent += rec["cost_usd"]
        with open(OUT, "a", encoding="utf8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(t, c, i, k, "calls", r.get("calls", "cut"), r.get("seconds", (r.get("old") or {}).get("seconds")), f"{rec['cost_usd']:.4f}", "LEAK new" if "DSML" in r["text"] or not r["text"] else "ok",
              "LEAK old" if "DSML" in r.get("old_text", "") else "", f"spent {spent:.4f}", flush=True)
    print(len(jobs), "jobs, estimate", round(est, 3), "USD, spent", round(spent, 4))

if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
