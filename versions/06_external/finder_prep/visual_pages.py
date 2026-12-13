"""Pages whose content our pipeline does not read: pictures/charts (Docling picture box >= 3 % of the page is never read by a model, config.py).

Without running Docling, per page from the PDF alone:
  raster  - a raster image covering >= 3 % of the page (MIN_PICTURE_SHARE in image_regions.py); icons/logos are smaller
  vector  - a likely vector chart: >= 4 filled bars on one baseline (or one left edge) with >= 3 different lengths
            (table shading has equal heights), or >= 20 diagonal line segments (line chart), or a filled curved shape
            >= 1 % of the page (pie/area; bullets are smaller). First version (curve count / narrow rects) flagged
            bullets and shaded tables: checked by eye 09/12.
  textless- under 50 characters of text: a scan, sent to OCR (Chandra) by the pipeline, so not lost
Then for each sample question: the pages holding its references, and whether any of them is a raster/vector page.

usage: python visual_pages.py <finder_dir> <out_csv>
"""
import os, re, sys, json
import pandas as pd
import pymupdf

root, out_csv = sys.argv[1], sys.argv[2]
norm = lambda s: re.sub(r"[^a-z0-9]+", "", s.lower())
d = pd.read_parquet(os.path.join(root, "train.parquet")).set_index("_id")
sample = pd.read_csv(os.path.join(root, "sample.csv"))


def page_flags(p):
    W, H = p.rect.width, p.rect.height
    area = W * H
    raster = any((b[2] - b[0]) * (b[3] - b[1]) >= 0.03 * area for b in (i["bbox"] for i in p.get_image_info()))
    big_curved = diagonal = 0
    by_base, by_left = {}, {}
    for dr in p.get_drawings():
        kinds = [it[0] for it in dr["items"]]
        r = dr["rect"]
        if dr.get("fill") is not None and "c" in kinds and r.width * r.height >= 0.01 * area:
            big_curved += 1  # pie slice / area chart; a bullet or rounded corner is smaller
        for it in dr["items"]:
            if it[0] == "l":
                a, b = it[1], it[2]
                if abs(a.x - b.x) > 1 and abs(a.y - b.y) > 1:
                    diagonal += 1  # line chart; table rules are horizontal or vertical
        if dr.get("fill") is not None and kinds and all(k == "re" for k in kinds) and r.height > 0.005 * H and r.width > 0.005 * W:
            by_base.setdefault(round(r.y1), []).append(round(r.height))
            by_left.setdefault(round(r.x0), []).append(round(r.width))
    bars = any(len(v) >= 4 and len(set(v)) >= 3 for g in (by_base, by_left) for v in g.values())
    # bars is computed but NOT used: on a 12-page eye check 11 were shaded tables (09/12)
    return raster, diagonal >= 20 or big_curved >= 1, len(p.get_text().strip()) < 50


rows, qrows, flagged = [], [], []
for t in sorted(os.listdir(os.path.join(root, "pdf"))):
    doc = pymupdf.open(os.path.join(root, "pdf", t, t + ".pdf"))
    flags, bodies = [], []
    for p in doc:
        flags.append(page_flags(p))
        bodies.append(norm(p.get_text()))
        if (flags[-1][0] or flags[-1][1]) and not flags[-1][2]:
            flagged.append({"ticker": t, "page": p.number + 1, "raster": flags[-1][0], "vector": flags[-1][1]})
    rows.append({"ticker": t, "pages": len(doc),
                 "raster": sum(f[0] for f in flags), "vector": sum(f[1] for f in flags),
                 "raster_or_vector": sum(f[0] or f[1] for f in flags), "textless": sum(f[2] for f in flags)})
    for qid in sample[sample.ticker == t]._id:
        pages = set()
        for ref in d.loc[qid, "references"]:
            n = norm(ref)
            probes = [n[i:i + 40] for i in range(0, max(len(n) - 39, 1), max((len(n) - 40) // 7, 1))][:8]
            for i, b in enumerate(bodies):
                if any(pr in b for pr in probes):
                    pages.add(i)
        hit = sorted(i + 1 for i in pages if (flags[i][0] or flags[i][1]) and not flags[i][2])  # a scan goes to OCR
        qrows.append({"_id": qid, "ticker": t, "ref_pages": " ".join(str(i + 1) for i in sorted(pages)), "visual_ref_pages": " ".join(map(str, hit))})

df = pd.DataFrame(rows)
q = pd.DataFrame(qrows)
q.to_csv(out_csv, index=False)
pd.DataFrame(flagged).to_csv(out_csv.replace(".csv", "_flagged.csv"), index=False)
print(df.to_string(index=False))
tot = df[["pages", "raster", "vector", "raster_or_vector", "textless"]].sum()
print("TOTAL", tot.to_dict(), f"share raster_or_vector = {tot.raster_or_vector / tot.pages:.1%}")
print(json.dumps({"questions": len(q), "with_a_visual_ref_page": int((q.visual_ref_pages != "").sum())}))
