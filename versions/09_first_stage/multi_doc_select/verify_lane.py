import sys,asyncio
from pathlib import Path
W,S,on=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]=="1"; sys.path[:0]=[str(W/'backend'),str(W/'versions/02_multi_doc'),str(W/'versions')]
import _shared, _shared.datasets as DS
M=Path(sys.argv[4])
for n,v in list(vars(DS).items()):
    if isinstance(v,Path) and str(v).startswith(str(W)): setattr(DS,n,M/v.relative_to(W))
import app.core.config, app.modules.retrieval.hybrid_search, app.modules.query_router.planner  # the worktree's code first
from _multi_common import run_multidoc_version_async
import app.modules.retrieval.hybrid_search as H; from app.core.config import settings as s
print("code",H.__file__)
k="MULTIDOC_RERANK_TOP_N MULTIDOC_REL_THRESHOLD MULTIDOC_MIN_CHUNKS MULTIDOC_PLANNED_MAX_TOKENS MULTIDOC_TOKEN_UNIT RERANK_WINDOWS_ENABLED RERANK_WINDOW_MIN_TOKENS RERANK_WINDOW_TOP_K MULTIDOC_QUESTION_LANE_PER_DOC MULTIDOC_QUESTION_LANE_ALL".split()
a=dict(variant="v4_winrank10_chandra") if on else dict(variant="backend",overrides={x:getattr(s,x) for x in k})
r=asyncio.run(run_multidoc_version_async(version_dir=None,version_id="verify",chunk_method="st1024_chandra",mode="replay",log_path=S/f"verify{int(on)}.log",**a))
R=[x for x in r["per_question"]["per_question.jsonl"] if "page" in x]; print("lane on" if on else "product default",sum(x["page"]["comp"] for x in R),len(R),"pairs",round(sum(x["asked_pairs"] for x in R)/len(R),1))
