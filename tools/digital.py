"""The digital layer of Zoom Vakit (test): pictures and the Lua table `require_layout.dig`.

When it is on:
- the dial has no numbers (lines and dots stay);
- the hand opens into a capsule at the screen centre: the hand line itself splits
  softly into its outline (same 4 px) and joins again; inside, a black fade, strongest
  in the middle, and the time, which turns with the hand. Against the capsule the time
  has two layouts: one line along it, or two lines across it, whichever keeps it within
  45 degrees of upright (picked from where the hand will stop);
- the bottom edge fades deeper; in it, the time left to the next prayer time in its
  colour, and under it the name of that time. Both follow the screen's own round end:
  the same centre, so the gap to the edge is equal all along the text.
The band's screen is a pill: round at the top and bottom (radius W/2). The edge fade
follows that shape (stadium fade), in strips so only the edges are blended.
"""
import math
from PIL import Image, ImageDraw, ImageFont

SS = 4
WHITE = (255, 255, 255)
CAP_FLAT, CAP_TAPER, CAP_HALF, LINE = 40, 64, 23, 4     # capsule (px)
CAP_L = CAP_FLAT + 2 * CAP_TAPER
GAP = CAP_L / 2 - 2                                      # the hand stops where the outline takes over
TIME_SIZE = 26                                           # time in the capsule
LEFT_SIZE, NAME_SIZE = 25, 27                            # next time / time left, name
EDGE = 8                                                 # letters and digits keep this far from the round edge
NAME_GAP = 6                                             # between the name (dots of İ included) and the time above it
FADE_D, FADE_DEEP = 34, 70                               # edge fade depth, extra at the bottom when on
INSET = 1.5                                              # nothing, not even a cedilla, comes closer to the edge

def half(u):
    a = abs(u)
    if a <= CAP_FLAT / 2:
        return CAP_HALF
    t = min(1.0, (a - CAP_FLAT / 2) / CAP_TAPER)
    return CAP_HALF * (0.5 + 0.5 * math.cos(math.pi * t))

def capsule(color):
    """(outline, fill): two upright pictures, the hand runs along their long axis."""
    L = int(CAP_L + 12)
    w = int(2 * CAP_HALF + LINE + 8)
    cx, cy = w * SS / 2, L * SS / 2
    line = Image.new("L", (w * SS, L * SS), 0)
    d = ImageDraw.Draw(line)
    us = [i / 8 for i in range(-int(CAP_L * 4), int(CAP_L * 4) + 1)]
    for sgn in (1, -1):
        d.line([(cx + sgn * half(u) * SS, cy + u * SS) for u in us], fill=255, width=round(LINE * SS), joint="curve")
    fill = Image.new("L", (w * SS, L * SS), 0)
    fp = fill.load()
    for Y in range(L * SS):
        u = (Y - cy) / SS
        hw = half(u)
        if hw <= 0.5:
            continue
        for X in range(w * SS):
            v = (X - cx) / SS
            if abs(v) < hw:
                r = max(abs(v) / hw, abs(u) / (CAP_L / 2))
                fp[X, Y] = round(255 * max(0.0, 1 - r * r) ** 0.6)
    def tint(mask, rgb):
        im = Image.new("RGBA", (w, L), rgb + (0,))
        im.putalpha(mask.resize((w, L), Image.LANCZOS))
        return im
    return tint(line, color), tint(fill, (0, 0, 0))

def glyphs(font_path, size, color):
    """0-9 and ':' on equal cells (digits share one cell width, so the time never shifts)."""
    f = ImageFont.truetype(str(font_path), size * SS)
    chars = [str(i) for i in range(10)] + [":", "+"]           # 10 is ':', 11 is '+'
    cw = max(f.getlength(c) for c in chars[:10]) / SS - size * 0.04     # tight, like set text
    colw = f.getlength(":") / SS
    asc, desc = f.getmetrics()
    ch = (asc + desc) / SS
    cells = []
    for c in chars:
        w = colw if c == ":" else cw
        W_, H_ = math.ceil(w), math.ceil(ch)
        im = Image.new("L", (W_ * SS, H_ * SS), 0)
        ImageDraw.Draw(im).text((W_ * SS / 2, H_ * SS / 2), c, font=f, fill=255, anchor="mm")
        out = Image.new("RGBA", (W_, H_), color + (0,))
        out.putalpha(im.resize((W_, H_), Image.LANCZOS))
        cells.append(out)
    return cells

def edge_dist(x, y, W, H):
    r = W / 2
    cy = min(max(y, r), H - r)
    return r - math.hypot(x - W / 2, y - cy)

