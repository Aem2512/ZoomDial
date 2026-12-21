#!/usr/bin/env python3
"""Faces packed with AIR-pixel's packer (tools/facebin.py) instead of EasyFace.

What the Band 11 tests showed (2026-12-12):
- Under a Lua face the AOD only shows when its pictures are raw BGRA (EasyFace
  stores them compressed, format 0x06, and those AODs stay blank).
- With raw pictures the AOD gets the real time (test C).
- The description sentinel's idx must be the index of lua/main.lua, or the
  main face stays blank (AIR-pixel's faces have main.lua last, so n-1 works there).

Test F checks the picture-picked-by-hour widget (EasyFace Shape 31) in raw form:
  - "H<hour>": 24 pictures, one per hour, thresholds 1..23 (as EasyFace writes them)
  - "AM"/"PM": 2 pictures, one threshold at 12, to see if a threshold means
    "from this value on" (then few pictures can cover a range of hours)

Run after tools/build.py (needs build/face and build/testa).
"""
import importlib.util, struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import facebin
from facebin import TAG_ANCHOR, TAG_ARRAY, TAG_BITMAP, TAG_WIDGET

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

def lua_files(build="face"):
    app = ROOT / "build" / build / "app/lua"
    return [("lua/" + p.name, p.read_bytes()) for p in sorted(app.iterdir(), key=lambda p: p.name) if p.is_file()]

def preview(build="face"):
    im = Image.open(ROOT / "build" / build / "preview.png").convert("RGBA").resize((212, 520))
    return facebin.rgba_to_bgra(im.tobytes())

def records(widgets):
    """Like facebin.aod_records, plus kind 31: one of several pictures picked by a value.

    kind 30: {'x','y','im'}                      a still picture
    kind 32: {'x','y','src','digits','ims'}      digits (11 pictures: 0-9 and 0)
    kind 31: {'x','y','src','ims','thresholds'}  picture k is shown from thresholds[k-1] on
    Pictures are PIL RGBA images; raw BGRA is written.
    """
    def raw(im):
        return facebin.rgba_to_bgra(im.convert("RGBA").tobytes())
    recs, cls = [], {TAG_BITMAP: 0, TAG_WIDGET: 0}
    for i, w in enumerate(widgets):
        if w["kind"] == 30:
            tag, ax = TAG_BITMAP, w["x"]
        elif w["kind"] == 32:
            tag, ax = TAG_WIDGET, w["x"] + w["ims"][0].width
        else:
            tag, ax = TAG_WIDGET, w["x"]
        recs.append({"idx": i, "tag": TAG_ANCHOR,
                     "payload": struct.pack("<HHHHII", cls[tag], tag, ax, w["y"], 0, 0)})
        cls[tag] += 1
    k = 0
    for w in widgets:
        if w["kind"] == 30:
            data = raw(w["im"])
            recs.append({"idx": k, "tag": TAG_BITMAP,
                         "payload": struct.pack("<IHHI", 0, w["im"].width, w["im"].height, len(data)) + data})
            k += 1
    arrays = []
    for w in widgets:
        if w["kind"] in (31, 32):
            ims = w["ims"]
            iw, ih = ims[0].width, ims[0].height
            pix = b"".join(raw(im) for im in ims)
            hdr = struct.pack("<BBHHH", 0, len(ims), 0, iw, ih) + struct.pack("<I", iw * ih * 4 * len(ims))
            w["array"] = len(arrays)
            arrays.append(hdr + pix)
    for a, payload in enumerate(arrays):
        recs.append({"idx": a, "tag": TAG_ARRAY, "payload": payload})
    k = 0
    for w in widgets:
        src = bytes.fromhex(w.get("src", "0000"))
        if w["kind"] == 32:
            payload = src + bytes([w["digits"], 0x16]) + struct.pack("<I", 0) + struct.pack("<HHII", w["array"], TAG_ARRAY, 0, 0)
        elif w["kind"] == 31:
            # as EasyFace writes Shape 31 (Index_Src): type 0x20, then the thresholds
            payload = (src + bytes([0, 0x20]) + struct.pack("<I", 0) + struct.pack("<HH", w["array"], TAG_ARRAY)
                       + bytes.fromhex("00020000") + struct.pack("<I", 0)
                       + b"".join(struct.pack("<I", t) for t in w["thresholds"]))
        else:
            continue
        recs.append({"idx": k, "tag": TAG_WIDGET, "payload": payload})
        k += 1
    return recs

def label(text, size, box):
    f = ImageFont.truetype(str(ROOT / "tools/font.woff"), size)
    b = f.getbbox(text)
    im = Image.new("RGBA", box, (0, 0, 0, 255))
    ImageDraw.Draw(im).text(((box[0] - b[2] - b[0]) / 2, (box[1] - b[3] - b[1]) / 2), text, font=f, fill="white")
    return im

