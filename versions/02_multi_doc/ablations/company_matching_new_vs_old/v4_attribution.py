"""Why v4 (main 6940a2f) scores 165/187 on Gold v2 when the 26/11 audit (9bab31e) had 170: plans or routing code?
Same Phase 3 plan snapshot, same v4 settings and chunk store; only the routing code changes. GPU only (live, no snapshot writes), 0 API.
  A: company matching of 6940a2f + the 9bab31e R5 repair (one question lane per missed named doc)
  B: company matching of 9bab31e + the 9bab31e R5 repair  (= the code the audit measured)
Results go to <scratch>/attr_<A|B>/results/live_*/ ; versions/ results are not touched."""
import asyncio, os, subprocess, sys, types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]  # production root (was an absolute path)
SCRATCH = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "versions" / "02_multi_doc"))
import _multi_common as M  # noqa: E402  (puts versions/ and backend/ on sys.path)

os.chdir(ROOT / "backend")
from app.modules.chat import retrieval_step as RS  # noqa: E402
from app.modules.query_router import catalog_route as CR  # noqa: E402
from app.modules.query_router.planner import PlanItem  # noqa: E402

old_src = subprocess.run(["git", "show", "9bab31e:backend/app/modules/query_router/catalog_route.py"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
old_mod = types.ModuleType("catalog_route_9bab31e")
exec(compile(old_src, "catalog_route_9bab31e.py", "exec"), old_mod.__dict__)
NEW_R5 = CR.r5


def simple_repair(query, plan, missing_ids, by_id):
    """retrieval_step at 9bab31e: each named document the plan misses gets one search with the question."""
    return [PlanItem(query, [d]) for d in missing_ids]


async def run(tag, r5):
    RS._repair_missed_docs = simple_repair
    CR.r5 = r5
    out = await M.run_multidoc_version_async(version_dir=SCRATCH / f"attr_{tag}", version_id=f"v4_attr_{tag}", variant="v4_winrank10_chandra",
                                             chunk_method="st1024_chandra", mode="live", remote_url=sys.argv[1], save_snapshot=False)
    print(f"=== {tag}:", out.get("summary") if isinstance(out, dict) else out, flush=True)


# A done (attr_A/results/live_*)
asyncio.run(run("B", old_mod.r5))
