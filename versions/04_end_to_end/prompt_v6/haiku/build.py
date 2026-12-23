"""Files for the Haiku trial: one question each, the old draft (18 rules) or the approved prompt (21 rules). 0 API calls.
  python haiku/build.py <main folder> <folder of the old draft: main.txt, tools.txt, vi.txt>"""
import hashlib, json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H = v.generator, Path(__file__).resolve().parent
OLD = [(Path(sys.argv[2]) / f"{n}.txt").read_text(encoding="utf-8").strip() for n in ("main", "tools", "vi")]
NEW = [g.SYSTEM_V6, g.TOOL_LINES_V6.strip(), g.LANGUAGE_VI_V6]
items = {i["id"]: i for i in v.load_items()}
stored = {r["id"]: r["key"] for r in v._lines(v.HERE / "results/run1/v6/answers.jsonl")}
BOTH = ["01865", "00807", "00499", "01226", "01858", "03029"]
full = lambda s: next(i for i in items if i.endswith(s))
vi = "Biên lợi nhuận hoạt động của 3M năm 2022 thay đổi do những yếu tố nào? Nếu biên lợi nhuận hoạt động không phải chỉ số hữu ích cho công ty như thế này thì nói rõ và giải thích vì sao."
jobs = [(full(s), arm, None) for s in BOTH for arm in ("draft", "new")] + [("mdg_b01_007", "new", None), (full("01226"), "new", vi)]
random.Random(7).shuffle(jobs)
key = {}
for n, (qid, arm, other) in enumerate(jobs, 1):
    req = items[qid]["req"]["v6"]; msgs = req["messages"]
    if other:
        v.settings.GENERATION_PROMPT = "v6"; msgs = g.build_messages(g.build_context(req["chunks"]), other, False, req["notes"]); v.settings.GENERATION_PROMPT = "v5"
    msgs = g.tool_messages(msgs); system = msgs[0]["content"]
    if arm == "draft":
        for a, b in zip(NEW, OLD): system = system.replace(a, b)
        old_msgs, closing = [dict(msgs[0], content=system), *msgs[1:]], system.replace("\n\n" + OLD[1], "")
        same = hashlib.sha256(json.dumps([v.settings.DEFAULT_LLM_MODEL, old_msgs, closing], ensure_ascii=False).encode()).hexdigest() == stored[qid]
        assert same, ("not the messages of the pilot", qid)
    name = f"q{n:02d}"; q = other or items[qid]["question"]
    key[name] = {"id": qid, "arm": arm, "question": q, "forced": v.calculator.first_tool_choice(q) == "required", "notes": req["notes"]}
    text = "===== SYSTEM =====\n" + system + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:])
    (H / "items" / f"{name}.txt").write_text(text, encoding="utf-8", newline="\n")
    print(name, "forced" if key[name]["forced"] else "free", "chars", len(text), "longest line", max(map(len, text.splitlines())))
(H / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
(H / "tools.json").write_text(json.dumps(v.calculator.TOOLS, ensure_ascii=False, indent=1), encoding="utf-8")
