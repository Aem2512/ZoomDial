#!/usr/bin/env python3
"""Test 1: a still, native face with a tiny AOD. No Lua, no animation.

It only answers one question: does a custom AOD show up on the Band 11?
AOD widgets follow the ones used by sf-yuzifu/Monika (GPL-3.0).
"""
import argparse, importlib.util, shutil, struct, subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("zd", ROOT / "tools/build.py")
zd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zd)

NAME, FACE_ID = "aodtest", "167612120002"   # its own id, apart from Zoom Dial
W, H = 212, 520
TIME = [("timeHourHigh", "1000911", 30), ("timeHourLow", "911", 66),
        ("timeMinuteHigh", "1211", 114), ("timeMinuteLow", "1111", 150)]

def label(text, color):
    font = ImageFont.truetype(str(ROOT / "tools/font.woff"), 30)
    box = font.getbbox(text)
    im = Image.new("RGB", (box[2] - box[0] + 4, box[3] - box[1] + 4), "black")
    ImageDraw.Draw(im).text((2 - box[0], 2 - box[1]), text, font=font, fill=color)
    return im

def screen(folder, title, text, color, aod):
    """Write one screen (project, images, preview) into folder."""
    images = folder / "images"
    images.mkdir(parents=True)
    (folder / "output").mkdir()
    # every digit on the same canvas size
    glyphs = [zd.number(str(n), color) for n in range(10)]
    dw, dh = max(g.width for g in glyphs), max(g.height for g in glyphs)
    digits = []
    for g in glyphs:
        cell = Image.new("RGBA", (dw, dh), (0, 0, 0, 255))
        cell.alpha_composite(g, ((dw - g.width) // 2, 0))
        digits.append(cell)
        cell.save(images / f"{len(digits) - 1}.png")
    word = label(text, color)
    word.save(images / "word.png")

    face = ET.Element("FaceProject", DeviceType="466")
    node = ET.SubElement(face, "Screen", Title=title, Bitmap="preview.png")
    preview = Image.new("RGBA", (W, H), "black")

    def add(shape, name, x, y, im, **extra):
        ET.SubElement(node, "Widget", Shape=shape, Name=name, X=str(x), Y=str(y),
                      Width=str(im.width), Height=str(im.height), Alpha="255", Visible_Src="0", **extra)
        preview.paste(im, (x, y))

    add("30", "word", (W - word.width) // 2, 150, word, Bitmap="word.png")
    for (name, source, x), sample in zip(TIME, (1, 0, 0, 8)):
        add("32", name, x, 230, digits[sample], Digits="1", Alignment="1", Spacing="0", Blanking="0",
            Value_Src=source, BitmapList="|".join([f"{i}.png" for i in range(10)] + ["0.png"]))
    if aod:
        # hollow dot, plus one small picture chosen by the hour (needed for the planned design)
        ring = zd.mark(14, 14, color, ring=2)
        dot = Image.new("RGBA", ring.size, (0, 0, 0, 255))
        dot.alpha_composite(ring)
        dot.save(images / "dot.png")
        add("30", "dot", (W - dot.width) // 2, 330, dot, Bitmap="dot.png")
        cells = []
        for n in range(1, 13):
            g = zd.number(str(n), color)
            cell = Image.new("RGBA", (90, 60), (0, 0, 0, 255))
            cell.alpha_composite(g, ((90 - g.width) // 2, (60 - g.height) // 2))
            cell.save(images / f"n{n}.png")
            cells.append(cell)
        add("31", "hour", (W - 90) // 2, 370, cells[9], Index_Src="0811", DefaultIndex="10",
            BitmapList="|".join(f"({h}):n{h % 12 or 12}.png" for h in range(24)))
    preview.convert("RGB").save(images / "preview.png")
    preview.convert("RGB").save(folder / "preview.png")
    path = folder / f"{NAME}.fprj"
    ET.ElementTree(face).write(path, encoding="utf-16", xml_declaration=True)
    return path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", type=Path)
    ap.add_argument("--version", type=int, default=1)
    args = ap.parse_args()
    out = ROOT / "build/test1"
    shutil.rmtree(out, ignore_errors=True)
    fprj = screen(out, "AOD Test", "LIVE", (255, 255, 255), aod=False)
    screen(out / "AOD", "AOD Test AOD", "AOD", (140, 140, 140), aod=True)
    if not args.compiler:
        return print(fprj)
    staging = out / "compiled"
    staging.mkdir()
    face = staging / f"{NAME}.face"
    subprocess.run([str(args.compiler.resolve()), "-b", str(fprj), str(staging), face.name, "252661004"], check=True)
    data = bytearray(face.read_bytes())
    if data[:4] != b"\x5a\xa5\x34\x12":
        raise SystemExit("unexpected package header")
    faces = struct.unpack_from("<H", data, 0x1C)[0]
    print(f"::notice::package {len(data)} bytes, face records {faces}")
    if faces < 2:
        raise SystemExit("the AOD screen is missing from the package")
    data[40:58] = FACE_ID.encode().ljust(18, b"\0")
    struct.pack_into("<I", data, 4, args.version)
    (ROOT / "dist").mkdir(exist_ok=True)
    (ROOT / "dist/AodTest.bin").write_bytes(data)

if __name__ == "__main__":
    main()
