"""Zoom Vakit, second look (style "ring2"), for the test faces.

Like Zoom Vakit (tools/vakit.py, style "ring"): names just outside the dial at
the exact times, white until their time enters, then in its colour; a dot under
each name, white until then. What changes:

- colours: Güneş red (the sunrise kerahat starts there), İşrak amber,
  İkindi a sunset coral;
- the small dots between two times fade smoothly from the earlier time's colour
  to the later one's (Q steps); kerahat spans stay plain red;
- after İşrak and Yatsı, which have no next time on the ring, FADE minutes of
  dots in their colour fade out to black.

Options (one test face each): names on/off, dot step (3 or 6 minutes, or none),
chunk = 5 to draw five dots as one picture (fewer objects for the band to draw).
"""
import datetime, math
from PIL import Image, ImageDraw

import vakit as V1
from vakit import NAMES, RED, WHITE, rows, text_image, plain_dot, label_size

COLORS = [
    (167, 139, 250),   # İmsak    pre-dawn lavender
    (92, 190, 255),    # Sabah    cool sky
    RED,               # Güneş    the sunrise kerahat starts
    (255, 179, 64),    # İşrak    morning amber (the kerahat ends)
    RED,               # Zeval
    (255, 214, 10),    # Öğle     iOS yellow
    (255, 140, 105),   # İkindi   sunset coral
    RED,               # İsfirar
    (10, 132, 255),    # Akşam    evening blue
    RED,               # İştibak
    (94, 107, 255),    # Yatsı    bright lacivert
]
GRAD, PLAIN, FADE_OUT, FADE_IN = 1, 2, 3, 4
# (from, to, kind). GRAD/PLAIN: dots between two times. FADE_OUT: FADE minutes after
# `from`, its colour going to black. FADE_IN: FADE minutes before `from`, out of black,
# from the colour of `to` into the colour of `from` (as if the time is coming).
SPANS = [(0, 1, GRAD), (1, 2, GRAD), (2, 3, PLAIN), (3, None, FADE_OUT), (4, 3, FADE_IN),
         (4, 5, PLAIN), (5, 6, GRAD), (6, 7, GRAD), (7, 8, PLAIN), (8, 9, GRAD), (9, 10, PLAIN),
         (10, None, FADE_OUT), (0, 10, FADE_IN)]
Q = 10             # colour steps of a gradient or a fade
RED_FROM, RED_MAX = 0.75, 0.65  # the turn to red: last quarter of the way, 65% red at most
FADE = 60          # minutes of a fade (after İşrak and Yatsı, before Zeval and İmsak)
MARK_D = 8         # the dot under each name, 2x the small ones
CHUNK = 5          # dots per picture in the merged test

def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))

def toward(a, b, t):
    """Colour from time a to time b. Before a kerahat the time keeps its own colour and only
    the last part of the way turns, softly, towards red: which time it is stays clear."""
    if COLORS[b] == RED:
        t = max(0.0, (t - RED_FROM) / (1 - RED_FROM)) * RED_MAX
    return mix(COLORS[a], COLORS[b], t)

def palette():
    """All dot colours, and where each span's colours start in that list."""
    pal, base = [RED], []
    for a, b, kind in SPANS:
        if kind == PLAIN:
            base.append(0)
            continue
        base.append(len(pal))
        for j in range(Q):
            t = (j + 0.5) / Q
            if kind == GRAD:
                pal.append(toward(a, b, t))
            elif kind == FADE_OUT:
                pal.append(mix(COLORS[a], (0, 0, 0), t))
            else:   # FADE_IN: brightening, and turning from the earlier colour to this time's
                pal.append(mix((0, 0, 0), toward(b, a, t), t))
    return pal, base