def fade_alpha(x, y, W, H, deep, top=False):
    dist = edge_dist(x + 0.5, y + 0.5, W, H)
    if dist <= 0:
        return 255
    depth = FADE_D
    if deep and y > H / 2:
        depth += FADE_DEEP * min(1.0, max(0.0, (y - (H - W / 2 - 30)) / 60))
    if top and y < H / 2:                     # the top clock: the same deeper fade, mirrored
        depth += FADE_DEEP * min(1.0, max(0.0, ((W / 2 + 30) - y) / 60))
    t = max(0.0, 1 - dist / depth)
    return round(255 * t * t * (3 - 2 * t))

def fade_strips(app, W, H, ext_places, top=False):
    """Stadium edge fade in strips: normal set and the deep-bottom set (bottom text on).
    top: the top is always deep too (the top clock)."""
    R = W // 2
    deep_top = H - R - 64                     # where the deeper bottom starts
    t = R + 64 if top else R                  # where the top strip ends
    tn = "pf_tt" if top else "pf_t"
    sx = "2" if top else ""
    sets = {
        "n": [(tn, 0, 0, W, t, False), ("pf_l" + sx, 0, t, FADE_D, H - R - t, False),
              ("pf_r" + sx, W - FADE_D, t, FADE_D, H - R - t, False), ("pf_b", 0, H - R, W, R, False)],
        "d": [(tn, 0, 0, W, t, False), ("pf_ld" + sx, 0, t, FADE_D, deep_top - t, True),
              ("pf_rd" + sx, W - FADE_D, t, FADE_D, deep_top - t, True), ("pf_bd", 0, deep_top, W, H - deep_top, True)],
    }
    made = set()
    out = {}
    for key, parts in sets.items():
        places = []
        for name, x0, y0, w, h, deep in parts:
            if name not in made:
                im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                im.putalpha(Image.frombytes("L", (w, h), bytes(fade_alpha(x0 + x, y0 + y, W, H, deep, top)
                                                               for y in range(h) for x in range(w))))
                im.save(app / f"{name}.png")
                made.add(name)
            places.append('{%d,%d,"%s"}' % (x0, y0, name))
        out[key] = places
    return out

