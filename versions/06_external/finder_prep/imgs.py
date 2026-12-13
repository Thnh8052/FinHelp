"""Per PDF: pages, pages where images cover >=30% of the page, total images, pages with little text."""
import pymupdf, sys, os
R = sys.argv[1]
print('ticker pages img_pages(>=30%) img_share images textless')
for t in sorted(os.listdir(R)):
    doc = pymupdf.open(f'{R}/{t}/{t}.pdf'); heavy = n = tl = 0
    for p in doc:
        area = p.rect.width * p.rect.height; cov = 0
        for info in p.get_image_info():
            x0, y0, x1, y1 = info['bbox']; cov += max(0, x1 - x0) * max(0, y1 - y0); n += 1
        heavy += cov / area >= 0.3; tl += len(p.get_text().strip()) < 50
    print(t, len(doc), heavy, f'{heavy/len(doc):.0%}', n, tl)
