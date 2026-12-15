"""Prayer times for Zoom Namaz: Türkiye Takvimi (turktakvim.com), Istanbul.

data/istanbul_turktakvim.csv is the takvim's own table (downloaded from
turktakvim.com "Diğer Vakitler"), one row per day. Nothing is calculated here:
the face looks up today's row.

On the dial an outer ring carries, for the next hours:
- a white dot and the coloured name at each time,
- lines from one time to the next in the earlier time's colour; every kerahat
  span is red: Güneş -> İşrak, Zeval -> Öğle, İsfirar -> Akşam, İştibak -> Yatsı.
src/main.lua places them; this file draws the pictures and the Lua table.
"""
import csv, datetime, math
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/istanbul_turktakvim.csv"

NAMES = ["İMSAK", "SABAH", "GÜNEŞ", "İŞRAK", "ZEVAL", "ÖĞLE", "İKİNDİ", "İSFİRAR", "AKŞAM", "İŞTİBAK", "YATSI"]
RED = (255, 69, 58)                 # kerahat, and nothing else (iOS red)
# Each time has its own colour for its name; red only for the kerahat times.
COLORS = [
    (167, 139, 250),   # İmsak    pre-dawn lavender
    (92, 190, 255),    # Sabah    cool sky
    (255, 159, 10),    # Güneş    sunrise orange (iOS orange)
    RED,               # İşrak    end of the sunrise kerahat
    RED,               # Zeval    start of the zeval kerahat (takvim: Kerâhet)
    (255, 214, 10),    # Öğle     iOS yellow
    (255, 203, 128),   # İkindi   soft afternoon apricot
    RED,               # İsfirar  start of the ikindi kerahat
    (10, 132, 255),    # Akşam    evening blue (iOS blue)
    RED,               # İştibak  start of the akşam kerahat
    (94, 107, 255),    # Yatsı    bright lacivert
]
# Lines between times (0-based): the earlier time's colour, red over every kerahat.
# No line İşrak -> Zeval (kuşluk) or Yatsı -> İmsak (night).
SPANS = [(0, 1, COLORS[0]), (1, 2, COLORS[1]), (2, 3, RED), (4, 5, RED), (5, 6, COLORS[5]),
         (6, 7, COLORS[6]), (7, 8, RED), (8, 9, COLORS[8]), (9, 10, RED)]
LINE_COLORS = list(dict.fromkeys(c for _, _, c in SPANS))

RING_R = 455                        # dots and lines, just outside the hour lines (440)
LABEL_R = 477                       # centre line of the names
LABEL_SIZE = 15
MARK_D = 7                          # white dot at each time
LINE_W = 3
PIECE = 10                          # a line is straight pieces of 10 minutes (bend under 0.5 px)
BEHIND = 120                        # a passed time leaves the ring 2 h later (long off screen)
WHITE = (255, 255, 255)
BOX = 2 * (LABEL_R + 48)            # the ring canvas, a bit wider than the dial


def rows():
    with DATA.open(encoding="utf-8") as f:
        r = list(csv.reader(f))[1:]
    return [(datetime.date.fromisoformat(d[0]), [int(t[:2]) * 60 + int(t[3:]) for t in d[1:]]) for d in r]


# The dial font has no İ, Ş, Ğ: build them from I, S, G plus the dot of i,
# the cedilla of Ç and the breve of Ă, so the names keep the dial's look.
COMPOSE = {"İ": ("I", "Ö", "O"), "Ş": ("S", "Ç", "C"), "Ğ": ("G", "Ă", "A")}   # İ: one dot of Ö

