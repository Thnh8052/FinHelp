"""Map each FinDER question to the 10-K HTML (ticker) whose text contains its references.

usage: python map_finder.py <finder_dir> <out_csv>
"""
import html as H, json, os, re, sys, collections
import pandas as pd

root, out = sys.argv[1], sys.argv[2]
norm = lambda s: re.sub(r"[^a-z0-9]+", "", s.lower())

texts = {}
for f in sorted(os.listdir(os.path.join(root, "html"))):
    raw = open(os.path.join(root, "html", f), encoding="utf-8", errors="ignore").read()
    raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    txt = H.unescape(re.sub(r"<[^>]+>", " ", raw))
    texts[f[:-5]] = norm(txt)
    fy = re.search(r"fiscal\s+year\s+ended\s+([A-Za-z]+\s+\d{1,2},\s+\d{4})", txt, re.I)
    texts[f[:-5] + "#fy"] = fy.group(1) if fy else ""
print("loaded", len(texts) // 2, file=sys.stderr)

d = pd.read_parquet(os.path.join(root, "train.parquet"))
rows = []
for r in d.itertuples():
    hits = collections.Counter()
    tickers = [t for t in texts if not t.endswith("#fy")]
    named = [t for t in set(re.findall(r"[A-Z][A-Z.]{0,5}", r.text)) if t in texts]
    allprobes = []
    for ref in r.references:
        n = norm(ref)
        # several probes per reference so table whitespace does not break matching
        probes = [n[i:i + 60] for i in range(0, max(len(n) - 60, 1), max(len(n) // 4, 1))][:4]
        allprobes.append([p for p in probes if len(p) >= 30])
    for cands in (named, tickers):
        for probes in allprobes:
            for t in cands:
                if any(p in texts[t] for p in probes):
                    hits[t] += 1
        if hits:
            break
    best = hits.most_common(2)
    rows.append({
        "_id": r._1, "ticker": best[0][0] if best else "",
        "ambiguous": len(best) > 1 and best[0][1] == best[1][1],
        "refs": len(r.references), "refs_found": best[0][1] if best else 0,
        "category": r.category, "type": r.type, "reasoning": r.reasoning,
    })
m = pd.DataFrame(rows)
m["fy"] = m.ticker.map(lambda t: texts.get(t + "#fy", ""))
m.to_csv(out, index=False)
print(json.dumps({
    "rows": len(m), "unmatched": int((m.ticker == "").sum()),
    "ambiguous": int(m.ambiguous.sum()),
    "all_refs_found": int((m.refs_found == m.refs).sum()),
}))
