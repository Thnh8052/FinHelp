"""Trial of the consistency checks (branch feat/prompt-consistency f304759) on 40 questions: the 20 answers the tag faithfulness audit flagged
as contradicting the excerpts, and 20 others (10 FinanceBench + 10 MultiDoc, fixed seed). The branch's tool-mode prompt is swapped into this
process; excerpts, notes and the request hash are those of the tag. Answers in results/single_prompt_cc and multi_prompt_cc.
  python prompt_cc_trial.py <branch generator.py> dry|live [--judge]        (live and --judge are PAID)"""
import importlib.util, json, random, shutil, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_e2e as R
e2e, judge = R.e2e, R.judge
FIX, MODE = Path(sys.argv[1]).resolve(), sys.argv[2]
R.check_settings()
spec = importlib.util.spec_from_file_location("generator_cc", FIX); cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)
g = e2e.generator
g._to_nt, g.SYSTEM_V5_NT = cc._to_nt, cc.SYSTEM_V5_NT
assert "Consistency checks (apply to every sentence" in g.tool_messages(g.build_messages("ctx", "What was revenue?"))[0]["content"]

def ids():
    faith = [json.loads(l) for l in open(HERE.parent / "06_external/faithfulness/faithfulness_luna_tag.jsonl", encoding="utf-8")]
    out = {"single": [], "multi": []}
    for v in faith:
        if v["has_contradiction"]:
            c, i = v["key"].split(":"); out[c].append(i)
    rnd = random.Random(20261214)
    for c in out:
        rest = sorted(v["key"].split(":")[1] for v in faith if v["key"].startswith(c + ":") and not v["has_contradiction"])
        out[c] += rnd.sample(rest, 10)
    return out

if __name__ == "__main__":
    for config, want in ids().items():
        run, load = R.CONFIGS[config]
        rows = [r for r in load() if r["financebench_id"] in set(want)]
        out = R.out_dir(config, 1, "prompt_cc"); out.mkdir(parents=True, exist_ok=True)
        if config == "multi":
            shutil.copy(R.out_dir("multi", 1, "tag") / "unlisted.jsonl", out / "unlisted.jsonl")
        print(config, len(rows), json.dumps(e2e.run(run, rows, MODE, out, 0.08)), flush=True)
        if MODE == "live" and "--judge" in sys.argv:
            judge.configure(R.question_set(config), out)
            golds, recs = judge._inputs()
            res, spent = judge.run(golds, list(recs.values()), judge.JUDGED, judge.http_post(judge.api_key()), 0.04)
            judge.SUMMARY.write_text(judge.summary(golds, recs, judge._load(judge.JUDGED)), encoding="utf-8")
            print(f"{config} judged {len(res)}; spent {spent:.4f}", flush=True)