def chunk_image(color, step, ss=4):
    """CHUNK dots along the ring as one flat picture, its middle dot at the pivot."""
    r, d = V1.RING_R, V1.SMALL_D
    half = (CHUNK - 1) // 2
    pts = [(r * math.sin(math.radians(k * step * 0.5)), r * (1 - math.cos(math.radians(k * step * 0.5))))
           for k in range(-half, half + 1)]
    w = math.ceil(2 * max(abs(x) for x, _ in pts) + d + 4)
    h = math.ceil(max(y for _, y in pts) + d + 4)
    h += h % 2 == 0          # odd, so the middle row holds the pivot
    cx, cy = w / 2, d / 2 + 2
    im = Image.new("L", (w * ss, h * ss), 0)
    dr = ImageDraw.Draw(im)
    for x, y in pts:
        X, Y = (cx + x) * ss, (cy + y) * ss
        dr.ellipse([X - d / 2 * ss, Y - d / 2 * ss, X + d / 2 * ss, Y + d / 2 * ss], fill=255)
    im = im.resize((w, h), Image.LANCZOS)
    out = Image.new("RGBA", (w, h), color + (0,))
    out.putalpha(im)
    return out, (round(cx), round(cy))

def spaced(ta, tb, kind, step):
    """(minute, fraction) of a span's dots, evenly spaced (src/main.lua does the same):
    between two times the dots sit at equal gaps from both; a fade fills FADE minutes."""
    if kind in (FADE_OUT, FADE_IN):
        n = max(1, round(FADE / step))
        if kind == FADE_OUT:
            return [(ta + FADE * j / n, j / n) for j in range(1, n + 1)]
        return [(ta - FADE + FADE * j / n, j / n) for j in range(n)]
    n = max(0, round((tb - ta) / step) - 1)
    return [(ta + (tb - ta) * j / (n + 1), j / (n + 1)) for j in range(1, n + 1)]

