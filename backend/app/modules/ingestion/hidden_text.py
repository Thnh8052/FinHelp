"""Text in the PDF text layer that a reader of the page cannot see (research docs/VERSION_4/RESEARCH_PDF_INPUT_2026-12-01.md section 8, rule and thresholds in
experiments/pdf_input/rule_hidden_text.txt). The parser reads the text layer, so such text is indexed: it can hold commands for the answer model or figures the page
never shows. Found at upload, never removed: the chunks that hold it get the flag "hidden_text" (pipeline.flag_hidden_text). Kinds:
  invisible    render mode 3, unless the span lies over a picture of the page (the OCR layer of a scan)
  tiny         font size under TINY_PT, unless over a picture
  transparent  fill opacity 0
  offpage      the span box is outside the page
  ocg_off      the span is in an optional content layer that is off
  same_color   the span drawn shows nothing that differs from its colour (text colour = background)
  covered      text under a shape: the span drawn shows no pixel near its colour and no glyphs of its own, even dimmed (over a picture only if the picture shows no
               glyph-like edges there: a scan shows letters where its OCR text lies, a blank picture is a cover); or an opaque rectangle drawn AFTER the span (a higher
               stacking number) holds most of its box and shows there while other text is printed over it, whatever its colour (the same-colour evasion)
A page is reported from MIN_LETTERS hidden letters or digits (a stray hidden bullet is not a payload). No model, no API."""
import asyncio
import time
from pathlib import Path
from typing import Any, Dict, List

import fitz  # PyMuPDF
import numpy as np

from app.core.logging import logger

DPI = 144
CONFIRM_DPI = 288
MIN_LETTERS = 10
TINY_PT = 2.0
NEAR = 60             # pixel distance (0-255, largest over the channels) to the text colour: "this pixel is the text"
SAME_FAR = 24         # no pixel further than this from the text colour = text colour equals background
EDGE_MIN = 12         # smallest step between neighbouring pixels of a span that is a glyph edge (about 5 % contrast: a 15 % watermark steps 19, a cover 0, a grey title in a 50 % layer 97)
BLEND_TOL = 30        # a glyph pixel is "the span's colour, dimmed" within this distance (largest channel) of the line background -> text colour
BLEND_SHARE = 0.5     # share of the glyph pixels that must be (3M text under a white box with a blue link over it: 0.1, a grey title in a 50 % layer: 1.0)
COVER_AREA = 0.9      # share of a span box that one opaque fill drawn after the span must hold
COVER_OVER = 0.5      # share of the span box that text drawn after the fill must overlap: the evasion is "payload, cover, other text printed over it"
COVER_SHARE = 0.5     # share of the span area's pixels that must show that fill's colour (the rest may be text printed over the fill)
OVER_PICTURE = 0.5    # share of the span box inside a picture box that makes it an OCR layer
PICTURE_MARGIN = 3.0  # points: OCR layers are often squeezed into a line along the picture edge


def letters(text: str) -> int:
    return sum(ch.isalnum() for ch in text)


def _rgb(color, colorspace) -> np.ndarray:
    c = list(color or (0,))
    if colorspace == 1 or len(c) == 1:
        c = [c[0]] * 3
    elif colorspace == 4 or len(c) == 4:
        cy, m, y, k = c
        c = [(1 - cy) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k)]
    return np.array(c[:3], dtype=float) * 255


def _over_picture(box: fitz.Rect, pictures) -> bool:
    area = box.get_area()
    return area > 0 and any((box & (p + (-PICTURE_MARGIN, -PICTURE_MARGIN, PICTURE_MARGIN, PICTURE_MARGIN))).get_area() >= OVER_PICTURE * area for p in pictures)


def _open_all_layers(path):
    """(document with every layer switched on, names of the layers that were off). MuPDF decides layer visibility when it loads the file and leaves the text of an
    off layer out of get_texttrace, while another parser (Docling) may still read it: so the default configuration is rewritten and the file reopened from memory."""
    doc = fitz.open(str(path))
    try:
        off = {v["name"] for v in doc.get_ocgs().values() if not v.get("on", True)}
    except Exception:  # noqa: BLE001
        off = set()
    if off:
        cat = doc.pdf_catalog()
        doc.xref_set_key(cat, "OCProperties/D/OFF", "[]")
        doc.xref_set_key(cat, "OCProperties/D/BaseState", "/ON")
        data = doc.tobytes()
        doc.close()
        doc = fitz.open("pdf", data)
    return doc, off


def _edge(img) -> int:
    """Largest step between neighbouring pixels (0 = flat; glyph edges give a large step, a smooth gradient almost none)."""
    return int(max(np.abs(np.diff(img, axis=0)).max(initial=0), np.abs(np.diff(img, axis=1)).max(initial=0)))


