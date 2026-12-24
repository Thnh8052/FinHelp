"""run_big.py / run_store50.py with the retrieval of branch feat/answer-behavior (see run_v6.py): python run_v6_whole.py run_big.py 134 | run_big.py 84 | run_store50.py code gold shared_Q shared_QS
Same questions, arms and rule; results go to results/v6_big*.jsonl. The reports named by code must be those of the earlier choice file."""
import json
import runpy
import sys
import matrix as X
NEW = X.HERE.parents[1] / ".claude" / "worktrees" / "answer-behavior" / "backend"
import lab  # noqa: E402,F401
sys.path.insert(0, str(NEW))
import app  # noqa: E402
assert str(NEW).lower() in str(list(app.__path__)[0]).lower()
real = X.Bench.run


def run(self, tag, *a, **k):
    assert self.settings.MULTIDOC_QUESTION_LANE_ALL is False
    return real(self, "v6_" + tag, *a, **k)


X.Bench.run = run
script, args = sys.argv[1], sys.argv[2:]
name = X.HERE / "results" / f"big{50 if 'store50' in script else args[0]}_choice.json"
before = json.loads(name.read_text(encoding="utf-8")) if name.exists() else None
sys.argv = [script, *args]
runpy.run_path(str(X.HERE / script), run_name="__main__")
if before:
    now = json.loads(name.read_text(encoding="utf-8"))
    print("reports chosen by code differ from the earlier file on", sum(before["code"][i] != now["code"].get(i) for i in before["code"]), "of", len(before["code"]), flush=True)
