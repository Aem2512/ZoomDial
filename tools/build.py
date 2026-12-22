#!/usr/bin/env python3
"""Draw the images, write the EasyFace project and optionally compile it.

Project layout and metadata patch follow ljbatwh/number-park-watchface and
sf-yuzifu/Monika (GPL-3.0). This project is GPL-3.0 too.
"""
import argparse, math, shutil, struct, subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
NAME, TITLE = "zoomdial", "Zoom Dial"
FACE_ID = "167612120004"          # new id, apart from the old builds
W, H = 212, 520
SS = 4                            # supersampling for smooth edges

# Dial geometry (px). The camera sits CAMERA_R from the dial centre, on the hand.
DIAL = 900
C = DIAL // 2
CAMERA_R = 398
MARK_OUT = 440                    # outer end of every mark
NUMBER_R = 350                    # centre of the hour numbers
NUMBER_SIZE = 62
HOUR_LINE = (46, 11)              # length, width of the round-ended hour line
DOT = 10                          # diameter of the dots every 10 minutes
RING = 2                          # outline width of the hollow AOD shapes
HAND_LEN = math.ceil(math.hypot(W, H)) + 8                     # edge to edge at any angle
HAND_W = 4
# Triple tap on the face steps through these hand colours (src/main.lua saves the pick).
# None is the hollow hand: a white outline, a bit wider so the gap shows.
HAND_COLORS = [
    ("red", (242, 72, 61)), ("orange", (255, 138, 61)), ("teal", (0, 184, 170)),
    ("blue", (66, 133, 244)), ("purple", (167, 112, 255)), ("mint", (88, 224, 166)),
    ("grey", (105, 105, 105)), ("hollow", None),
]
HAND_DEFAULT = 1                  # orange
# The digital Zoom Vakit's hand colours (one tap steps through them): orange #FF8D28 (default), iOS red,
# neon deep purple, lacivert, neon teal, iOS neon green, Apple Watch yellow, white, grey.
HAND_COLORS_DIG = [
    ("orange", (255, 141, 40)), ("red", (255, 69, 58)), ("purple", (150, 70, 255)),
    ("lacivert", (70, 92, 255)), ("teal", (0, 228, 200)), ("green", (52, 215, 89)),
    ("yellow", (255, 230, 32)), ("white", (255, 255, 255)), ("grey", (142, 142, 147)),
]
# Zoom Vakit speed tests (tools/repack.py packs ZoomVakitTest-<name>.bin)
# Zoom Vakit as released: the V3.1 look (dots about every 6 minutes, evenly spaced),
# .rle pictures, edge fade. One face per range of the takvim table; all share one id,
# so the next file installs over the last. (name, first day, last day, band title)
import datetime as _dt
VAKIT = dict(names=True, step=6, chunk=0)
FINALS = [
    ("ZoomVakit_Istanbul_2026-12_to_2033-12", _dt.date(2026, 12, 1), _dt.date(2033, 12, 31), "Zoom Vakit 2033"),
    ("ZoomVakit_Istanbul_2034-01_to_2040-12", _dt.date(2034, 1, 1), _dt.date(2040, 12, 31), "Zoom Vakit 2040"),
]
HOLLOW_HAND = (6, 1.5)            # width, outline (px)

LIVE = dict(color=(255, 255, 255), hollow=False, hand=(255, 138, 61), hand_w=HAND_W)
# The AOD: the dial resting on the full hour, hollow, no hand (packed by tools/repack.py).
AOD = dict(color=(190, 190, 190), hollow=True, hand=None)       # no hand on the AOD

def font(size):
    return ImageFont.truetype(str(ROOT / "tools/font.woff"), size)

def number(text, color="white"):
    f = font(NUMBER_SIZE * SS)
    box = f.getbbox(text)
    im = Image.new("RGBA", (box[2] - box[0] + 8, box[3] - box[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - box[0], 4 - box[1]), text, font=f, fill=color)
    return im.resize((round(im.width / SS), round(im.height / SS)), Image.LANCZOS)

def mark(width, length, color, deg=0, ring=0):
    """A round-capped line (a dot when length == width); ring > 0 makes it hollow. Used by test 1."""
    pad = 2 * SS
    w, h = width * SS, length * SS
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), color + (0,))
    ImageDraw.Draw(im).rounded_rectangle(
        [pad, pad, pad + w - 1, pad + h - 1], radius=w // 2, fill=None if ring else color + (255,),
        outline=color + (255,) if ring else None, width=ring * SS)
    if deg:
        im = im.rotate(-deg, Image.BICUBIC, expand=True)
    im = im.crop(im.getbbox())
    return im.resize((max(1, round(im.width / SS)), max(1, round(im.height / SS))), Image.LANCZOS)

