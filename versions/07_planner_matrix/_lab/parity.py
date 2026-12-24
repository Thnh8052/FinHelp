"""The worker of today scores the pairs already stored as they were scored then."""
import random, time
import lab
pairs = []
real = lab.Scores.ensure_pairs
def grab(self, ps, **k):
    grab.store = self; pairs.extend(ps); return real(self, ps, **k)
lab.Scores.ensure_pairs = grab
ids = ["mdg_b01_002", "mdg_b05_003", "mdg_b09_004", "mdg_b14_002"]
lab.run("parity", {i: p for i, p in lab.base_plans().items() if i in ids}, ids=ids, mode="probe")
uniq = [p for p in dict.fromkeys(pairs)]; random.seed(0); random.shuffle(uniq); uniq = uniq[:256]
g = lab.Remote(); t = time.time(); s = g.rerank(uniq); dt = time.time() - t
d = [abs(a - grab.store.get(*p)) for a, p in zip(s, uniq)]
print(f"{len(uniq)} pairs {dt:.1f} s = {len(uniq)/dt:.1f}/s  mean diff {sum(d)/len(d):.5f}  max {max(d):.5f}  missing {len(grab.store.missing)}")
