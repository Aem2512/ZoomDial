"""Prayer times for Zoom Namaz: Türkiye Takvimi (turktakvim.com), Istanbul.

data/istanbul_turktakvim.csv is the takvim's own table (downloaded from
turktakvim.com "Diğer Vakitler"), one row per day. Nothing is calculated here:
the face looks up today's row.

Zoom Namaz (style "dial"), for the next hours:
- the name of each time, in its colour, just outside the dial at the exact time;
- the dial's own 10-minute dots, coloured by the span they fall in: the earlier
  time's colour, and red in every kerahat span (Güneş -> İşrak, Zeval -> Öğle,
  İsfirar -> Akşam, İştibak -> Yatsı). Dots in kuşluk and at night stay white.
  A kerahat starts on the dot at or before its time (early), a prayer span on
  the dot at or after its time (late): İsfirar 16:59 turns 16:50 red, Akşam
  17:44 starts at 17:50.
Zoom Vakit (style "ring") keeps the dial white: on an outer ring, a white dot at
each time and small dots between times in the same colours (red over kerahat).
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
# Spans (0-based from, to, colour, kerahat). Nothing for İşrak -> Zeval (kuşluk)
# or Yatsı -> İmsak (night): those dots stay white.
SPANS = [(0, 1, COLORS[0], False), (1, 2, COLORS[1], False), (2, 3, RED, True), (4, 5, RED, True),
         (5, 6, COLORS[5], False), (6, 7, COLORS[6], False), (7, 8, RED, True),
         (8, 9, COLORS[8], False), (9, 10, RED, True)]
DOT_COLORS = list(dict.fromkeys(c for _, _, c, _ in SPANS))
MARK_COLORS = list(dict.fromkeys(COLORS))

DOT_R = 417                         # the dial's dots (tools/build.py: MARK_OUT - HOUR_LINE[0] / 2)
DOT_D = 10                          # their size (tools/build.py: DOT)
LABEL_R = 477                       # centre line of the names
LABEL_SIZES = (19, 18, 17, 16, 15)  # the largest that never collides is used
LABEL_GAP = 9                      # px kept free between two names
BEHIND = 120                        # a passed time leaves the dial 2 h later (long off screen)
BOX = 2 * (LABEL_R + 52)            # the names' canvas, a bit wider than the dial

# Zoom Vakit (style "ring") instead keeps the dial white and puts everything on an
# outer ring: a white dot at each time and small dots between times.
RING_R = 455                        # just outside the hour lines (440)
MARK_D = 7                          # white dot at each time
SMALL_D = 4                         # the dots between times
STEP = 3                            # minutes between them
WHITE = (255, 255, 255)


def rows():
    with DATA.open(encoding="utf-8") as f:
        r = list(csv.reader(f))[1:]
    return [(datetime.date.fromisoformat(d[0]), [int(t[:2]) * 60 + int(t[3:]) for t in d[1:]]) for d in r]


# The dial font has no İ, Ş, Ğ: build them from I, S, G plus one dot of Ö,
# the cedilla of Ç and the breve of Ă, so the names keep the dial's look.
COMPOSE = {"İ": ("I", "Ö", "O"), "Ş": ("S", "Ç", "C"), "Ğ": ("G", "Ă", "A")}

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

def cover_dot(color, ss=4):
    """A coloured dial dot: a black rim one pixel wider hides the white dot's soft edge."""
    size = DOT_D + 4
    rim = Image.new("L", (size * ss, size * ss), 0)
    ImageDraw.Draw(rim).ellipse([ss, ss, (size - 1) * ss - 1, (size - 1) * ss - 1], fill=255)
    disk = Image.new("L", (size * ss, size * ss), 0)
    ImageDraw.Draw(disk).ellipse([2 * ss, 2 * ss, (size - 2) * ss - 1, (size - 2) * ss - 1], fill=255)
    rim, disk = rim.resize((size, size), Image.LANCZOS), disk.resize((size, size), Image.LANCZOS)
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    im.paste(Image.new("RGBA", im.size, (0, 0, 0, 255)), (0, 0), rim)
    im.paste(Image.new("RGBA", im.size, color + (255,)), (0, 0), disk)
    return im

def labels(font_path, size):
    return [text_image(n, size, COLORS[i], font_path) for i, n in enumerate(NAMES)]

def collides(labs, days):
    """Do two names ever touch? Neighbours along the ring, every day (names lie along it)."""
    for i in range(len(days) - 1):
        t = days[i][1] + [m + 1440 for m in days[i + 1][1][:1]]
        for a in range(len(t) - 1):
            gap = math.radians((t[a + 1] - t[a]) * 0.5) * LABEL_R
            j = (a + 1) % len(NAMES)
            if gap < (labs[a].width + labs[j].width) / 2 + LABEL_GAP:
                return True
    return False

def label_size(font_path, days):
    for size in LABEL_SIZES:
        if not collides(labels(font_path, size), days):
            return size
    raise SystemExit("prayer names collide even at the smallest size")

def plain_dot(d, color, ss=4):
    im = Image.new("L", ((d + 2) * ss, (d + 2) * ss), 0)
    ImageDraw.Draw(im).ellipse([ss, ss, (d + 1) * ss - 1, (d + 1) * ss - 1], fill=255)
    im = im.resize((d + 2, d + 2), Image.LANCZOS)
    out = Image.new("RGBA", im.size, color + (0,))
    out.putalpha(im)
    return out

