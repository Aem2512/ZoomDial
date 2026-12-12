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
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

import facebin
from facebin import TAG_ANCHOR, TAG_ARRAY, TAG_BITMAP, TAG_WIDGET

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

def lua_files():
    app = ROOT / "build/face/app/lua"
    return [("lua/" + p.name, p.read_bytes()) for p in sorted(app.iterdir(), key=lambda p: p.name) if p.is_file()]

def preview():
    im = Image.open(ROOT / "build/face/preview.png").convert("RGBA").resize((212, 520))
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

def pack(name, face_id, widgets):
    files = lua_files()
    main = [n for n, _ in files].index("lua/main.lua")
    data = facebin.pack_face(files, preview(), title="Zoom Dial", face_id=face_id,
                             recs=records(widgets), has_aod=True, sentinel_idx=main)
    DIST.mkdir(exist_ok=True)
    (DIST / name).write_bytes(data)
    print(f"::notice::{name}: {len(data)} bytes")

def main():
    pack("AodTestF.bin", "1676121213", test_f())

if __name__ == "__main__":
    main()
