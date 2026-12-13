"""Write sample.csv (questions whose every reference is in the PDF) and pdf_manifest.csv (ticker, pages, sha256, url)."""
import pymupdf, sys, re, hashlib, os, pandas as pd
R = sys.argv[1]; norm = lambda s: re.sub(r'[^a-z0-9]+', '', s.lower())
DROP = {'LIN', 'POOL'}  # broken text layer: references cannot be checked
d = pd.read_parquet(R + '/train.parquet').set_index('_id')
m = pd.read_csv(R + '/map.csv'); m = m[m.ticker.notna() & ~m.ambiguous]
src = dict(l.split(' ', 1) for l in open(R + '/sources.txt').read().split('\n') if l.strip())
keep, man = [], []
for t in sorted(os.listdir(R + '/pdf')):
    p = f'{R}/pdf/{t}/{t}.pdf'; doc = pymupdf.open(p)
    man.append({'ticker': t, 'pages': len(doc), 'sha256': hashlib.sha256(open(p, 'rb').read()).hexdigest(),
                'url': src[t].strip(), 'used': t not in DROP})
    if t in DROP: continue
    body = norm(' '.join(x.get_text() for x in doc))
    for q in m[m.ticker == t]._id:
        ok = True
        for r in d.loc[q, 'references']:
            n = norm(r); pr = [n[i:i+40] for i in range(0, max(len(n)-39, 1), max((len(n)-40)//7, 1))][:8]
            ok &= sum(x in body for x in pr) * 2 >= len(pr)
        if ok:
            keep.append({'_id': q, 'ticker': t, 'category': d.loc[q, 'category'], 'type': d.loc[q, 'type'], 'reasoning': d.loc[q, 'reasoning']})
k = pd.DataFrame(keep); k.to_csv(R + '/sample.csv', index=False); pd.DataFrame(man).to_csv(R + '/pdf_manifest.csv', index=False)
print(len(k), k.ticker.nunique()); print(k.category.value_counts().to_dict()); print(k.type.value_counts().to_dict()); print('reasoning', k.reasoning.sum())
print('pages used', sum(x['pages'] for x in man if x['used']))