def test_f():
    digits = [label(str(i), 56, (36, 60)) for i in range(10)]
    digits.append(digits[0])
    word = label("TEST F", 30, (110, 34))
    return [
        {"kind": 30, "x": 51, "y": 100, "im": word},
        {"kind": 32, "x": 25, "y": 180, "src": "0811", "digits": 2, "ims": digits},
        {"kind": 32, "x": 115, "y": 180, "src": "1011", "digits": 2, "ims": digits},
        {"kind": 31, "x": 61, "y": 290, "src": "0811", "ims": [label(f"H{h}", 30, (90, 44)) for h in range(24)],
         "thresholds": list(range(1, 24))},
        {"kind": 31, "x": 61, "y": 370, "src": "0811", "ims": [label(t, 30, (90, 44)) for t in ("AM", "PM")],
         "thresholds": [12]},
    ]

def shapes(frame):
    """Bounding boxes of the separate shapes (marks, digits) lit in an AOD frame."""
    mask = frame.convert("L").point(lambda v: 255 if v > 8 else 0).filter(ImageFilter.MaxFilter(5))
    w, h = mask.size
    px, seen, boxes = mask.load(), set(), []
    for y in range(h):
        for x in range(w):
            if not px[x, y] or (x, y) in seen:
                continue
            stack, box = [(x, y)], [x, y, x, y]
            seen.add((x, y))
            while stack:
                cx, cy = stack.pop()
                box = [min(box[0], cx), min(box[1], cy), max(box[2], cx), max(box[3], cy)]
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and px[nx, ny] and (nx, ny) not in seen:
                        seen.add((nx, ny))
                        stack.append((nx, ny))
            boxes.append((box[0], box[1], box[2] + 1, box[3] + 1))
    return boxes

def zoomdial_aod():
    """The Zoom Dial AOD: the hollow dial resting on the full hour, no hand.

    A full raw picture per hour would be ~10 MB, so every shape of every hour
    is its own small picture-by-hour widget: transparent except at its hour
    (and that hour + 12). A threshold means "from this value on" (test F).
    """
    spec = importlib.util.spec_from_file_location("zd_build", ROOT / "tools/build.py")
    zd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(zd)
    color = zd.AOD["color"]
    widgets = []
    for hour in range(12):
        lum = zd.view(hour * 30, zd.AOD).convert("L")
        # the frame is drawn on black: turn brightness back into alpha over the AOD colour
        alpha = lum.point(lambda v: min(255, round(v * 255 / max(color))))
        for box in shapes(lum):
            shape = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), color + (0,))
            shape.putalpha(alpha.crop(box))
            blank = Image.new("RGBA", shape.size, (0, 0, 0, 0))
            if hour == 0:
                ims, thresholds = [shape, blank, shape, blank], [1, 12, 13]
            else:
                ims, thresholds = [blank, shape, blank, shape, blank], [hour, hour + 1, hour + 12, hour + 13]
            widgets.append({"kind": 31, "x": box[0], "y": box[1], "src": "0811",
                            "ims": ims, "thresholds": thresholds})
    return widgets

def pack(name, face_id, widgets, build="face", title="Zoom Dial"):
    files = lua_files(build)
    main = [n for n, _ in files].index("lua/main.lua")
    data = facebin.pack_face(files, preview(build), title=title, face_id=face_id,
                             recs=records(widgets), has_aod=True, sentinel_idx=main)
    DIST.mkdir(exist_ok=True)
    (DIST / name).write_bytes(data)
    print(f"::notice::{name}: {len(data)} bytes")

def main():
    aod = zoomdial_aod()
    pack("ZoomDial.bin", "1676121220", aod)
    # its own id and name, so the band keeps it apart from Zoom Dial
    pack("ZoomNamaz.bin", "1676121230", aod, build="namaz", title="Zoom Namaz")
    # Zoom Vakit: one face per range of the takvim, all with Zoom Vakit's id (each installs
    # over the last; the hand colour stays)
    import build as zb
    # Zoom Vakit Digital: same ranges, its own id (the second installs over the first)
    for k, (name, _start, _end, title) in enumerate(zb.FINALS):
        pack(f"{name.replace('ZoomVakit_', 'ZoomVakit_Digital_')}.bin", "1676121270", aod,
             build=f"digital{k + 1}", title=title.replace("Zoom Vakit", "Zoom Vakit Digital"))
    # Zoom Vakit Clock: the digital face plus the real time along the top (own id)
    for k, (name, _start, _end, title) in enumerate(zb.FINALS):
        pack(f"{name.replace('ZoomVakit_', 'ZoomVakit_Clock_')}.bin", "1676121280", aod,
             build=f"clock{k + 1}", title=title.replace("Zoom Vakit", "Zoom Vakit Clock"))
    for k, (name, _start, _end, title) in enumerate(zb.FINALS):
        pack(f"{name}.bin", "1676121240", aod, build=f"final{k + 1}", title=title)

if __name__ == "__main__":
    main()
