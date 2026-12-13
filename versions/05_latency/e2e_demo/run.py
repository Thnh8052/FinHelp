"""End-to-end latency of the tag code on the two demo notebooks of the dev database (14/12), with the remote GPU worker.
Each question goes through the chat endpoint's own steps (chat._answered: code gate, guard, planner, retrieval on the GPU, answer), with an
empty history and without recording the message, so the demo notebooks keep their chat. One warm-up question first (not counted), then the
30 questions one after another, as one user would ask them. Times: time to the first answer text (what the user waits for) and total.
  python run.py --gpu <REMOTE_GPU_URL> dry            checks notebooks, documents, scopes and the GPU (no paid call)
  python run.py --gpu <REMOTE_GPU_URL> live --max-usd 0.3      (PAID) -> results.jsonl, SUMMARY.md"""
import argparse, asyncio, json, os, statistics, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKTREE = HERE.parents[2]
OWNER = WORKTREE.parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=("dry", "live"))
ap.add_argument("--gpu", required=True)
ap.add_argument("--max-usd", type=float, default=0.3)
args = ap.parse_args()
for line in (OWNER / "backend" / ".env.dev").read_text(encoding="utf-8").splitlines():  # the dev database, never the real one
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        os.environ[k.strip()] = v.strip()
os.environ["REMOTE_GPU_URL"] = args.gpu
os.environ.setdefault("SECRET_KEY", "throwaway_key_for_latency_only_1412")  # settings need one; no token is made
sys.path.insert(0, str(WORKTREE / "versions" / "04_end_to_end"))
import e2e  # noqa: E402  (chdir into the tag backend, its settings and models)
from app.core.config import settings  # noqa: E402
from app.modules.chat import chat, events  # noqa: E402
from app.modules.chat.orchestrator import RAGWorkflowOrchestrator  # noqa: E402
from app.modules.auth.user_repo import UserRepository  # noqa: E402
from app.shared.deps import require_notebook  # noqa: E402
from app.infrastructure.database.mongodb import get_database  # noqa: E402
from app.infrastructure.database.qdrant import QdrantManager  # noqa: E402
from app.modules.generation import llm_client  # noqa: E402
from app.modules.retrieval.warmup import warm_chunk_tokenizer, warm_models  # noqa: E402

assert settings.MONGODB_DB_NAME == "datn_dev" and "27018" in settings.MONGODB_URI, "dev database only"
OWNER_ID = "usr_admin_master"
SPEC = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
GOLD = {r["financebench_id"]: r["question"] for r in e2e.load_fb150() + e2e.load_gold_v2()}


def doc_ids(q):
    docs = SPEC["notebooks"][q["notebook"]]
    return list(docs.values()) if q["docs"] == "all" else [docs[d] for d in q["docs"]]


async def admitted(db, qdrant, q):
    nb = await require_notebook(db, q["notebook"], OWNER_ID)
    text = q.get("question") or GOLD[q["id"]]
    chosen, mentions = chat.validate_question(doc_ids(q), None, None, text, signed_in=True)
    await chat.ensure_documents_ready(db, q["notebook"], chosen)
    orch = RAGWorkflowOrchestrator(db, qdrant)
    await orch.resolve_scope(q["notebook"], chosen)
    req = chat.QueryRequest(notebook_id=q["notebook"], query=text, document_ids=chosen)
    return chat._Admitted(nb, chosen, mentions, orch, [], UserRepository(db)), req


async def ask(db, qdrant, q):
    adm, req = await admitted(db, qdrant, q)
    stream, calls = events.ChatStream(), []
    t0 = time.perf_counter()

    async def run():
        events.attach(stream)
        token = llm_client.REQUEST_CALLS.set(calls)
        try:
            return await chat._answered(adm, req, OWNER_ID)
        finally:
            llm_client.REQUEST_CALLS.reset(token)
    result = await asyncio.create_task(run())
    total = time.perf_counter() - t0
    first = {k: round(v - t0, 2) for k, v in stream.first.items()}
    usage = {k: sum(c.get(k, 0) for c in calls) for k in llm_client.TOKEN_KEYS}
    trace = result.get("trace", {})
    return {"id": q["id"], "source": q["source"], "kind": "multi" if q["docs"] == "all" else "single", "seconds_total": round(total, 2),
            "seconds_first_text": first.get("delta"), "first_event": first, "timings": trace.get("timings"), "status": result.get("status"),
            "llm_calls": len(calls), "llm_purposes": [c.get("purpose") for c in calls], "usage": usage, "cost_usd": e2e.cost_usd(usage),
            "answer_chars": len(result.get("answer") or "")}


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


async def main():
    db = await get_database()
    await QdrantManager.connect_to_qdrant()
    qdrant = QdrantManager.client
    if args.mode == "dry":
        for q in SPEC["questions"]:
            await admitted(db, qdrant, q)
        vec = await e2e_embed_check()
        print(json.dumps({"questions": len(SPEC["questions"]), "scopes_ok": True, "gpu_query_vector_dims": vec}))
        return
    await warm_models(); await warm_chunk_tokenizer()
    out = HERE / "results.jsonl"
    print("warm-up:", (await ask(db, qdrant, dict(SPEC["warmup"], id="warmup", source="warmup")))["seconds_total"], flush=True)
    rows, spent = [], 0.0
    with open(out, "w", encoding="utf-8") as f:
        for q in SPEC["questions"]:
            if spent >= args.max_usd:
                print("cap reached", flush=True); break
            r = await ask(db, qdrant, q)
            spent += r["cost_usd"]; rows.append(r)
            f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
            print(q["id"], r["seconds_first_text"], r["seconds_total"], r["status"], f"${spent:.4f}", flush=True)
    lines = ["# End-to-end latency, demo notebooks (14/12)\n", f"Code: tag thesis-freeze-2026-12-13 (backend of the eval worktree); GPU: remote worker (2x T4); "
             f"{len(rows)} questions one after another after one warm-up; spent {spent:.4f} USD.\n",
             "| Kind | n | first text: median / p90 / max (s) | total: median / p90 / max (s) |", "| --- | --- | --- | --- |"]
    for kind in ("single", "multi"):
        rs = [r for r in rows if r["kind"] == kind]
        ft = [r["seconds_first_text"] for r in rs if r["seconds_first_text"] is not None]
        tt = [r["seconds_total"] for r in rs]
        if rs:
            lines.append(f"| {kind} | {len(rs)} | {statistics.median(ft):.2f} / {pct(ft, 90):.2f} / {max(ft):.2f} | "
                         f"{statistics.median(tt):.2f} / {pct(tt, 90):.2f} / {max(tt):.2f} |")
    (HERE / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


async def e2e_embed_check():
    from app.modules.retrieval.embeddings import DenseEmbeddingService
    return len(await DenseEmbeddingService().get_embedding("What was Nike's revenue in FY2021?"))  # through the remote GPU (free)


asyncio.run(main())