def bar(draw, cx, cy, deg, r0, r1, width, color, s):
    """A flat-ended radial bar from radius r0 to r1 around (cx, cy), in supersampled px."""
    a = math.radians(deg)
    ux, uy = math.sin(a), -math.cos(a)
    px, py = -uy * width / 2, ux * width / 2
    pts = [(cx + ux * r + sx * px, cy + uy * r + sx * py) for r, sx in ((r0, 1), (r1, 1), (r1, -1), (r0, -1))]
    draw.polygon([(x * s, y * s) for x, y in pts], fill=color + (255,))

def pill(draw, deg, r0, r1, radius, value):
    """A radial line with fully round ends (a dot when r0 == r1), on the supersampled dial mask."""
    a = math.radians(deg)
    p = [((C + r * math.sin(a)) * SS, (C - r * math.cos(a)) * SS) for r in (r0, r1)]
    rr = radius * SS
    if p[0] != p[1]:
        draw.line(p, fill=value, width=round(2 * rr))
    for x, y in p:
        draw.ellipse([x - rr, y - rr, x + rr, y + rr], fill=value)

def sector(n, style):
    """Hour n (0 = 12): its number, its hour line and the five dots after it, cropped from the dial."""
    mask = Image.new("L", (DIAL * SS, DIAL * SS), 0)
    d = ImageDraw.Draw(mask)
    length, width = HOUR_LINE
    shapes = [(n * 30, MARK_OUT - length + width / 2, MARK_OUT - width / 2, width / 2)]
    mid = MARK_OUT - length / 2
    shapes += [(n * 30 + k * 5, mid, mid, DOT / 2) for k in range(1, 6)]
    for deg, r0, r1, radius in shapes:
        pill(d, deg, r0, r1, radius, 255)
        if style["hollow"]:
            pill(d, deg, r0, r1, radius - RING, 0)
    a = math.radians(n * 30)
    f = font(NUMBER_SIZE * SS)
    text = str(n or 12) if style.get("numbers", True) else ""
    b = d.textbbox((0, 0), text, font=f)
    xy = ((C + NUMBER_R * math.sin(a)) * SS - (b[0] + b[2]) / 2, (C - NUMBER_R * math.cos(a)) * SS - (b[1] + b[3]) / 2)
    if style["hollow"]:
        glyph = Image.new("L", mask.size, 0)
        ImageDraw.Draw(glyph).text(xy, text, font=f, fill=255)
        ring = Image.new("L", mask.size, 0)
        ImageDraw.Draw(ring).text(xy, text, font=f, fill=255, stroke_width=RING * SS, stroke_fill=255)
        mask = ImageChops.lighter(mask, ImageChops.subtract(ring, glyph))
    else:
        d.text(xy, text, font=f, fill=255)
    im = Image.new("RGBA", mask.size, style["color"] + (0,))
    im.putalpha(mask)
    im = im.resize((DIAL, DIAL), Image.LANCZOS)
    box = im.getbbox()
    return im.crop(box), box[:2]

