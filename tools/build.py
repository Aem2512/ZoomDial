#!/usr/bin/env python3
"""Draw the images, write the EasyFace project and optionally compile it.

Project layout and metadata patch follow ljbatwh/number-park-watchface and
sf-yuzifu/Monika (GPL-3.0). This project is GPL-3.0 too.
"""
import argparse, hashlib, importlib.util, math, shutil, struct, subprocess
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

LIVE = dict(color=(255, 255, 255), hollow=False, hand=(255, 138, 61), hand_w=HAND_W)
AOD = dict(color=(190, 190, 190), hollow=True, hand=None)       # no hand on the AOD
AOD_TILE = (106, 52)              # the AOD is cut into small picture lists, about AodTest's size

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
    text = str(n or 12)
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

def hand_image(style, length=HAND_LEN):
    """The hand as an upright picture; the Lua face rotates it around its centre."""
    box_w = style["hand_w"] + 4
    im = Image.new("RGBA", (box_w * SS, length * SS), (0, 0, 0, 0))
    x0 = (box_w - style["hand_w"]) * SS // 2
    ImageDraw.Draw(im).rectangle([x0, 0, x0 + style["hand_w"] * SS - 1, length * SS - 1], fill=style["hand"] + (255,))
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

def aod_project(out):
    images = out / "AOD/images"
    images.mkdir(parents=True)
    (out / "AOD/output").mkdir()
    frames = [view(h * 30, AOD) for h in range(12)]
    face = ET.Element("FaceProject", DeviceType="466")
    screen = ET.SubElement(face, "Screen", Title=TITLE + " AOD", Bitmap="preview.png")
    tw, th = AOD_TILE
    for t, (left, top) in enumerate((x, y) for y in range(0, H, th) for x in range(0, W, tw)):
        box = (left, top, min(W, left + tw), min(H, top + th))
        cuts = [frame.crop(box) for frame in frames]
        if all(c.convert("L").getbbox() is None for c in cuts):
            continue                      # nothing here at any hour
        names, seen = [], {}
        for cut in cuts:
            key = hashlib.sha1(cut.tobytes()).hexdigest()
            if key not in seen:
                seen[key] = f"t{t}_{len(seen)}.png"
                cut.save(images / seen[key])
            names.append(seen[key])
        # one picture for each value of source 0811, the hour from 0 to 23 (as in AodTest)
        ET.SubElement(screen, "Widget", Shape="31", Name=f"tile{t}", X=str(left), Y=str(top),
                      Width=str(box[2] - left), Height=str(box[3] - top), Alpha="255", Visible_Src="0",
                      Index_Src="0811", DefaultIndex="10",
                      BitmapList="|".join(f"({hr}):{names[hr % 12]}" for hr in range(24)))
    preview = frames[10].convert("RGB")
    preview.save(images / "preview.png")
    preview.save(out / "AOD/preview.png")
    # the official layout: the folder and file name are fixed
    ET.ElementTree(face).write(out / "AOD/AOD.fprj", encoding="utf-16", xml_declaration=True)

def assets(app):
    places = []
    for n, (im, (x, y)) in enumerate(sectors(LIVE)):
        im.save(app / f"s{n}.png")
        places.append(f"{{{x},{y}}}")
    hand = hand_image(LIVE)
    hand.save(app / "hand.png")
    return ("local require_layout = {dial=%d, camera=%d, hand={%d,%d}, sectors={%s}}\n"
            % (DIAL, CAMERA_R, hand.width, hand.height, ",".join(places)))

def project(out, aod=None):
    # official Lua layout (app/lua/main.lua, packed as lua/main.lua), as used by
    # AIR-pixel/miband11-watchface-maker, whose Lua faces keep a working AOD
    app = out / "app/lua"
    app.mkdir(parents=True)
    (out / "images").mkdir()
    (out / "output").mkdir()
    table = assets(app)
    (app / "main.lua").write_text(table + (ROOT / "src/main.lua").read_text(encoding="utf-8"), encoding="utf-8")
    preview = view(10 * 30 + 10 * 0.5, LIVE).convert("RGB")      # 10:10
    preview.save(out / "preview.png")
    preview.save(out / "images/preview.png")
    face = ET.Element("FaceProject", DeviceType="466")
    screen = ET.SubElement(face, "Screen", Title=TITLE, Bitmap="preview.png")
    # An invisible native hour widget under the Lua layer. AodTest (native time widgets on the
    # main screen) got the real hour on its AOD; Lua-only faces get 00:00 there. This should
    # keep the band's time sources running for the AOD.
    for i in range(10):
        Image.new("RGBA", (2, 2), (0, 0, 0, 0)).save(out / f"images/k{i}.png")
    ET.SubElement(screen, "Widget", Shape="32", Name="keep_hour", X="0", Y="0", Width="4", Height="2",
                  Alpha="255", Digits="2", Alignment="1", Spacing="0", Blanking="0", Visible_Src="0",
                  Value_Src="0811", BitmapList="|".join([f"k{i}.png" for i in range(10)] + ["k0.png"]))
    ET.SubElement(screen, "Widget", Shape="34", Name="app_lua%2Fmain.lua",
                  X="0", Y="0", Width=str(W), Height=str(H), Alpha="0", Visible_Src="0")
    fprj = out / f"{NAME}.fprj"
    ET.ElementTree(face).write(fprj, encoding="utf-16", xml_declaration=True)
    (aod or aod_project)(out)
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
    if faces < 2:
        raise SystemExit("the AOD screen is missing from the package")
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
    for out, aod, face_id, dest in builds:
        fprj = project(out, aod)
        print(fprj)
        if args.compiler:
            compile_face(fprj, out, args.compiler, args.runner, face_id, args.version, dest)

if __name__ == "__main__":
    main()