def assets(app, font_path, style="dial"):
    """Pictures and the Lua table `require_vakit`. style "dial": Zoom Namaz, the dial's
    own dots coloured; "ring": Zoom Vakit, an outer ring of dots."""
    days = [r for r in rows() if r[0] <= datetime.date(2030, 12, 31)]   # as released
    size = label_size(font_path, days)
    print(f"prayer names: {size} px")
    labs = labels(font_path, size)
    for i, im in enumerate(labs):
        im.save(app / f"v{i}.png")
    if style == "ring":
        for i, c in enumerate(DOT_COLORS):
            dot = plain_dot(SMALL_D, c)
            dot.save(app / f"vd{i}.png")
        mark = plain_dot(MARK_D, WHITE)
        mark.save(app / "vm.png")
        # names white until their time enters, then in its colour; their dots too
        for i, n in enumerate(NAMES):
            text_image(n, size, WHITE, font_path).save(app / f"vw{i}.png")
        for i, c in enumerate(MARK_COLORS):
            plain_dot(MARK_D, c).save(app / f"vmc{i}.png")
        table = {d: t for d, t in days}
        pool = max(len(events(d, now, table, "ring")[1]) for d, _ in days for now in range(0, 1440, 20))
        extra = "mark={%d,%d}, mark_color={%s}, ring=%d, step=%d, pool=%d, " % (
            *mark.size, ",".join(str(MARK_COLORS.index(c)) for c in COLORS), RING_R, STEP, pool)
    else:
        for i, c in enumerate(DOT_COLORS):
            dot = cover_dot(c)
            dot.save(app / f"vd{i}.png")
        extra = "dot_r=%d, " % DOT_R
    data = "".join("%02d%02d" % divmod(m, 60) for _, t in days for m in t)
    first = days[0][0]
    return ("local require_vakit = {style=\"%s\", base={%d,%d,%d}, days=%d, n=%d, data=\"%s\", labels={%s}, "
            "dot={%d,%d}, %slabel_r=%d, box=%d, behind=%d, spans={%s}}\n"
            % (style, first.year, first.month, first.day, len(days), len(NAMES), data,
               ",".join("{%d,%d}" % im.size for im in labs), *dot.size, extra,
               LABEL_R, BOX, BEHIND,
               ",".join("{%d,%d,%d,%d}" % (a + 1, b + 1, DOT_COLORS.index(c), k) for a, b, c, k in SPANS)))

def dot_minutes():
    """The 60 dial dots as minutes of the 12-hour turn: :10 to :50 of every hour."""
    return [h * 60 + m for h in range(12) for m in (10, 20, 30, 40, 50)]

def color_at(t, spans):
    """Colour index of the dial dot at minute t, or None (white). Kerahat wins."""
    hit = None
    for s, e, c, kerahat in spans:
        if kerahat and s - s % 10 <= t < e:
            return c
        if not kerahat and s + (-s) % 10 <= t < e and hit is None:
            hit = c
    return hit

def events(day, now_min, table=None, style="dial"):
    """What the face shows at now_min (minutes from today's midnight): same rules as src/main.lua.
    Returns [(name index, minute)] and, for "dial", {dial dot minute of the turn: colour index},
    for "ring", [(minute, colour index)] of the small dots between times."""
    table = table or {d: t for d, t in rows()}
    ev, spans = {}, []
    lo, hi = now_min - BEHIND, now_min + 720 - BEHIND
    for k in (-1, 0, 1):
        t = table.get(day + datetime.timedelta(days=k))
        if not t:
            continue
        for i, m in enumerate(t):
            m += k * 1440
            if lo <= m < hi:
                ev[i] = m
        spans += [(k * 1440 + t[a], k * 1440 + t[b], DOT_COLORS.index(c), kerahat) for a, b, c, kerahat in SPANS]
    if style == "ring":
        dots = []
        for s, e, c, _ in spans:
            m = s + STEP
            while m < e - STEP / 2:
                if lo <= m < hi:
                    dots.append((m, c))
                m += STEP
        return sorted(ev.items()), dots
    dots = {}
    for m12 in dot_minutes():
        t = lo + (m12 - lo) % 720
        c = color_at(t, spans)
        if c is not None:
            dots[m12] = c
    return sorted(ev.items()), dots

def overlay(frame, hand_deg, camera_r, day, now_min, font_path, style="dial"):
    """Draw the prayer layer onto a screen frame (for the preview), as the Lua face places it."""
    W, H = frame.size
    a = math.radians(hand_deg)
    cx, cy = W / 2 - camera_r * math.sin(a), H / 2 + camera_r * math.cos(a)
    labs = labels(font_path, label_size(font_path, rows()))
    ev, dots = events(day, now_min, style=style)

    def put(im, minute, r, turn=None):
        deg = (minute % 720) * 0.5
        if turn is not None:
            im = im.rotate(-turn(deg), resample=Image.BICUBIC, expand=True)
        t = math.radians(deg)
        x, y = cx + r * math.sin(t), cy - r * math.cos(t)
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        layer.paste(im, (round(x - im.width / 2), round(y - im.height / 2)))
        frame.alpha_composite(layer)

    if style == "ring":
        small = [plain_dot(SMALL_D, c) for c in DOT_COLORS]
        for m, c in dots:
            put(small[c], m, RING_R)
        size = label_size(font_path, rows())
        for i, m in ev:
            entered = m <= now_min
            put(plain_dot(MARK_D, COLORS[i] if entered else WHITE), m, RING_R)
            if not entered:
                labs[i] = text_image(NAMES[i], size, WHITE, font_path)
    else:
        covers = [cover_dot(c) for c in DOT_COLORS]
        for m12, c in dots.items():
            put(covers[c], m12, DOT_R)
    for i, m in ev:
        put(labs[i], m, LABEL_R, turn=lambda d: d - 180 if 90 < d < 270 else d)
    return frame
