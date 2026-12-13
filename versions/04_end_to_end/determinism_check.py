"""Does the answer API repeat itself at temperature 0? Three identical calls through the production client (thinking off, as tool mode).
  python determinism_check.py        (PAID, about 0.001 USD) -> results/DETERMINISM_2026-12-14.json"""
import asyncio, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e2e  # noqa: E402  (production settings and client)
llm = e2e.llm_client
MSG = [{"role": "system", "content": "You are a financial analyst assistant."},
       {"role": "user", "content": "In three sentences, explain what operating margin measures and why it can fall while revenue grows."}]


async def main():
    calls = []
    token = llm.REQUEST_CALLS.set(calls)
    try:
        out = [await llm.chat_completion(MSG, max_tokens=200, thinking=False, stream=True, purpose="answer") for _ in range(3)]
    finally:
        llm.REQUEST_CALLS.reset(token)
    usage = {k: sum(c.get(k, 0) for c in calls) for k in llm.TOKEN_KEYS}
    res = {"model": e2e.settings.DEFAULT_LLM_MODEL, "temperature": 0.0, "thinking": False, "answers": out,
           "identical": [out[0] == out[1], out[0] == out[2], out[1] == out[2]], "cost_usd": e2e.cost_usd(usage)}
    (HERE / "results" / "DETERMINISM_2026-12-14.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("identical", "cost_usd")}))
    for a in out:
        print("---", a[:300])


asyncio.run(main())