def events(day, now_min, table, step, chunk):
    """Same rules as src/main.lua (style ring2). Returns names [(i, minute)],
    single dots [(minute, colour)], chunks [(middle minute, colour)]."""
    pal, base = palette()
    ev, dots, chunks = {}, [], []
    lo, hi = now_min - V1.BEHIND, now_min + 720 - V1.BEHIND
    for k in (-1, 0, 1):
        t = table.get(day + datetime.timedelta(days=k))
        if not t:
            continue
        for i, m in enumerate(t):
            m += k * 1440
            if lo <= m < hi:
                ev[i] = m
        if not step:
            continue
        for si, (a, b, kind) in enumerate(SPANS):
            run = []
            for m, f in spaced(k * 1440 + t[a], None if b is None else k * 1440 + t[b], kind, step):
                c = 0 if kind == PLAIN else base[si] + min(Q - 1, int(f * Q))
                run.append((m, c))
            j = 0
            while j < len(run):
                if chunk and j + chunk <= len(run):
                    mid = run[j + chunk // 2]
                    if lo <= mid[0] < hi:
                        chunks.append(mid)
                    j += chunk
                else:
                    if lo <= run[j][0] < hi:
                        dots.append(run[j])
                    j += 1
    return sorted(ev.items()), dots, chunks

# Times are stored 2 characters each: the minute of the day (0..1439) in base 64.
# Lossless: the build decodes every one back and compares it with the table.
ALPH = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"

def encode(m):
    return ALPH[m // 64] + ALPH[m % 64]

def decode(s):
    return ALPH.index(s[0]) * 64 + ALPH.index(s[1])

MARGIN = 7          # days of the table kept on each side of a face's range

def assets(app, font_path, names=True, step=3, chunk=0, start=None, end=None):
    """start, end: the dates the face covers (datetime.date); a week more is kept
    on each side so yesterday's and tomorrow's dots are there at the edges."""
    every = rows()
    size = label_size(font_path, every)
    days = every
    if start or end:
        lo = (start or every[0][0]) - datetime.timedelta(days=MARGIN)
        hi = (end or every[-1][0]) + datetime.timedelta(days=MARGIN)
        days = [r for r in every if lo <= r[0] <= hi]
    table = {d: t for d, t in days}
    pal, base = palette()
    if names:
        for i, n in enumerate(NAMES):
            text_image(n, size, COLORS[i], font_path).save(app / f"v{i}.png")
            text_image(n, size, WHITE, font_path).save(app / f"vw{i}.png")
    labs = [text_image(n, size, COLORS[i], font_path) for i, n in enumerate(NAMES)]
    mark = plain_dot(MARK_D, WHITE)
    mark.save(app / "vm.png")
    mark_colors = list(dict.fromkeys(COLORS))
    for i, c in enumerate(mark_colors):
        plain_dot(MARK_D, c).save(app / f"vmc{i}.png")
    dot = plain_dot(V1.SMALL_D, RED)
    piv = (0, 0)
    ck = dot
    for i, c in enumerate(pal):
        plain_dot(V1.SMALL_D, c).save(app / f"vd{i}.png")
        if chunk:
            ck, piv = chunk_image(c, step)
            ck.save(app / f"vk{i}.png")
    pool, cpool = 0, 0
    for d, _ in days[::3]:
        for now in range(0, 1440, 30):
            _, ds, cs = events(d, now, table, step, chunk)
            pool, cpool = max(pool, len(ds)), max(cpool, len(cs))
    pool, cpool = pool + 4, (cpool + 2 if chunk else 0)   # sampled every 3rd day: a little spare
    data = "".join(encode(m) for _, t in days for m in t)
    flat = [m for _, t in days for m in t]
    assert [decode(data[i:i + 2]) for i in range(0, len(data), 2)] == flat, "time storage is not lossless"
    first = days[0][0]
    print(f"prayer table: {days[0][0]} .. {days[-1][0]}, {len(days)} days, {len(data)} bytes")
    spans = ",".join("{%d,%d,%d,%d}" % (a + 1, (b + 1) if b is not None else 0, kind, base[i])
                     for i, (a, b, kind) in enumerate(SPANS))
    return ("local require_vakit = {style=\"ring2\", base={%d,%d,%d}, days=%d, n=%d, enc=2, alph=\"%s\", "
            "data=\"%s\", labels={%s}, "
            "names=%s, dot={%d,%d}, mark={%d,%d}, mark_color={%s}, ring=%d, step=%d, q=%d, fade=%d, "
            "chunk=%d, chunk_size={%d,%d}, chunk_pivot={%d,%d}, pool=%d, cpool=%d, "
            "label_r=%d, box=%d, behind=%d, spans2={%s}}\n"
            % (first.year, first.month, first.day, len(days), len(NAMES), ALPH, data,
               ",".join("{%d,%d}" % im.size for im in labs), "true" if names else "false",
               *dot.size, *mark.size, ",".join(str(mark_colors.index(c)) for c in COLORS),
               V1.RING_R, step or 0, Q, FADE, chunk, *ck.size, *piv, pool if step else 0, cpool,
               V1.LABEL_R, V1.BOX, V1.BEHIND, spans))

def overlay(frame, hand_deg, camera_r, day, now_min, font_path, step=6):
    """The prayer layer on a screen frame (for the preview), as src/main.lua places it."""
    W, H = frame.size
    a = math.radians(hand_deg)
    cx, cy = W / 2 - camera_r * math.sin(a), H / 2 + camera_r * math.cos(a)
    every = rows()
    size = label_size(font_path, every)
    pal, _ = palette()
    ev, dots, _ = events(day, now_min, {d: t for d, t in every}, step, 0)

    def put(im, minute, r, turn=False):
        deg = (minute % 720) * 0.5
        if turn:
            im = im.rotate(-(deg - 180 if 90 < deg < 270 else deg), resample=Image.BICUBIC, expand=True)
        t = math.radians(deg)
        x, y = cx + r * math.sin(t), cy - r * math.cos(t)
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        layer.paste(im, (round(x - im.width / 2), round(y - im.height / 2)))
        frame.alpha_composite(layer)

    for m, c in dots:
        put(plain_dot(V1.SMALL_D, pal[c]), m, V1.RING_R)
    for i, m in ev:
        entered = m <= now_min
        put(plain_dot(MARK_D, COLORS[i] if entered else WHITE), m, V1.RING_R)
        put(text_image(NAMES[i], size, COLORS[i] if entered else WHITE, font_path), m, V1.LABEL_R, turn=True)
    return frame