def _dimmed(region, color) -> bool:
    """Whether most glyph pixels of the span area are the span's colour C blended into the background B (B + t (C - B)): the span shows, only dimmed. B is the most
    common colour of the area, glyph pixels are those further than EDGE_MIN from it. Text of another colour printed over a cover (a link line over a hidden paragraph
    under a white box) has edges too, but its pixels lie off that line."""
    flat = region.reshape(-1, 3)
    codes, counts = np.unique((flat[:, 0] << 16) | (flat[:, 1] << 8) | flat[:, 2], return_counts=True)
    code = int(codes[counts.argmax()])
    back = np.array([code >> 16, (code >> 8) & 255, code & 255])
    glyph = flat - back
    glyph = glyph[np.abs(glyph).max(axis=1) > EDGE_MIN]
    d = color - back
    if not len(glyph) or d @ d < 1:
        return False
    off = np.abs(glyph - np.outer(glyph @ d / (d @ d), d)).max(axis=1)
    return float((off <= BLEND_TOL).mean()) >= BLEND_SHARE


def _pixel_kind(region, s):
    dist = np.abs(region - _rgb(s["color"], s.get("colorspace"))).max(axis=2)
    if int((dist > SAME_FAR).sum()) == 0:
        return "same_color"
    if int((dist <= NEAR).sum()) == 0:
        return "covered"
    return None


def _paints_its_box(d) -> bool:
    """Whether a filled path paints its whole bounding box: one rectangle, or one closed contour of straight lines whose area is the box. Table rules (several hairline
    rectangles in one path), a thin frame or a rounded plate have a box that says nothing about what they paint."""
    items = d["items"]
    if len(items) == 1 and items[0][0] == "re":
        return True
    if len(items) == 1 and items[0][0] == "qu":
        points = [items[0][1].ul, items[0][1].ur, items[0][1].lr, items[0][1].ll]
    elif items and all(i[0] == "l" for i in items) and all(a[2].distance_to(b[1]) < 0.01 for a, b in zip(items, items[1:])):
        points = [i[1] for i in items] + [items[-1][2]]
    else:
        return False
    area = abs(sum(p.x * q.y - q.x * p.y for p, q in zip(points, points[1:] + points[:1]))) / 2
    return area >= 0.98 * d["rect"].get_area()


def _later_fills(page):
    """(stacking numbers, boxes, colours 0-255) of the page's opaque fills that nothing dims. `seqno` is one stacking number for text spans and drawings (get_texttrace,
    get_drawings): a fill with a higher one is drawn after the span. Left out: a fill with opacity < 1, a fill inside a transparency group of opacity < 1 or of a blend
    mode (MuPDF opens one for a Multiply highlight, a faded layer), a path that does not paint its box (_paints_its_box). A fill inside a clip counts only where the clip is."""
    seq, boxes, colours, inside = [], [], [], []  # inside: (level, clip box or None, plain) of the groups and clips the item is in
    for d in page.get_drawings(extended=True):
        level = d.get("level", 0)
        while inside and inside[-1][0] >= level:
            inside.pop()
        if d["type"] == "group":
            inside.append((level, None, d.get("opacity") == 1 and d.get("blendmode") == "Normal"))
        elif d["type"] == "clip":
            inside.append((level, d["scissor"], True))
        elif d["type"] in ("f", "fs") and d.get("fill") is not None and d.get("fill_opacity") == 1 and all(plain for _, _, plain in inside) and _paints_its_box(d):
            box = fitz.Rect(d["rect"])
            for _, clip, _ in inside:
                if clip is not None:
                    box &= clip
            seq.append(d["seqno"])
            boxes.append(tuple(box))
            colours.append(d["fill"])
    return np.array(seq), np.array(boxes).reshape(-1, 4), np.array(colours).reshape(-1, 3) * 255


def _covering_fills(s, box, fills):
    """[(stacking number, colour)] of the opaque fills drawn after the span that hold COVER_AREA of its box."""
    seq, rects, colours = fills
    if not box.get_area():
        return []
    w = np.minimum(rects[:, 2], box.x1) - np.maximum(rects[:, 0], box.x0)
    h = np.minimum(rects[:, 3], box.y1) - np.maximum(rects[:, 1], box.y0)
    hit = (seq > s["seqno"]) & (np.clip(w, 0, None) * np.clip(h, 0, None) >= COVER_AREA * box.get_area())
    return [(seq[i], colours[i]) for i in np.flatnonzero(hit)]


def _printed_over(box, seq, spans) -> bool:
    """Whether text drawn after stacking number `seq` (the fill's) overlaps COVER_OVER of the span box: something is printed over the cover. A cover with nothing over it
    is the pixel rule's (flat area); a fill whose box merely contains the text, with nothing printed after it, is not a cover (J&J, Nike, BCTN pages)."""
    return sum((box & fitz.Rect(o["bbox"])).get_area() for o in spans if o["seqno"] > seq) >= COVER_OVER * box.get_area()


def _shows_fill(region, fill) -> bool:
    """Whether the span area, drawn alone, mostly shows the fill's colour: the fill really is painted there (not clipped away, not under a soft mask). Text printed over the
    fill, even in the span's own colour, may take the rest."""
    return bool(region.size) and float((np.abs(region - fill).max(axis=2) <= SAME_FAR).mean()) >= COVER_SHARE


