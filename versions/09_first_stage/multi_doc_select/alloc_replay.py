"""Replay of the multi-document selection from stored scores (0 GPU, 0 API). Arms fixed before the numbers:
A0 production | A1 no search with the question over all reports | A2 a chunk that does not fit is skipped instead of ending the selection
A3 = A1 + A2 | A4 a search whose next chunk is already taken gives its next new one in the same turn | A5 = A1 + A4
A6 all searches pooled, each chunk once with its best score, taken by score | A7 the same pooled inside each report, reports take turns
Worth proposing only if >= +3 and <= -1 (TK-41/43 used the same bar on dev)."""
import sys,json,asyncio,pickle
from pathlib import Path
M=Path(sys.argv[1]); S=Path(sys.argv[2]); sys.path[:0]=[str(M/"versions/02_multi_doc"),str(M/"versions")]
from _multi_common import run_multidoc_version_async
from _shared.datasets import load_audit_chunks, nd
from _shared.metrics import chunk_pages
tr={}
res=asyncio.run(run_multidoc_version_async(version_dir=None,version_id="replay",variant="v4_winrank10_chandra",chunk_method="st1024_chandra",mode="replay",trace=tr,log_path=S/"alloc_replay.log"))
rows=res["per_question"]["per_question.jsonl"]
ch={c["chunk_id"]:c for c in load_audit_chunks("st1024_chandra","heldout_50")}
pickle.dump({"trace":tr,"rows":rows,"meta":{k:(nd(c["doc_id"]),sorted(chunk_pages(c))) for k,c in ch.items()}},open(S/"alloc_trace.pkl","wb"))
print(len(rows),len(tr),sum(r["page"]["comp"] for r in rows if "page" in r))