def bend(img, W, H, base):
    """Bend a text picture along the screen's round bottom. base: the row of its baseline,
    which lands EDGE px inside the screen's edge everywhere."""
    tw = img.width
    cx, cy, rb = W / 2, H - W / 2, W / 2 - EDGE
    rm = rb - base / 2                        # letters keep their width at mid height
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    src, dst = img.load(), out.load()
    for yy in range(H // 2, H):
        for xx in range(W):
            dx, dy = xx + 0.5 - cx, yy + 0.5 - cy
            u = math.atan2(dx, dy) * rm + tw / 2 - 0.5
            v = math.hypot(dx, dy) - rb + base - 0.5
            if 0 <= u < tw - 1 and 0 <= v < img.height - 1:
                x0, y0 = int(u), int(v)
                fx, fy = u - x0, v - y0
                p = [src[x0, y0], src[x0 + 1, y0], src[x0, y0 + 1], src[x0 + 1, y0 + 1]]
                a = p[0][3] * (1 - fx) * (1 - fy) + p[1][3] * fx * (1 - fy) + p[2][3] * (1 - fx) * fy + p[3][3] * fx * fy
                dst[xx, yy] = p[0][:3] + (round(a),)
    return out

def arc_glyphs(font_path, size, color):
    """0-9, ':' and '+' for a curved time: equal even cells, each glyph's visible part centred
    in its cell. Returns (cells, visible widths, digit height)."""
    f = ImageFont.truetype(str(font_path), size * SS)
    chars = [str(i) for i in range(10)] + [":", "+"]
    boxes = [f.getbbox(c, anchor="ls") for c in chars]
    dh = max(b[3] for b in boxes[:10]) - min(b[1] for b in boxes[:10])
    mid = (max(b[3] for b in boxes[:10]) + min(b[1] for b in boxes[:10])) / 2
    side = lambda v: 2 * math.ceil(v / SS / 2 + 1)
    cw, ch = side(max(b[2] - b[0] for b in boxes)), side(dh)
    cells = []
    for i, (c, b) in enumerate(zip(chars, boxes)):
        im = Image.new("L", (cw * SS, ch * SS), 0)
        cy = mid if i < 10 else (b[1] + b[3]) / 2                 # ':' and '+' sit at mid height
        ImageDraw.Draw(im).text((cw * SS / 2 - (b[0] + b[2]) / 2, ch * SS / 2 - cy), c, font=f, fill=255, anchor="ls")
        out = Image.new("RGBA", (cw, ch), color + (0,))
        out.putalpha(im.resize((cw, ch), Image.LANCZOS))
        cells.append(out)
    return cells, [(b[2] - b[0]) / SS for b in boxes], dh / SS

def inside(im, W, H):
    px = im.load()
    for y in range(H):
        for x in range(W):
            if px[x, y][3] > 8 and edge_dist(x + 0.5, y + 0.5, W, H) < INSET:
                return False
    return True

TOP_SIZE = 34                                            # the real time at the top

def assets(app, zb, font_path, names, colors, name_color, hand_colors, top=False):
    """names: prayer names; colors: the distinct name colours; name_color[i]: index into colors.
    hand_colors: [(name, rgb or None for hollow)]. Returns the Lua lines."""
    W, H = zb.W, zb.H
    out = []
    # numberless dial
    nn = dict(zb.LIVE, numbers=False)
    places = []
    for n in range(12):
        im, (x, y) = zb.sector(n, nn)
        im.save(app / f"sn{n}.png")
        places.append("{%d,%d}" % (x, y))
    out.append("sectors={%s}" % ",".join(places))
    # hand with a gap where the capsule is, and the capsule, per hand colour
    for n, (_, rgb) in enumerate(hand_colors):
        hand = zb.hand_image(zb.LIVE, color=rgb or "hollow")
        a = hand.getchannel("A")
        L = hand.height
        ap = a.load()
        for y in range(L):
            if abs(y + 0.5 - L / 2) < GAP:
                for x in range(hand.width):
                    ap[x, y] = 0
        hand.putalpha(a)
        hand.save(app / f"hg{n}.png")
        line, fill = capsule(rgb or (255, 255, 255))
        line.save(app / f"co{n}.png")
    fill.save(app / "cf.png")
    out.append("cap={%d,%d}" % line.size)
    # the time in the capsule
    cells = glyphs(font_path, TIME_SIZE, (255, 255, 255))
    for i, im in enumerate(cells):
        im.save(app / f"td{i}.png")
    cw, ch, colw = cells[0].width, cells[0].height, cells[10].width
    total = 4 * cw + colw
    xs = [-total / 2, -total / 2 + cw, -total / 2 + 2 * cw, -total / 2 + 2 * cw + colw, -total / 2 + 3 * cw + colw]
    one = ["{%d,%d,%d,%d}" % (round(W / 2 + x), round(H / 2 - ch / 2), round(-x), round(ch / 2)) for x in xs]
    line_gap = TIME_SIZE * 1.15
    two = []
    for row, yc in ((0, -line_gap / 2), (1, line_gap / 2)):
        for col in (0, 1):
            x = -cw + col * cw
            y = yc - ch / 2
            two.append("{%d,%d,%d,%d}" % (round(W / 2 + x), round(H / 2 + y), round(-x), round(-y)))
    out.append("one={%s}, two={%s}, cell={%d,%d}, colon=%d" % (",".join(one), ",".join(two), cw, ch, colw))
    # names bent along the screen's own circle, their baselines EDGE px from its edge
    import vakit
    texts = [vakit.text_image(nm, NAME_SIZE, colors[name_color[i]], font_path) for i, nm in enumerate(names)]
    # rows above the baseline (without the cedilla), and the tallest name
    bases = [vakit.text_image(nm.replace("Ş", "S"), NAME_SIZE, WHITE, font_path).height - 1 for nm in names]
    places = []
    for i, t in enumerate(texts):
        b = bend(t, W, H, bases[i])
        assert inside(b, W, H), f"{names[i]} leaves the screen"
        box = b.getbbox()
        b.crop(box).save(app / f"bn{i}.png")
        places.append("{%d,%d}" % box[:2])
    out.append("names={%s}" % ",".join(places))
    def arc(name, widths, size, r, cell):
        return "%s={r=%.2f,gap=%.2f,w={%s},cw=%d,ch=%d}" % (name, r, size * 0.085, ",".join("%.2f" % w for w in widths), *cell)
    # the next time (or the time left) above, on the same centre
    for c, rgb in enumerate(colors):
        cells, widths, dh = arc_glyphs(font_path, LEFT_SIZE, rgb)
        for i, im in enumerate(cells):
            im.save(app / f"bd{c}_{i}.png")
    r = W / 2 - EDGE - max(bases) - NAME_GAP - dh / 2
    out.append(arc("left", widths, LEFT_SIZE, r, cells[0].size))
    print(f"bottom: names on radius {W / 2 - EDGE:.0f}, time on {r:.1f} (screen {W // 2})")
    out.append("name_color={%s}" % ",".join(str(c) for c in name_color))
    if top:
        # the real time at the top, white, on the circle of the round top, EDGE px from it
        cells, widths, dh = arc_glyphs(font_path, TOP_SIZE, WHITE)
        for i, im in enumerate(cells):
            im.save(app / f"tt{i}.png")
        out.append(arc("top", widths, TOP_SIZE, W / 2 - EDGE - dh / 2, cells[0].size))
    fades = fade_strips(app, W, H, None, top)
    out.append("fade_n={%s}, fade_d={%s}" % (",".join(fades["n"]), ",".join(fades["d"])))
    return "require_layout.dig = {%s}\n" % ", ".join(out)
