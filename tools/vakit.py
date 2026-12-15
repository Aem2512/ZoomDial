"""Prayer times for Zoom Namaz: Türkiye Takvimi (turktakvim.com), Istanbul.

data/istanbul_turktakvim.csv is the takvim's own table (downloaded from
turktakvim.com "Diğer Vakitler"), one row per day. Nothing is calculated here:
the face looks up today's row.

On the dial an outer ring carries, for the next hours:
- a dot and the name at each time, each time in its own colour,
- dotted amber arcs over the two kerahat spans: Güneş -> İşrak, İsfirar -> Akşam.
src/main.lua places them; this file draws the pictures and the Lua table.
"""
import csv, datetime, math
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/istanbul_turktakvim.csv"

NAMES = ["İMSAK", "SABAH", "GÜNEŞ", "İŞRAK", "ÖĞLE", "İKİNDİ", "İSFİRAR", "AKŞAM", "YATSI"]
KERAHAT = [(2, 3), (6, 7)]          # Güneş -> İşrak, İsfirar -> Akşam (0-based)
# Each time has its own colour, for its dot and its name: night blues, the sun,
# day greens, dusk rose and violet. İşrak and İsfirar, the kerahat borders, are amber.
COLORS = [
    (122, 134, 255),   # İmsak   periwinkle
    (92, 190, 255),    # Sabah   sky
    (255, 214, 72),    # Güneş   sun
    (255, 176, 32),    # İşrak   amber (end of the morning kerahat)
    (110, 220, 160),   # Öğle    green
    (64, 200, 200),    # İkindi  teal
    (255, 176, 32),    # İsfirar amber (start of the evening kerahat)
    (255, 100, 120),   # Akşam   rose
    (180, 124, 255),   # Yatsı   violet
]

RING_R = 455                        # dots on the ring, just outside the hour lines (440)
LABEL_R = 477                       # centre line of the names
LABEL_SIZE = 15
MARK_D = 7                          # white dot at each time
KDOT_D = 4                          # amber dots of a kerahat span
STEP = 3                            # minutes between amber dots
BEHIND = 120                        # a passed time leaves the ring 2 h later (long off screen)
WHITE = (255, 255, 255)
AMBER = (255, 176, 32)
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

def assets(app, font_path):
    """Pictures for the ring and the Lua table `require_vakit`."""
    days = rows()
    labs = labels(font_path)
    for i, im in enumerate(labs):
        im.save(app / f"v{i}.png")
    for i, c in enumerate(COLORS):
        mark = dot(MARK_D, c)
        mark.save(app / f"vm{i}.png")
    kdot = dot(KDOT_D, AMBER)
    kdot.save(app / "vk.png")
    # dots one 12-hour window can need: each span shows at most once in it
    pool = sum(max(math.ceil((t[b] - t[a]) / STEP) for _, t in days) for a, b in KERAHAT)
    data = "".join("%02d%02d" % divmod(m, 60) for _, t in days for m in t)
    first = days[0][0]
    return ("local require_vakit = {base={%d,%d,%d}, days=%d, data=\"%s\", labels={%s}, mark={%d,%d}, kdot={%d,%d}, "
            "ring=%d, label_r=%d, box=%d, step=%d, behind=%d, pool=%d, kerahat={%s}}\n"
            % (first.year, first.month, first.day, len(days), data,
               ",".join("{%d,%d}" % im.size for im in labs), *mark.size, *kdot.size,
               RING_R, LABEL_R, BOX, STEP, BEHIND, pool,
               ",".join("{%d,%d}" % (a + 1, b + 1) for a, b in KERAHAT)))

def events(day, now_min):
    """What the ring shows at now_min (minutes from today's midnight): same rules as src/main.lua.
    Returns [(name index, minute)], [kerahat dot minutes]."""
    table = {d: t for d, t in rows()}
    ev, dots = {}, []
    lo, hi = now_min - BEHIND, now_min + 720 - BEHIND
    for k in (-1, 0, 1):
        t = table.get(day + datetime.timedelta(days=k))
        if not t:
            continue
        for i, m in enumerate(t):
            m += k * 1440
            if lo <= m < hi:
                ev[i] = m
        for a, b in KERAHAT:
            s, e = k * 1440 + t[a], k * 1440 + t[b]
            m = s + STEP
            while m < e - STEP / 2:
                if lo <= m < hi:
                    dots.append(m)
                m += STEP
    return sorted(ev.items()), dots

def overlay(frame, hand_deg, camera_r, day, now_min, font_path):
    """Draw the ring onto a screen frame (for the preview), as the Lua face places it."""
    W, H = frame.size
    a = math.radians(hand_deg)
    cx, cy = W / 2 - camera_r * math.sin(a), H / 2 + camera_r * math.cos(a)
    labs = labels(font_path)
    kdot = dot(KDOT_D, AMBER)
    ev, dots = events(day, now_min)

    def put(im, minute, r, rotate=False):
        deg = (minute % 720) * 0.5
        if rotate:
            rot = deg - 180 if 90 < deg < 270 else deg
            im = im.rotate(-rot, resample=Image.BICUBIC, expand=True)
        t = math.radians(deg)
        x, y = cx + r * math.sin(t), cy - r * math.cos(t)
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        layer.paste(im, (round(x - im.width / 2), round(y - im.height / 2)))
        frame.alpha_composite(layer)

    for m in dots:
        put(kdot, m, RING_R)
    for i, m in ev:
        put(dot(MARK_D, COLORS[i]), m, RING_R)
        put(labs[i], m, LABEL_R, rotate=True)
    return frame
