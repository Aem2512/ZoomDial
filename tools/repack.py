#!/usr/bin/env python3
"""AOD tests packed with AIR-pixel's packer (tools/facebin.py) instead of EasyFace.

On the Band 11 no EasyFace-built AOD showed under a Lua face, while a face from
AIR-pixel's tool did. EasyFace stores AOD pictures compressed; AIR-pixel stores
them raw and adds a raw preview at the end. These three files tell which part
the band needs:

  C  AIR-pixel's raw format: label + hour and minute digits
  D  the same Lua face, but test A's EasyFace AOD records copied as they are
  E  the same, with test B's records (adds the picture picked by the hour)

Run after tools/build.py --compiler (needs build/ and dist/AodTestA/B.bin).
"""
import struct
from pathlib import Path
from PIL import Image

import facebin

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

def lua_files():
    app = ROOT / "build/face/app/lua"
    return [("lua/" + p.name, p.read_bytes()) for p in sorted(app.iterdir(), key=lambda p: p.name) if p.is_file()]

def preview():
    im = Image.open(ROOT / "build/face/preview.png").convert("RGBA").resize((212, 520))
    return facebin.rgba_to_bgra(im.tobytes())

def easyface_recs(path):
    """The AOD description records of an EasyFace package, payloads as they are."""
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 216)[0]
    p, recs = 360 + n * 16, []
    while True:
        idx, tag, _z, off, size = struct.unpack_from("<HHIII", data, p)
        if tag == facebin.TAG_SENTINEL:
            return recs
        recs.append({"idx": idx, "tag": tag, "payload": data[off:off + size]})
        p += 16

def raw_recs():
    """Test A's AOD (build/testa/AOD) in AIR-pixel's raw format."""
    folder = ROOT / "build/testa/AOD/images"
    images = {}
    def img(name):
        im = Image.open(folder / name).convert("RGBA")
        images[name] = (im.width, im.height, im.tobytes())
        return im
    word = img("word.png")
    digits = [f"d{i}.png" for i in range(10)] + ["d0.png"]
    for name in digits:
        d = img(name)
    widgets = [{"kind": 30, "name": "word", "x": (212 - word.width) // 2, "y": 120,
                "w": word.width, "h": word.height, "img": "word.png"}]
    for name, src, x in (("hour", "0811", 25), ("minute", "1011", 115)):
        widgets.append({"kind": 32, "name": name, "x": x, "y": 220, "dw": d.width, "dh": d.height,
                        "digits": 2, "src": src, "list": digits})
    return facebin.aod_records(widgets, images)

def main():
    files, prev = lua_files(), preview()
    tests = (("AodTestC.bin", "1676121210", raw_recs()),
             ("AodTestD.bin", "1676121211", easyface_recs(DIST / "AodTestA.bin")),
             ("AodTestE.bin", "1676121212", easyface_recs(DIST / "AodTestB.bin")))
    for name, face_id, recs in tests:
        data = facebin.pack_face(files, prev, title="Zoom Dial", face_id=face_id, recs=recs, has_aod=True)
        (DIST / name).write_bytes(data)
        print(f"::notice::{name}: {len(data)} bytes, {len(recs)} AOD records")

if __name__ == "__main__":
    main()
