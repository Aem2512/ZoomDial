"""The digital layer of Zoom Vakit (test): pictures and the Lua table `require_layout.dig`.

When it is on:
- the dial has no numbers (lines and dots stay);
- the hand opens into a capsule at the screen centre: the hand line itself splits
  softly into its outline (same 4 px) and joins again; inside, a black fade, strongest
  in the middle, and the time, which turns with the hand. Against the capsule the time
  has two layouts: one line along it, or two lines across it, whichever keeps it within
  45 degrees of upright (picked from where the hand will stop);
- the bottom edge fades deeper; in it, the time left to the next prayer time in its
  colour, each digit leaning with the screen's round bottom, and under it the name of
  that time, bent along the curve, as low as it fits inside the screen.
The band's screen is a pill: round at the top and bottom (radius W/2). The edge fade
follows that shape (stadium fade), in strips so only the edges are blended.
"""
import math
from PIL import Image, ImageDraw, ImageFont

SS = 4
CAP_FLAT, CAP_TAPER, CAP_HALF, LINE = 40, 64, 23, 4     # capsule (px)
CAP_L = CAP_FLAT + 2 * CAP_TAPER
GAP = CAP_L / 2 - 2                                      # the hand stops where the outline takes over
TIME_SIZE = 26                                           # time in the capsule
LEFT_SIZE, NAME_SIZE = 22, 27                            # countdown, name
ARC_R = 140                                              # radius of the bottom text arcs
NAME_GAP = 32                                            # countdown above the name (centre to centre)
FADE_D, FADE_DEEP = 34, 70                               # edge fade depth, extra at the bottom when on
INSET = 3                                                # the name keeps this far inside the screen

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

def bend(img, W, H, r, y_mid):
    """Bend a text picture along an arc whose lowest point is at (W/2, y_mid), centre above."""
    tw, th = img.size
    cx, cy = W / 2, y_mid - r
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    src, dst = img.load(), out.load()
    for yy in range(H):
        for xx in range(W):
            dx, dy = xx + 0.5 - cx, yy + 0.5 - cy
            u = math.atan2(dx, dy) * r + tw / 2
            v = (math.hypot(dx, dy) - r) + th / 2
            if 0 <= u < tw - 1 and 0 <= v < th - 1:
                x0, y0 = int(u), int(v)
                fx, fy = u - x0, v - y0
                p = [src[x0, y0], src[x0 + 1, y0], src[x0, y0 + 1], src[x0 + 1, y0 + 1]]
                dst[xx, yy] = tuple(round(p[0][k] * (1 - fx) * (1 - fy) + p[1][k] * fx * (1 - fy)
                                          + p[2][k] * (1 - fx) * fy + p[3][k] * fx * fy) for k in range(4))
    return out

def inside(im, W, H):
    px = im.load()
    for y in range(H):
        for x in range(W):
            if px[x, y][3] > 8 and edge_dist(x + 0.5, y + 0.5, W, H) < INSET:
                return False
    return True

TOP_SIZE = 30                                            # the real time at the top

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
    # bent names, as low as they fit inside the screen (one height for all)
    import vakit
    texts = [vakit.text_image(nm, NAME_SIZE, colors[name_color[i]], font_path) for i, nm in enumerate(names)]
    y_mid = H - 12
    while y_mid > H - 120:
        if all(inside(bend(t, W, H, ARC_R, y_mid), W, H) for t in texts):
            break
        y_mid -= 1
    places = []
    for i, t in enumerate(texts):
        b = bend(t, W, H, ARC_R, y_mid)
        box = b.getbbox()
        b.crop(box).save(app / f"bn{i}.png")
        places.append("{%d,%d}" % box[:2])
    out.append("names={%s}" % ",".join(places))
    print(f"prayer names at the bottom: arc lowest point y={y_mid} (screen {H})")
    # the countdown above, each digit leaning with the curve (fixed slots)
    for c, rgb in enumerate(colors):
        for i, im in enumerate(glyphs(font_path, LEFT_SIZE, rgb)):
            im.save(app / f"bd{c}_{i}.png")
    bc = glyphs(font_path, LEFT_SIZE, (255, 255, 255))
    bw, bh, bcol = bc[0].width, bc[0].height, bc[10].width
    yl = y_mid - NAME_GAP
    cx, cy = W / 2, yl - ARC_R
    def slots(widths):
        """Centred slots along the arc: {x, y, angle (0.1 deg), width}."""
        pos, out_ = -sum(widths) / 2, []
        for w in widths:
            ang = (pos + w / 2) / ARC_R
            x, y = cx + ARC_R * math.sin(ang), cy + ARC_R * math.cos(ang)
            out_.append("{%d,%d,%d,%d}" % (round(x - w / 2), round(y - bh / 2), round(-math.degrees(ang) * 10), w))
            pos += w
        return ",".join(out_)
    # "17:46" (the next time) and "+01:24" (time left)
    out.append("left5={%s}, left6={%s}, left_h=%d" % (slots([bw, bw, bcol, bw, bw]),
                                                      slots([bw, bw, bw, bcol, bw, bw]), bh))
    out.append("name_color={%s}" % ",".join(str(c) for c in name_color))
    if top:
        # the real time at the top, white, each digit leaning with the round top,
        # as close to the edge as the whole "88:88" fits inside the screen
        cells = glyphs(font_path, TOP_SIZE, (255, 255, 255))
        for i, im in enumerate(cells):
            im.save(app / f"tt{i}.png")
        tw, th, tcol = cells[0].width, cells[0].height, cells[10].width
        widths = [tw, tw, tcol, tw, tw]
        def top_slots(y_mid):
            cx, cy = W / 2, y_mid + ARC_R
            pos, out_ = -sum(widths) / 2, []
            for w in widths:
                ang = (pos + w / 2) / ARC_R
                out_.append((cx + ARC_R * math.sin(ang), cy - ARC_R * math.cos(ang), ang, w))
                pos += w
            return out_
        def fits(y_mid):
            for x, y, ang, w in top_slots(y_mid):
                for dx, dy in ((-w / 2, -th / 2), (w / 2, -th / 2), (-w / 2, th / 2), (w / 2, th / 2)):
                    px = x + dx * math.cos(ang) - dy * math.sin(ang)
                    py = y + dx * math.sin(ang) + dy * math.cos(ang)
                    if edge_dist(px, py, W, H) < INSET:
                        return False
            return True
        y_top = 12
        while not fits(y_top):
            y_top += 1
        print(f"top clock: arc highest point y={y_top}")
        out.append("top={%s}, top_h=%d" % (",".join(
            "{%d,%d,%d,%d}" % (round(x - w / 2), round(y - th / 2), round(math.degrees(ang) * 10), w)
            for x, y, ang, w in top_slots(y_top)), th))
    fades = fade_strips(app, W, H, None, top)
    out.append("fade_n={%s}, fade_d={%s}" % (",".join(fades["n"]), ",".join(fades["d"])))
    return "require_layout.dig = {%s}\n" % ", ".join(out)
