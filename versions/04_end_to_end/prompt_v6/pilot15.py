"""The questions of run 1 answered under both prompts: DOC_15_CAU.md for the owner, judge_items/<n>.json for the graders (the prompt that wrote each
answer is only in key_15.json, outside the folder the graders read). 0 API calls.  python pilot15.py <main folder>"""
import json
import random
import sys

import run_v6 as v

sys.stdout.reconfigure(encoding="utf-8")
items = {i["id"]: i for i in v.load_items()}
ans = {a: v.load(1, a) for a in v.ARMS}
ids = [i for i in items if all(ans[a].get(i, {}).get("answer_shown") for a in v.ARMS)]
out, key, rnd, folder = [f"# {len(ids)} câu, prompt cũ (v5) và prompt mới (v6)", ""], {}, random.Random(20261223), v.HERE / "judge_items"
folder.mkdir(exist_ok=True)
pairs = [(i, a) for i in ids for a in v.ARMS]
rnd.shuffle(pairs)
for n, (i, a) in enumerate(pairs, 1):
    it, key[n] = items[i], [i, a]
    (folder / f"{n:02d}.json").write_text(json.dumps({"item": n, "question": it["question"], "expected_behaviour": it["gold"].get("behavior") or "answer", "reference_answer": it["gold"]["answer"],
                                                      "how_the_reference_was_obtained": it["gold"].get("justification") or "none", "system_answer": ans[a][i]["answer_shown"],
                                                      "excerpts": v.generator.build_context(it["req"][a]["chunks"])}, ensure_ascii=False, indent=1), encoding="utf-8")
(v.HERE / "key_15.json").write_text(json.dumps(key, indent=0), encoding="utf-8")
for n, i in enumerate(ids, 1):
    it = items[i]
    out += [f"\n---\n\n## {n}. {i}", f"\n**Câu hỏi:** {it['question']}", f"\n**Đáp án:** {it['gold']['answer']}"]
    out += [f"\n### {name} ({ans[a][i]['words']} từ)\n\n{ans[a][i]['answer_shown']}" for a, name in (("v5", "Prompt cũ"), ("v6", "Prompt mới"))]
(v.HERE / "DOC_15_CAU.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
print(len(ids), "questions,", len(pairs), "answers to grade; excerpt words, mean", sum(len(json.loads((folder / f"{n:02d}.json").read_text(encoding="utf-8"))["excerpts"].split()) for n in key) // len(key))
