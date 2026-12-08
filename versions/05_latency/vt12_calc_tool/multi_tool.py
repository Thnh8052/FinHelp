"""VT-12c: Gold v2 (200 multi-doc questions) with the answer call thinking OFF + the `calculate` tool, compared with the stored thinking-ON run of
04/12 (versions/04_end_to_end/production_multi_doc, judged 181/200 by judge.py). Owner approved 08/12/2026: tool arm only, about 1.2 USD.

Everything else is production as e2e.py runs it (input rules, scope notes, excerpts, SYSTEM_V5, output checks): only generator.chat_completion is
replaced by the function-calling loop of run.py (same tool, same two prompt lines, at most 4 tool rounds). The requests must hash the same as the
stored ON answers (--check, no API call), so both arms answered the same messages.

  --check            compare request hashes with the stored ON answers; nothing is written to the old run's folder
  --live --max-usd X answer every question (results/multi_tool/answers.jsonl, resumable), tool calls in results/multi_tool/tool_calls.jsonl
"""
import argparse
import asyncio
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
E2E_DIR = HERE.parent.parent / "04_end_to_end"
sys.path.insert(0, str(E2E_DIR))
sys.path.insert(0, str(HERE))

import e2e  # noqa: E402  (imports production code from backend/, chdir handled there)
import run as vt12  # noqa: E402

OLD = E2E_DIR / "production_multi_doc" / "results"
OUT = HERE / "results" / "multi_tool"
MAX_TOKENS_OFF = 4096  # no thinking to pay for; multi-doc answers run to about 1,500 tokens

_http = {}
FORCE_FIRST_TOOL = False  # multi_nt.py --required: tool_choice "required" on the first round (DeepSeek allows it with thinking off)
SYSTEM_TRANSFORM = lambda system: system  # noqa: E731  (multi_nt.py swaps in the SYSTEM_V5_NT rewrite)


def tool_chat_completion_factory():
    import httpx
    from app.modules.generation import llm_client
    from app.modules.generation.answer_check import calculations
    settings = e2e.settings

    async def chat_completion(messages, *, max_tokens=1200, purpose="", **_ignored):
        """The answer call as one function-calling loop; every API round is one REQUEST_CALLS record (e2e sums usage and seconds from them)."""
        client = _http.setdefault("c", httpx.AsyncClient(timeout=180))
        sha = e2e._sha(messages)
        msgs = [dict(messages[0], content=SYSTEM_TRANSFORM(messages[0]["content"]) + vt12.TOOL_PROMPT), *messages[1:]]
        headers = {"Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}", "Content-Type": "application/json"}
        url = f"{settings.LLM_BASE_URL}/chat/completions"
        records = llm_client.REQUEST_CALLS.get()
        calls, rounds = [], 0
        while True:
            payload = {"model": settings.DEFAULT_LLM_MODEL, "temperature": 0.0, "max_tokens": MAX_TOKENS_OFF, "thinking": {"type": "disabled"},
                       "messages": msgs}
            if rounds < vt12.MAX_TOOL_ROUNDS:
                payload["tools"] = [vt12.TOOL]
                if FORCE_FIRST_TOOL and rounds == 0:
                    payload["tool_choice"] = "required"
            t0 = time.perf_counter()
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                raise llm_client.LLMUnavailableError(f"HTTP {resp.status_code}")
            body = resp.json()
            usage = body.get("usage") or {}
            if records is not None:
                records.append({**{k: usage.get(k, 0) for k in llm_client.TOKEN_KEYS}, "attempts": 1, "purpose": purpose,
                                "seconds": round(time.perf_counter() - t0, 3), "finish_reason": body["choices"][0].get("finish_reason")})
            msg = body["choices"][0]["message"]
            tcs = msg.get("tool_calls") or []
            if not tcs:
                with open(OUT / "tool_calls.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps({"request_sha": sha, "rounds": rounds, "calls": calls,
                                        "finish_reason": body["choices"][0].get("finish_reason")}, ensure_ascii=False) + "\n")
                return msg.get("content") or ""
            rounds += 1
            msgs.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": tcs})
            for tc in tcs:
                try:
                    expr = json.loads(tc["function"]["arguments"]).get("expression", "")
                except (ValueError, AttributeError):
                    expr = ""
                result = vt12.calc_value(calculations, expr)
                calls.append({"round": rounds, "expression": expr, **result})
                msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(result)})

    return chat_completion


def check(rows):
    """Request hashes of today's code against the stored ON answers. The unlisted-company check is read from a copy of the old cache."""
    OUT.mkdir(parents=True, exist_ok=True)
    if not (OUT / "unlisted.jsonl").exists():
        shutil.copy(OLD / "unlisted.jsonl", OUT / "unlisted.jsonl")

    class Quiet:
        def info(self, *_a): pass

    checks = asyncio.run(e2e._unlisted_checks(rows, "replay", OUT, Quiet()))
    stored = e2e._load(OLD / "answers.jsonl")
    same = diff = 0
    for r in rows:
        req = e2e.build_request(e2e.MULTI, r, checks["unlisted"][r["financebench_id"]])
        old = stored.get(r["financebench_id"])
        if old and old["request_sha"] == req["request_sha"]:
            same += 1
        else:
            diff += 1
            print("differs:", r["financebench_id"], "fixed" if req.get("fixed_kind") else "")
    print(f"same request as the stored ON answer: {same} | different: {diff}")
    return diff


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--max-usd", type=float, default=None)
    ap.add_argument("--pilot", type=int, default=0)
    a = ap.parse_args()
    rows = e2e.load_gold_v2()
    rows = e2e.pilot_sample(rows, a.pilot) if a.pilot else rows
    import os
    os.chdir(e2e.BACKEND_DIR)
    if a.check:
        check(rows)
        return
    if a.live:
        OUT.mkdir(parents=True, exist_ok=True)
        if not (OUT / "unlisted.jsonl").exists():
            shutil.copy(OLD / "unlisted.jsonl", OUT / "unlisted.jsonl")
        e2e.generator.chat_completion = tool_chat_completion_factory()
        print(json.dumps(e2e.run(e2e.MULTI, rows, "live", OUT, a.max_usd, concurrency=4), indent=2))


if __name__ == "__main__":
    main()
