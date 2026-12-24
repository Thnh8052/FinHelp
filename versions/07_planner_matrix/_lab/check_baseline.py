import lab
rows = lab.run("P", lab.base_plans(), mode="probe")
stored = {r["id"]: r for r in map(lab.json.loads, (lab.V / "02_multi_doc/v4_winrank10_chandra/results/per_question.jsonl").read_text(encoding="utf-8").splitlines())}
lab.compare(rows, stored, "P (replayed) vs stored")
print("same chunks:", sum(rows[i]["chunks"] == stored[i]["chunks"] for i in rows), "of", len(rows))