def hand_image(style, length=HAND_LEN, color=None):
    """The hand as an upright picture; the Lua face rotates it around its centre.
    color: an RGB tuple, None for the style's own colour, or "hollow"."""
    box_w = style["hand_w"] + 4
    im = Image.new("RGBA", (box_w * SS, length * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if color == "hollow":
        w, ring = HOLLOW_HAND
        x0 = round((box_w - w) * SS / 2)
        r = round(ring * SS)
        d.rectangle([x0, 0, x0 + w * SS - 1, length * SS - 1], fill=(255, 255, 255, 255))
        d.rectangle([x0 + r, r, x0 + w * SS - 1 - r, length * SS - 1 - r], fill=(0, 0, 0, 0))
    else:
        x0 = (box_w - style["hand_w"]) * SS // 2
        d.rectangle([x0, 0, x0 + style["hand_w"] * SS - 1, length * SS - 1], fill=(color or style["hand"]) + (255,))
    return im.resize((box_w, length), Image.LANCZOS)

_sectors = {}
def sectors(style):
    key = id(style)
    if key not in _sectors:
        _sectors[key] = [sector(n, style) for n in range(12)]
    return _sectors[key]

def view(deg, style):
    """What the screen shows with the hand at deg (clockwise from 12): same maths as src/main.lua."""
    frame = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    a = math.radians(deg)
    ox = round(W / 2 - C - CAMERA_R * math.sin(a))
    oy = round(H / 2 - C + CAMERA_R * math.cos(a))
    for im, (x, y) in sectors(style):
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        layer.paste(im, (ox + x, oy + y))
        frame.alpha_composite(layer)
    if not style["hand"]:
        return frame
    big = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    bar(ImageDraw.Draw(big), W / 2, H / 2, deg, -HAND_LEN / 2, HAND_LEN / 2, style["hand_w"], style["hand"], SS)
    frame.alpha_composite(big.resize((W, H), Image.LANCZOS))
    return frame

def aod_view(hour):
    return view((hour % 12) * 30, AOD).convert("RGB")

def assets(app, palette=None):
    palette = palette or HAND_COLORS
    places = []
    for n, (im, (x, y)) in enumerate(sectors(LIVE)):
        im.save(app / f"s{n}.png")
        places.append(f"{{{x},{y}}}")
    for n, (_, rgb) in enumerate(palette):
        hand = hand_image(LIVE, color=rgb or "hollow")
        hand.save(app / f"hand{n}.png")
    return ("local require_layout = {dial=%d, camera=%d, hand={%d,%d}, hands=%d, hand_default=%d, sectors={%s}}\n"
            % (DIAL, CAMERA_R, hand.width, hand.height, len(palette), HAND_DEFAULT, ",".join(places)))

def label(text, size, color=(255, 255, 255), box=None):
    f = font(size)
    b = f.getbbox(text)
    w, h = box or (b[2] - b[0] + 4, b[3] - b[1] + 4)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    ImageDraw.Draw(im).text(((w - b[2] - b[0]) / 2, (h - b[3] - b[1]) / 2), text, font=f, fill=color)
    return im

def diag_aod(name, with_list):
    """Test AOD screen: a still label, hour:minute digits, and (B only) a picture picked by the hour.
    Answers: does the AOD get the real time under a Lua face, and does the hour picture list
    (Shape 31) stop the whole AOD screen there?"""
    def make(out):
        images = out / "AOD/images"
        images.mkdir(parents=True)
        (out / "AOD/output").mkdir()
        face = ET.Element("FaceProject", DeviceType="466")
        screen = ET.SubElement(face, "Screen", Title=TITLE + " AOD", Bitmap="preview.png")
        preview = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        def add(shape, wname, x, y, im, **extra):
            ET.SubElement(screen, "Widget", Shape=shape, Name=wname, X=str(x), Y=str(y), Width=str(im.width),
                          Height=str(im.height), Alpha="255", Visible_Src="0", **extra)
            preview.paste(im, (x, y))
        word = label(name, 30)
        word.save(images / "word.png")
        add("30", "word", (W - word.width) // 2, 120, word, Bitmap="word.png")
        digits = [label(str(i), 56, box=(36, 60)) for i in range(10)]
        for i, im in enumerate(digits):
            im.save(images / f"d{i}.png")
        pair = Image.new("RGBA", (72, 60), (0, 0, 0, 255))
        pair.paste(digits[1], (0, 0)); pair.paste(digits[0], (36, 0))
        listing = "|".join([f"d{i}.png" for i in range(10)] + ["d0.png"])
        for wname, src, x in (("hour", "0811", 25), ("minute", "1011", 115)):
            add("32", wname, x, 220, pair, Digits="2", Alignment="1", Spacing="0", Blanking="0",
                Value_Src=src, BitmapList=listing)
        if with_list:
            for h in range(24):
                label(f"H{h}", 30, box=(90, 44)).save(images / f"h{h}.png")
            add("31", "hourpic", (W - 90) // 2, 330, label("H10", 30, box=(90, 44)), Index_Src="0811",
                DefaultIndex="10", BitmapList="|".join(f"({h}):h{h}.png" for h in range(24)))
        preview = preview.convert("RGB")
        preview.save(images / "preview.png")
        preview.save(out / "AOD/preview.png")
        ET.ElementTree(face).write(out / "AOD/AOD.fprj", encoding="utf-16", xml_declaration=True)
    return make

# Edge fade (test faces): black at the screen edges, clear inside, over everything.
# Four strips instead of one full-screen picture, so the band only blends the edges.
FADE_X, FADE_Y = 34, 64           # fade depth at the sides and at the top/bottom (px)

def fade_frame():
    """The four fade strips as one screen picture (for previews)."""
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    def alpha(x, y):
        ax = max(0.0, 1 - min(x + 0.5, W - x - 0.5) / FADE_X)
        ay = max(0.0, 1 - min(y + 0.5, H - y - 0.5) / FADE_Y)
        ax, ay = ax * ax * (3 - 2 * ax), ay * ay * (3 - 2 * ay)
        return round(255 * (1 - (1 - ax) * (1 - ay)))
    out.putalpha(Image.frombytes("L", (W, H), bytes(alpha(x, y) for y in range(H) for x in range(W))))
    return out

def fade_strips(app):
    """fade_t/b/l/r pictures and their places, as one vignette cut in four."""
    def alpha(x, y):
        ax = max(0.0, 1 - min(x + 0.5, W - x - 0.5) / FADE_X)
        ay = max(0.0, 1 - min(y + 0.5, H - y - 0.5) / FADE_Y)
        ax, ay = ax * ax * (3 - 2 * ax), ay * ay * (3 - 2 * ay)     # smooth
        return round(255 * (1 - (1 - ax) * (1 - ay)))
    parts = [("fade_t", 0, 0, W, FADE_Y), ("fade_b", 0, H - FADE_Y, W, FADE_Y),
             ("fade_l", 0, FADE_Y, FADE_X, H - 2 * FADE_Y), ("fade_r", W - FADE_X, FADE_Y, FADE_X, H - 2 * FADE_Y)]
    places = []
    for name, x0, y0, w, h in parts:
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        im.putalpha(Image.frombytes("L", (w, h), bytes(alpha(x0 + x, y0 + y) for y in range(h) for x in range(w))))
        im.save(app / f"{name}.png")
        places.append('{%d,%d,"%s"}' % (x0, y0, name))
    return "require_layout.fade = {%s}\n" % ",".join(places)

def project(out, aod=None, vakit_style=None, save="zoomdial_hand", test=False, ext=".png", ring2=None,
            fade=False, digital=False, top=False):
    """ring2: options for tools/vakit2.py (the test look), e.g. dict(names=True, step=3, chunk=0)."""
    """vakit_style: None (Zoom Dial), "dial" (Zoom Namaz) or "ring" (Zoom Vakit)."""
    # official Lua layout (app/lua/main.lua, packed as lua/main.lua), as used by
    # AIR-pixel/miband11-watchface-maker, whose Lua faces keep a working AOD
    app = out / "app/lua"
    app.mkdir(parents=True)
    (out / "images").mkdir()
    (out / "output").mkdir()
    table = assets(app, HAND_COLORS_DIG if digital else None)
    # each face keeps its own hand colour
    table += 'require_layout.save = "%s"\n' % save
    if test:
        table += "require_layout.test = true\n"         # the tap clock
    if fade:
        table += fade_strips(app)
    if ext != ".png":
        table += 'require_layout.ext = "%s"\n' % ext
    if vakit_style:
        import vakit
        table += "require_layout.hand_default = 0\n"     # the prayer faces start with their first colour
        if ring2 is not None:
            import vakit2
            table += vakit2.assets(app, ROOT / "tools/font.woff", **ring2)
            if digital:
                import digital as dg
                cols = list(dict.fromkeys(vakit2.COLORS))
                table += dg.assets(app, __import__(__name__), ROOT / "tools/font.woff", vakit.NAMES, cols,
                                   [cols.index(c) for c in vakit2.COLORS], HAND_COLORS_DIG, top=top)
        else:
            table += vakit.assets(app, ROOT / "tools/font.woff", vakit_style)
    (app / "main.lua").write_text(table + (ROOT / "src/main.lua").read_text(encoding="utf-8"), encoding="utf-8")
    if vakit_style:
        # 15 Dec 2026, 17:10: the ikindi kerahat (İsfirar 16:59 -> Akşam 17:44) under the red hand
        import datetime, vakit, vakit2
        red = dict(LIVE, hand=(HAND_COLORS_DIG if digital else HAND_COLORS)[0][1])
        frame = view(5 * 30 + 10 * 0.5, red)
        if ring2 is not None:
            frame = vakit2.overlay(frame, 5 * 30 + 10 * 0.5, CAMERA_R, datetime.date(2026, 12, 15),
                                   17 * 60 + 10, ROOT / "tools/font.woff", ring2.get("step", 6))
        else:
            frame = vakit.overlay(frame, 5 * 30 + 10 * 0.5, CAMERA_R, datetime.date(2026, 12, 15),
                                  17 * 60 + 10, ROOT / "tools/font.woff", vakit_style)
        if fade:
            frame.alpha_composite(fade_frame())
        preview = frame.convert("RGB")
    else:
        preview = view(10 * 30 + 10 * 0.5, LIVE).convert("RGB")      # 10:10
    preview.save(out / "preview.png")
    preview.save(out / "images/preview.png")
    face = ET.Element("FaceProject", DeviceType="466")
    screen = ET.SubElement(face, "Screen", Title=TITLE, Bitmap="preview.png")
    ET.SubElement(screen, "Widget", Shape="34", Name="app_lua%2Fmain.lua",
                  X="0", Y="0", Width=str(W), Height=str(H), Alpha="0", Visible_Src="0")
    fprj = out / f"{NAME}.fprj"
    ET.ElementTree(face).write(fprj, encoding="utf-16", xml_declaration=True)
    if aod:
        aod(out)
    if ext == ".rle":
        import rle
        rle.convert_dir(app)                             # same pictures, no PNG decoding
    return fprj

def compile_face(fprj, out, compiler, runner, face_id, version, dest):
    staging = out / "compiled"
    staging.mkdir()
    face = staging / f"{NAME}.face"
    cmd = ([runner] if runner else []) + [str(compiler.resolve()), "-b", str(fprj), str(staging), face.name, "252661004"]
    subprocess.run(cmd, check=True)
    data = bytearray(face.read_bytes())
    if data[:4] != b"\x5a\xa5\x34\x12":
        raise SystemExit("unexpected package header")
    faces = struct.unpack_from("<H", data, 0x1C)[0]
    print(f"::notice::{dest}: {len(data)} bytes, face records {faces}")
    data[40:58] = face_id.encode().ljust(18, b"\0")
    struct.pack_into("<I", data, 4, version)
    (ROOT / "dist").mkdir(exist_ok=True)
    (ROOT / "dist" / dest).write_bytes(data)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", type=Path, help="EasyFace Compiler.exe")
    ap.add_argument("--runner", default="", help="e.g. mono, on Linux")
    ap.add_argument("--version", type=int, default=1)
    args = ap.parse_args()
    shutil.rmtree(ROOT / "build", ignore_errors=True)
    builds = [(ROOT / "build/face", None, FACE_ID, "ZoomDial.bin")]
    # the prayer faces, packed by tools/repack.py: Zoom Namaz colours the dial's own dots,
    # Zoom Vakit has an outer ring of dots
    project(ROOT / "build/namaz", vakit_style="dial", save="zoomnamaz_hand")
    # Zoom Vakit with PNG pictures, the first range: for the face chamber and the README
    project(ROOT / "build/vakit", vakit_style="ring", save="zoomvakit_hand", fade=True,
            ring2=dict(VAKIT, start=FINALS[0][1], end=FINALS[0][2]))
    # Zoom Vakit Digital: the digital layer on Zoom Vakit, one face per range (own id);
    # a PNG copy of the first range for the face chamber
    project(ROOT / "build/testdigpng", vakit_style="ring", save="zvdigital_hand", digital=True,
            ring2=dict(VAKIT, start=FINALS[0][1], end=FINALS[0][2]))
    for k, (name, start, end, _title) in enumerate(FINALS):
        project(ROOT / f"build/digital{k + 1}", vakit_style="ring", save="zvdigital_hand", ext=".rle",
                digital=True, ring2=dict(VAKIT, start=start, end=end))
        # Zoom Vakit Clock: the same, plus the real time curved along the top
        project(ROOT / f"build/clock{k + 1}", vakit_style="ring", save="zvclock_hand", ext=".rle",
                digital=True, top=True, ring2=dict(VAKIT, start=start, end=end))
    for k, (name, start, end, _title) in enumerate(FINALS):
        project(ROOT / f"build/final{k + 1}", vakit_style="ring", save="zoomvakit_hand", ext=".rle",
                fade=True, ring2=dict(VAKIT, start=start, end=end))
    for out, aod, face_id, dest in builds:
        fprj = project(out, aod)
        print(fprj)
        if args.compiler:
            compile_face(fprj, out, args.compiler, args.runner, face_id, args.version, dest)

if __name__ == "__main__":
    main()
