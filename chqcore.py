"""Core logic for HazCheques: find cheques on a scanned page, read the cheque
number from the MICR line, and save each cheque as a small JPG.

Everything runs offline on the local PC. No data leaves the machine.
"""
import io
import re
import os
import sys

import cv2
import numpy as np
from PIL import Image

MAX_BYTES_DEFAULT = 30 * 1000  # 30 KB, decimal, so it passes strict upload limits too


# ---------------------------------------------------------------- loading
def load_pages(path, pdf_dpi=200):
    """Return a list of BGR images (one per page) from JPG/PNG/TIF/PDF."""
    ext = os.path.splitext(path)[1].lower()
    pages = []
    if ext == ".pdf":
        import pypdfium2 as pdfium  # small, offline PDF renderer

        pdf = pdfium.PdfDocument(path)
        for i in range(len(pdf)):
            img = pdf[i].render(scale=pdf_dpi / 72).to_pil().convert("RGB")
            pages.append(cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR))
    else:
        img = Image.open(path)
        n = getattr(img, "n_frames", 1)
        for i in range(n):
            img.seek(i)
            rgb = img.convert("RGB")
            pages.append(cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR))
    return pages


# ---------------------------------------------------------------- detection
def _runs(mask):
    """Start/end indices of consecutive True runs in a 1-D bool array."""
    runs, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append([start, i])
            start = None
    if start is not None:
        runs.append([start, len(mask)])
    return runs