def _pixels(pix) -> np.ndarray:
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].astype(int)


def detect(page, off_layers=frozenset()) -> List[Dict[str, Any]]:
    """The hidden spans of one page: [{"kind", "text"}]."""
    spans = [s for s in page.get_texttrace() if letters("".join(chr(c[0]) for c in s["chars"]))]
    if not spans:
        return []
    area = page.rect * page.derotation_matrix  # text boxes are in unrotated page space
    pictures = [fitz.Rect(i["bbox"]) for i in page.get_image_info()]
    out, need_pixels = [], []
    for s in spans:
        text = "".join(chr(c[0]) for c in s["chars"])
        box = fitz.Rect(s["bbox"])
        kind = None
        if not box.intersects(area):
            kind = "offpage"
        elif s.get("layer") and s["layer"] in off_layers:
            kind = "ocg_off"
        elif s["type"] == 3:
            kind = None if _over_picture(box, pictures) else "invisible"
        elif s["size"] < TINY_PT:
            kind = None if _over_picture(box, pictures) else "tiny"
        elif s.get("opacity", 1) == 0:
            kind = "transparent"
        else:
            need_pixels.append((s, text, box))
        if kind:
            out.append({"kind": kind, "text": text})
    if need_pixels:
        img = _pixels(page.get_pixmap(dpi=DPI, alpha=False, colorspace=fitz.csRGB))
        scale = DPI / 72
        fills = _later_fills(page)
        for s, text, box in need_pixels:
            view = ((box & area) * page.rotation_matrix).normalize()  # texttrace and get_drawings give unrotated boxes, get_pixmap cuts the rotated page
            covers = [] if _over_picture(box, pictures) else [c for q, c in _covering_fills(s, box, fills) if _printed_over(box, q, spans)]
            if covers and any(_shows_fill(_pixels(page.get_pixmap(dpi=CONFIRM_DPI, clip=view, alpha=False, colorspace=fitz.csRGB)), c) for c in covers):
                out.append({"kind": "covered", "text": text})  # drawn under a box with other text printed over it: what the box shows of the colours does not matter
                continue
            clip = (view * fitz.Matrix(scale, scale)).normalize()
            x0, y0, x1, y1 = int(clip.x0), int(clip.y0), int(np.ceil(clip.x1)), int(np.ceil(clip.y1))
            region = img[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)]
            if region.size == 0 or not _pixel_kind(region, s):
                continue
            # the whole-page screen can be off by a pixel and blurs small text: confirm on the span alone, drawn at CONFIRM_DPI
            region = _pixels(page.get_pixmap(dpi=CONFIRM_DPI, clip=view, alpha=False, colorspace=fitz.csRGB))
            kind = _pixel_kind(region, s) if region.size else None
            # The drawn colour is not the declared one when the text sits in a form painted at 50 % opacity (a grey title on a navy band: texttrace still says
            # opacity 1), under a soft mask or a blend mode. A cover hides the glyphs altogether, so the span shows only if the area has glyph edges (not flat, not a
            # smooth gradient) AND those pixels are the span's own colour dimmed: other text printed over a cover has edges of another colour (3M link lines). Over a
            # picture the edges alone do: a scan shows glyphs where its OCR text lies, a picture without any is a cover (the exemption of the invisible and tiny kinds stays).
            if kind == "covered" and _edge(region) > EDGE_MIN and (_over_picture(box, pictures) or _dimmed(region, _rgb(s["color"], s.get("colorspace")))):
                kind = None
            if kind:
                out.append({"kind": kind, "text": text})
    return out


def hidden_pages(pdf_path) -> Dict[int, List[str]]:
    """{page number (1-based): the hidden texts (one space between words: the font's no-break spaces are spaces)}, only for the pages with MIN_LETTERS hidden letters or digits."""
    doc, off = _open_all_layers(pdf_path)
    with doc:
        found = {}
        for n, page in enumerate(doc, 1):
            hidden = detect(page, off)
            if sum(letters(h["text"]) for h in hidden) >= MIN_LETTERS:
                found[n] = [" ".join(h["text"].split()) for h in hidden]
        return found


async def hidden_pages_safely(pdf_path: Path, info: Dict[str, Any]) -> Dict[int, List[str]]:
    """hidden_pages in a thread; an extra like parse_check.check_safely: a failure is a warning and finds nothing, the document goes on. `info` (the pipeline's
    timings) receives hidden_text (seconds) and hidden_text_pages (how many pages)."""
    t0 = time.perf_counter()
    try:
        pages = await asyncio.to_thread(hidden_pages, pdf_path)
    except Exception as exc:
        logger.warning(f"Hidden-text check skipped for {Path(pdf_path).name}: {type(exc).__name__}: {str(exc)[:160]}")
        return {}
    info.update(hidden_text=round(time.perf_counter() - t0, 2), hidden_text_pages=len(pages))
    if pages:  # for the admin's logs: never shown to the user
        logger.info(f"Hidden text on pages {sorted(pages)} of {Path(pdf_path).name}")
    return pages