def _glyph(f, ch, h, base):
    im = Image.new("L", (int(f.getlength(ch)) + h, h), 0)
    ImageDraw.Draw(im).text((h // 2, base), ch, font=f, fill=255, anchor="ls")
    return im

def text_image(text, size, color, font_path, ss=4):
    f = ImageFont.truetype(str(font_path), size * ss)
    h = size * ss * 2
    base = int(size * ss * 1.4)
    track = size * ss * 0.08                     # a little letter spacing for small caps
    width = sum(f.getlength(COMPOSE.get(c, (c,))[0]) for c in text) + track * (len(text) - 1)
    mask = Image.new("L", (int(width) + h, h), 0)
    x = h // 2
    for c in text:
        if c in COMPOSE:
            letter, accented, plain = COMPOSE[c]
            g = _glyph(f, letter, h, base)
            mark = ImageChops.subtract(_glyph(f, accented, h, base), _glyph(f, plain, h, base))
            shift = round((f.getlength(letter) - f.getlength(plain)) / 2)
            if c == "İ":
                # keep the left dot of the two and centre it over the I
                b = mark.getbbox()
                mid = (b[0] + b[2]) // 2
                one = Image.new("L", mark.size, 0)
                one.paste(mark.crop((b[0], b[1], mid, b[3])), (b[0], b[1]))
                db = one.getbbox()
                dot_mid = (db[0] + db[2]) / 2
                stem_mid = h // 2 + f.getlength(letter) / 2
                mark, shift = one, round(stem_mid - dot_mid)
            g = ImageChops.lighter(g, ImageChops.offset(mark, shift, 0))
            adv = f.getlength(letter)
        else:
            g = _glyph(f, c, h, base)
            adv = f.getlength(c)
        mask.paste(ImageChops.lighter(mask.crop((round(x) - h // 2, 0, round(x) - h // 2 + g.width, h)), g),
                   (round(x) - h // 2, 0))
        x += adv + track
    box = mask.getbbox()
    pad = ss
    mask = mask.crop((box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad))
    w, hh = math.ceil(mask.width / ss), math.ceil(mask.height / ss)
    mask = mask.resize((w, hh), Image.LANCZOS)
    im = Image.new("RGBA", (w, hh), color + (0,))
    im.putalpha(mask)
    return im

def dot(d, color, ss=4):
    im = Image.new("L", ((d + 2) * ss, (d + 2) * ss), 0)
    ImageDraw.Draw(im).ellipse([ss, ss, (d + 1) * ss - 1, (d + 1) * ss - 1], fill=255)
    im = im.resize((d + 2, d + 2), Image.LANCZOS)
    out = Image.new("RGBA", im.size, color + (0,))
    out.putalpha(im)
    return out

def labels(font_path):
    return [text_image(n, LABEL_SIZE, COLORS[i], font_path) for i, n in enumerate(NAMES)]

def piece(color, ss=4):
    """One straight 10-minute piece of line, round ends, lying flat (Lua turns it)."""
    chord = 2 * RING_R * math.sin(math.radians(PIECE * 0.5 / 2))
    w, h = math.ceil(chord + LINE_W) + 2, LINE_W + 2
    im = Image.new("L", (w * ss, h * ss), 0)
    x0 = (w - chord - LINE_W) / 2
    ImageDraw.Draw(im).rounded_rectangle([x0 * ss, ss, (x0 + chord + LINE_W) * ss - 1, (1 + LINE_W) * ss - 1],
                                         radius=LINE_W * ss / 2, fill=255)
    im = im.resize((w, h), Image.LANCZOS)
    out = Image.new("RGBA", im.size, color + (0,))
    out.putalpha(im)
    return out

def assets(app, font_path):
    """Pictures for the ring and the Lua table `require_vakit`."""
    days = rows()
    labs = labels(font_path)
    for i, im in enumerate(labs):
        im.save(app / f"v{i}.png")
    mark = dot(MARK_D, WHITE)
    mark.save(app / "vm.png")
    for i, c in enumerate(LINE_COLORS):
        pc = piece(c)
        pc.save(app / f"vl{i}.png")
    # line pieces one 12-hour window can need, at most
    table = {d: t for d, t in days}
    pool = 0
    for d, _ in days:
        for now in range(0, 1440, 20):
            pool = max(pool, len(events(d, now, table)[1]))
    n = len(NAMES)
    data = "".join("%02d%02d" % divmod(m, 60) for _, t in days for m in t)
    first = days[0][0]
    return ("local require_vakit = {base={%d,%d,%d}, days=%d, n=%d, data=\"%s\", labels={%s}, mark={%d,%d}, "
            "piece={%d,%d}, piece_min=%d, ring=%d, label_r=%d, box=%d, behind=%d, pool=%d, spans={%s}}\n"
            % (first.year, first.month, first.day, len(days), n, data,
               ",".join("{%d,%d}" % im.size for im in labs), *mark.size, *pc.size, PIECE,
               RING_R, LABEL_R, BOX, BEHIND, pool,
               ",".join("{%d,%d,%d}" % (a + 1, b + 1, LINE_COLORS.index(c)) for a, b, c in SPANS)))

def events(day, now_min, table=None):
    """What the ring shows at now_min (minutes from today's midnight): same rules as src/main.lua.
    Returns [(name index, minute)], [(piece start minute, line colour index)]."""
    table = table or {d: t for d, t in rows()}
    ev, pieces = {}, []
    lo, hi = now_min - BEHIND, now_min + 720 - BEHIND
    for k in (-1, 0, 1):
        t = table.get(day + datetime.timedelta(days=k))
        if not t:
            continue
        for i, m in enumerate(t):
            m += k * 1440
            if lo <= m < hi:
                ev[i] = m
        for a, b, c in SPANS:
            s, e = max(k * 1440 + t[a], lo), min(k * 1440 + t[b], hi)
            if e - s <= 0:
                continue
            m = s
            while True:
                start = min(m, e - PIECE)
                pieces.append((start, LINE_COLORS.index(c)))
                if start >= e - PIECE:
                    break
                m += PIECE
    return sorted(ev.items()), pieces

def overlay(frame, hand_deg, camera_r, day, now_min, font_path):
    """Draw the ring onto a screen frame (for the preview), as the Lua face places it."""
    W, H = frame.size
    a = math.radians(hand_deg)
    cx, cy = W / 2 - camera_r * math.sin(a), H / 2 + camera_r * math.cos(a)
    labs = labels(font_path)
    pcs = [piece(c) for c in LINE_COLORS]
    ev, pieces = events(day, now_min)

    def put(im, minute, r, turn=None):
        deg = (minute % 720) * 0.5
        if turn is not None:
            im = im.rotate(-turn(deg), resample=Image.BICUBIC, expand=True)
        t = math.radians(deg)
        x, y = cx + r * math.sin(t), cy - r * math.cos(t)
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        layer.paste(im, (round(x - im.width / 2), round(y - im.height / 2)))
        frame.alpha_composite(layer)

    for start, c in pieces:
        put(pcs[c], start + PIECE / 2, RING_R, turn=lambda d: d)
    for i, m in ev:
        put(dot(MARK_D, WHITE), m, RING_R)
        put(labs[i], m, LABEL_R, turn=lambda d: d - 180 if 90 < d < 270 else d)
    return frame