def _printed_background(img):
    """Mask of the areas that are not plain white paper.

    Averaging each small neighbourhood turns a fine line pattern (the security
    print on many cheques) into an even tint, so a grey pattern counts just as
    much as a solid colour. The darkest colour channel is used because pale
    tints such as yellow barely show up in ordinary greyscale. "White" is
    measured from the image itself, since scanners differ.
    """
    w = img.shape[1]
    kernel = (max(3, w // 40), max(3, w // 90))
    tone = cv2.blur(img.min(axis=2), kernel)
    white = max(np.percentile(tone, 98), 200)
    return tone < white - 10


def find_cheques(page):
    """Return list of (x0, y0, x1, y1) boxes, one per cheque, top to bottom.

    Idea: every cheque has a large body with a printed background, coloured
    or grey, solid or patterned. We look for tall horizontal bands where most
    of the row is printed, then add the header (logo) above and the MICR
    strip below.
    """
    h, w = page.shape[:2]
    printed = _printed_background(page)
    rows = printed.mean(axis=1) > 0.55

    # close small gaps (thin dark lines of text inside the body)
    gap = max(3, int(0.03 * h))
    runs = _runs(rows)
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] <= gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    # a cheque body is a wide, low band; anything taller is a photo or a page of text
    bodies = [r for r in merged if 0.15 * w < (r[1] - r[0]) < 0.60 * w]
    if not bodies:
        return []

    gray = cv2.cvtColor(page, cv2.COLOR_BGR2GRAY)
    m = int(0.03 * w)  # ignore page/scanner edges
    ink_frac = (gray[:, m:w - m] < 150).mean(axis=1)  # share of dark print per row

    boxes = []
    for i, (b0, b1) in enumerate(bodies):
        bh = b1 - b0
        # --- bottom: the MICR strip is the strongest printed line just under the
        # body (on a tilted scan, slivers of the body itself can come
        # first; a taller band is the next cheque's logo)
        limit = h if i == len(bodies) - 1 else bodies[i + 1][0]
        limit = min(limit, b1 + int(0.40 * bh))
        below = [r for r in _runs(ink_frac[b1:limit] > 0.004)
                 if 2 <= r[1] - r[0] <= 0.04 * w and r[0] < 0.07 * w]
        if below:
            m0, m1 = max(below, key=lambda r: ink_frac[b1 + r[0]:b1 + r[1]].sum())
            bot = b1 + m1 + max(4, int(0.6 * (m1 - m0)))
        else:
            bot = b1 + int(0.27 * bh)
        # --- top: keep the whole header (logo, branch, date), which may have
        # blank gaps inside it, and trim only the empty paper above it
        start = 0 if i == 0 else boxes[-1][3]
        start = max(start, b0 - int(max(0.45 * bh, 0.14 * w)))
        top = start
        above = [r for r in _runs(ink_frac[start:b0] > 0.004) if r[1] - r[0] >= 2]
        if above:
            top = max(start, start + above[0][0] - max(3, int(0.02 * bh)))
        bot = min(bot, h)

        cols = printed[b0:b1].mean(axis=0) > 0.3
        xs = np.where(cols)[0]
        pad = int(0.01 * w)
        x0 = max(0, xs.min() - pad) if len(xs) else 0
        x1 = min(w, xs.max() + pad) if len(xs) else w
        boxes.append((int(x0), int(top), int(x1), int(bot)))
    return boxes


# ---------------------------------------------------------------- MICR OCR
_TEMPLATES = None
TW, TH = 20, 28


def _resource(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def _norm(glyph):
    """Normalise a binary glyph (ink=255) to a fixed-size float vector."""
    ys, xs = np.where(glyph > 0)
    g = glyph[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    g = cv2.resize(g, (TW, TH), interpolation=cv2.INTER_AREA).astype(np.float32)
    g -= g.mean()
    n = np.linalg.norm(g)
    return g / n if n else g


def _load_templates():
    global _TEMPLATES
    if _TEMPLATES is None:
        data = np.load(_resource("micr_templates.npz"))
        _TEMPLATES = (list(data["labels"]), data["vecs"], data["aspects"])
    return _TEMPLATES


def _glyphs(strip):
    """Split a binary MICR strip into glyphs (left to right)."""
    n, lab, stats, _ = cv2.connectedComponentsWithStats(strip, connectivity=8)
    comps = [stats[i] for i in range(1, n) if stats[i][4] >= 3]
    if not comps:
        return [], 0
    char_h = np.median([c[3] for c in comps if c[3] > 2] or [1])
    # keep components that sit on the main text line
    comps.sort(key=lambda c: c[0])
    big = 0.35 * np.median([c[4] for c in comps])
    groups = []  # [x0, x1, y0, y1, n_big_parts]
    for c in comps:
        x, y, cw, ch, area = c
        is_big = area >= big
        # Glue small pieces (MICR symbols are made of bars) to their
        # neighbour, but never glue two full-size digits together.
        if (groups and x <= groups[-1][1] + 0.18 * char_h
                and not (is_big and groups[-1][4] and x > groups[-1][1] - 0.3 * cw)):
            g = groups[-1]
            g[1] = max(g[1], x + cw)
            g[2] = min(g[2], y)
            g[3] = max(g[3], y + ch)
            g[4] += int(is_big)
        else:
            groups.append([x, x + cw, y, y + ch, int(is_big)])
    groups = [g[:4] for g in groups]
    return groups, char_h


def read_micr_line(cheque, collect=None):
    """Return the decoded MICR line as text, e.g. 'C123456C...'.

    Digits are 0-9; symbols: A=transit, B=amount, C=on-us, D=dash, ?=unknown.
    """
    labels, vecs, aspects = _load_templates()
    h, w = cheque.shape[:2]
    gray = cv2.cvtColor(cheque, cv2.COLOR_BGR2GRAY)
    # MICR sits in the bottom part of the cheque, on white paper
    y_from = int(h * 0.70)
    sub = gray[y_from:]
    _, bw = cv2.threshold(sub, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    bw[sub > 170] = 0
    # find the row band with the most "MICR-like" ink below the printed body
    white_row = _printed_background(cheque)[y_from:].mean(axis=1) < 0.55
    ink = (bw > 0).mean(axis=1)
    cand = white_row & (ink > 0.01)
    runs = [r for r in _runs(cand) if r[1] - r[0] >= 4]
    if not runs:
        return ""
    best = max(runs, key=lambda r: ink[r[0]:r[1]].sum())
    pad = 2
    r0, r1 = max(0, best[0] - pad), min(len(sub), best[1] + pad)
    strip = bw[r0:r1]
    # upscale small scans so glyphs have enough pixels
    scale = max(1.0, 40.0 / max(1, r1 - r0))
    if scale > 1:
        strip = cv2.resize(strip, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        _, strip = cv2.threshold(strip, 127, 255, cv2.THRESH_BINARY)
    groups, char_h = _glyphs(strip)
    out = []
    for x0, x1, y0, y1 in groups:
        g = strip[y0:y1, x0:x1]
        if g.sum() == 0 or (y1 - y0) < 0.4 * char_h:
            continue
        v = _norm(g).ravel()
        asp = (x1 - x0) / max(1, (y1 - y0))
        scores = vecs @ v - 0.8 * np.abs(np.log(asp / aspects))
        k = int(np.argmax(scores))
        out.append(labels[k] if scores[k] > 0.35 else "?")
        if collect is not None:
            collect.append((labels[k], scores[k], v, asp))
    return "".join(out)


def cheque_number(micr_text, digits=6):
    """Cheque number = first group of digits in the MICR line.

    UAE cheques print a 6-digit serial as the first MICR field. If the first
    group is not exactly that long we return None so the user is asked.
    """
    m = re.search(r"(?<!\d)\d{%d}(?!\d)" % digits, micr_text or "")
    return m.group() if m else None


def cheque_number_guess(micr_text):
    # only look at the start of the line: later digits are bank and account numbers
    m = re.search(r"\d{3,}", (micr_text or "")[:10])
    return m.group()[:6] if m else ""


# ---------------------------------------------------------------- saving
def encode_under(img_bgr, max_bytes=MAX_BYTES_DEFAULT):
    """Return JPEG bytes <= max_bytes, keeping as much quality as possible.

    Strategy: first lower JPEG quality (down to 40); if still too big, shrink
    the image 10% at a time and try again. Greyscale is never forced so the
    cheque colours stay visible.
    """
    rgb = Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
    scale = 1.0
    while True:
        im = rgb if scale == 1.0 else rgb.resize(
            (max(1, int(rgb.width * scale)), max(1, int(rgb.height * scale))), Image.LANCZOS)
        lo, hi, best = 40, 95, None
        while lo <= hi:  # binary search on quality
            q = (lo + hi) // 2
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=q, optimize=True, progressive=True, subsampling=2)
            if buf.tell() <= max_bytes:
                best = (buf.getvalue(), q, im.size)
                lo = q + 1
            else:
                hi = q - 1
        if best:
            return best
        scale *= 0.9
        if rgb.width * scale < 300:
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=30, optimize=True)
            return buf.getvalue(), 30, im.size


def process_file(path, out_dir, max_bytes=MAX_BYTES_DEFAULT, ask_name=None, log=print,
                 on_page=None, on_saved=None):
    """Full pipeline. ask_name(cheque_bgr, guess) -> str|None is called when
    the number could not be read. Returns list of saved file paths.

    on_page(page_bgr, boxes) and on_saved(info_dict) let a window follow along."""
    os.makedirs(out_dir, exist_ok=True)
    saved = []
    pages = load_pages(path)
    for p, page in enumerate(pages, 1):
        boxes = find_cheques(page)
        log(f"Page {p}: found {len(boxes)} cheque(s)")
        if on_page:
            on_page(page, boxes)
        for i, (x0, y0, x1, y1) in enumerate(boxes, 1):
            chq = page[y0:y1, x0:x1]
            micr = ""
            try:
                micr = read_micr_line(chq)
            except Exception as e:  # never crash on OCR
                log(f"  MICR read error: {e}")
            num = cheque_number(micr)
            source = "read"
            if not num:
                guess = cheque_number_guess(micr)
                num = ask_name(chq, guess) if ask_name else None
                source = "typed"
                if not num:
                    num = f"page{p}_cheque{i}"
                    source = "unnamed"
            name = _unique(os.path.join(out_dir, _safe(num) + ".jpg"))
            data, q, size = encode_under(chq, max_bytes)
            with open(name, "wb") as f:
                f.write(data)
            log(f"  {os.path.basename(name)}  {len(data)/1000:.1f} KB  "
                f"(quality {q}, {size[0]}x{size[1]}px)  MICR: {micr}")
            saved.append(name)
            if on_saved:
                on_saved({"path": name, "bytes": len(data), "source": source,
                          "page": p, "index": i - 1, "jpeg": data})
    return saved


def _safe(s):
    return "".join(c for c in s if c.isalnum() or c in "-_ ").strip() or "cheque"


def _unique(path):
    base, ext = os.path.splitext(path)
    n, p = 2, path
    while os.path.exists(p):
        p = f"{base}_{n}{ext}"
        n += 1
    return p
