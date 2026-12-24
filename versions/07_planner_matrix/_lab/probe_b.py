import logging, parts, lab
logging.disable(logging.INFO)
import random
real_ensure = lab.Scores.ensure_pairs
seen = set(); count = {}
def ensure(self, pairs, **k):
    for q, p in pairs:
        key = (lab.M.hashlib.sha1(q.encode()).hexdigest() if hasattr(lab.M, "hashlib") else q, p)
        if (q, p) not in seen:
            from _shared.gpu_client import sha1
            if (sha1(q), sha1(p)) not in self.scores: count[cur] = count.get(cur, 0) + 1
            seen.add((q, p))
    return real_ensure(self, pairs, **k)
lab.Scores.ensure_pairs = ensure
for c in ("B0", "B1", "B2"):
    for n in parts.SETS:
        cur = f"{c}_{n}"; lab.run("probe", parts.plans(c, n), mode="probe")
print(count, "total", sum(count.values()))
