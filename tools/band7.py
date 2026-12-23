#!/usr/bin/env python3
"""Zoom Dial and Zoom Vakit Clock for the Xiaomi Smart Band 7 (Zepp OS 1.0, 192x490).

Same drawings and prayer table as the Band 11 faces; src/band7.js is their script.
A Band 7 face is a zip: app.json, app.js, watchface/index.js and pictures as TGA files with a
256-colour palette (the band can turn those; layout after melianmiko/zmake, GPL-3.0).
"""
import io, json, math, re, struct, tempfile, zipfile
from pathlib import Path
from PIL import Image
import build as B, digital as DG, vakit as V1, vakit2

ROOT = Path(__file__).resolve().parents[1]
W, H = 192, 490
FONT = ROOT / "tools/font.woff"
B.W, B.H = W, H
B.HAND_LEN = math.ceil(math.hypot(W, H)) + 8


def tga(im):
    im = im.convert("RGBA")
    if im.getcolors(256) is None:
        im = im.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).convert("RGBA")
    # clear pixels all look the same, whatever colour they carry
    colours = {}
    body = bytearray()
    for r, g, b, a in im.getdata():
        c = (r, g, b, a) if a else (0, 0, 0, 0)
        body.append(colours.setdefault(c, len(colours)))
    assert len(colours) <= 256
    pal = list(colours) + [(0, 0, 0, 255)] * (256 - len(colours))
    head = struct.pack("<BBBHHBHHHHBB", 46, 1, 1, 0, 256, 32, 0, 0, im.width, im.height, 8, 32)
    return head + b"SOMH" + struct.pack("<H", im.width) + bytes(40) + b"".join(bytes((b, g, r, a)) for r, g, b, a in pal) + bytes(body)


def lua(text):
    """A Lua table as our generators write it, as Python data."""
    tok = re.findall(r'"[^"]*"|-?\d+\.?\d*|[A-Za-z_]\w*|[{}=,]', text)
    pos = 0
    def value():
        nonlocal pos
        t = tok[pos]; pos += 1
        if t == "{":
            arr, obj = [], {}
            while tok[pos] != "}":
                if tok[pos + 1] == "=":
                    k = tok[pos]; pos += 2; obj[k] = value()
                else:
                    arr.append(value())
                if tok[pos] == ",":
                    pos += 1
            pos += 1
            return obj or arr
        if t[0] == '"':
            return t[1:-1]
        return {"true": True, "false": False}.get(t, float(t) if "." in t else int(t) if re.match(r"-?\d", t) else t)
    return value()


def rest(app):
    out = []
    for n, (im, (x, y)) in enumerate(B.sectors(B.AOD)):
        im.save(app / f"a{n}.png")
        out.append([x, y, im.width, im.height])
    return out


def sized(app, prefix, places):
    return [[x, y, *Image.open(app / f"{prefix}{i}.png").size] for i, (x, y) in enumerate(places)]


def face(dest, name, app_id, save, vakit=None):
    """vakit: (first day, last day) of the prayer table, or None for Zoom Dial."""
    with tempfile.TemporaryDirectory() as t:
        app = Path(t)
        palette = B.HAND_COLORS_DIG if vakit else B.HAND_COLORS
        L = lua(re.search(r"\{.*\}", B.assets(app, palette)).group(0))
        L["sectors"] = sized(app, "s", L["sectors"])
        L.update(rest=rest(app), save=save)
        V = D = None
        if vakit:
            L["hand_default"] = 0
            V = lua(re.search(r"\{.*\}", vakit2.assets(app, FONT, **dict(B.VAKIT, start=vakit[0], end=vakit[1]))).group(0))
            cols = list(dict.fromkeys(vakit2.COLORS))
            D = lua(re.search(r"\{.*\}", DG.assets(app, B, FONT, V1.NAMES, cols, [cols.index(c) for c in vakit2.COLORS], B.HAND_COLORS_DIG, top=True)).group(0))
            D["sectors"] = sized(app, "sn", D["sectors"])
            # digits turn about the middle of the capsule: their places inside its square
            s = D["cap"][1] = D["cap"][1] + D["cap"][1] % 2
            for k in ("one", "two"):
                D[k] = [[x - (W - s) // 2, y - (H - s) // 2] for x, y, _, _ in D[k]]
            for k in ("left", "top"):
                D[k]["box"] = 2 * math.ceil(math.hypot(D[k]["cw"], D[k]["ch"]) / 2)
        Image.new("RGBA", (2, 2), (0, 0, 0, 0)).save(app / "blank.png")
        pv = preview(vakit)
        files = {f"assets/{p.name}": tga(Image.open(p)) for p in sorted(app.glob("*.png"))}
        files["assets/preview.png"] = tga(pv)
    head = "".join("    const %s = %s;\n" % (k, json.dumps(v, ensure_ascii=False, separators=(",", ":"))) for k, v in (("L", L), ("V", V), ("D", D)))
    js = (ROOT / "src/band7.js").read_text(encoding="utf-8")
    assert js.count("/*DATA*/") == 1
    pack(dest, name, app_id, js.replace("/*DATA*/", head), files)


APP = b"""try {
  (() => {
    var __$$app$$__ = __$$hmAppManager$$__.currentApp;
    __$$app$$__.app = DeviceRuntimeCore.App({
      globalData: {},
      onCreate(options) {},
      onShow(options) {},
      onHide(options) {},
      onDestroy(options) {},
      onError(error) {},
      onPageNotFound(obj) {},
      onUnhandledRejection(obj) {}
    });
  })()
} catch (error) {
  console.log(error);
}
"""


def pack(dest, name, app_id, js, files):
    """Writes the zip the way faces known to work are written: same order, same kind of entries."""
    files = dict(files)
    files["watchface/index.js"] = js.encode()
    files["app.js"] = APP
    files["app.json"] = json.dumps({
        "configVersion": "v2",
        "app": {"appId": app_id, "appName": name, "appType": "watchface", "version": {"code": 2, "name": "1.1"}, "icon": "preview.png", "vender": "Aem2512", "description": "github.com/Aem2512/ZoomDial"},
        "permissions": ["gps"], "runtime": {"apiVersion": {"compatible": "1.0.0", "target": "1.0.1", "minVersion": "1.0.0"}},
        "module": {"watchface": {"path": "watchface/index", "main": 1, "editable": 0, "lockscreen": 1, "hightCost": 0}},
    }, ensure_ascii=False, indent=1).encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for n in sorted(files):
            i = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0))
            i.external_attr, i.create_system = 0o100666 << 16, 0
            z.writestr(i, files[n], zipfile.ZIP_DEFLATED)
    (ROOT / "dist").mkdir(exist_ok=True)
    (ROOT / "dist" / dest).write_bytes(out.getvalue())
    print(f"{dest}: {len(out.getvalue()) // 1024} KB, {len(files) - 3} pictures")


def test_face():
    """A face that tries what Zoom Dial needs, one thing at a time, and lists the results on the screen."""
    from PIL import ImageDraw
    def pic(w, h, draw):
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); draw(ImageDraw.Draw(im)); return tga(im)
    pv = Image.new("RGBA", (128, 327), (0, 0, 0, 0)); d = ImageDraw.Draw(pv); d.rounded_rectangle([0, 0, 127, 326], radius=64, fill=(0, 0, 0, 255), outline=(255, 141, 40, 255), width=4); d.line([40, 170, 58, 190, 92, 140], fill=(255, 141, 40, 255), width=10)
    files = {"assets/preview.png": tga(pv), "assets/blank.png": tga(Image.new("RGBA", (2, 2), (0, 0, 0, 0))), "assets/hand.png": pic(8, 570, lambda d: d.rectangle([0, 0, 7, 569], fill=(255, 141, 40, 255))),
             "assets/a.png": pic(21, 21, lambda d: d.ellipse([0, 0, 20, 20], fill=(52, 199, 89, 255))), "assets/b.png": pic(21, 21, lambda d: d.ellipse([0, 0, 20, 20], fill=(10, 132, 255, 255)))}
    pack("ZoomDial_Band7_Test.bin", "Zoom Test", 1212121299, (ROOT / "src/band7_test.js").read_text(encoding="utf-8"), files)


def speed_face():
    """A face that measures how long the band draws at what Zoom Dial moves."""
    from PIL import ImageDraw
    def pic(w, h, draw):
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); draw(ImageDraw.Draw(im)); return tga(im)
    pv = Image.new("RGBA", (128, 327), (0, 0, 0, 0)); d = ImageDraw.Draw(pv); d.rounded_rectangle([0, 0, 127, 326], radius=64, fill=(0, 0, 0, 255), outline=(10, 132, 255, 255), width=4); d.line([64, 170, 92, 130], fill=(10, 132, 255, 255), width=10)
    dial = lambda d: ([d.ellipse([20 * i, 12 * i, 20 * i + 9, 12 * i + 9], fill=(255, 255, 255, 255)) for i in range(10)], d.rounded_rectangle([30, 90, 80, 100], radius=5, fill=(255, 255, 255, 255)), d.ellipse([110, 20, 160, 70], outline=(255, 255, 255, 255), width=8))
    files = {"assets/preview.png": tga(pv), "assets/blank.png": tga(Image.new("RGBA", (2, 2), (0, 0, 0, 0))), "assets/hand.png": pic(8, 570, lambda d: d.rectangle([0, 0, 7, 569], fill=(255, 141, 40, 255))), "assets/short.png": pic(8, 100, lambda d: d.rectangle([0, 0, 7, 99], fill=(255, 141, 40, 255))),
             "assets/a.png": pic(9, 9, lambda d: d.ellipse([0, 0, 8, 8], fill=(52, 199, 89, 255))), "assets/b.png": pic(9, 9, lambda d: d.ellipse([0, 0, 8, 8], fill=(10, 132, 255, 255))), **{f"assets/p{i}.png": pic(200, 160, dial) for i in range(4)}}
    pack("ZoomDial_Band7_SpeedTest.bin", "Speed Test", 1212121298, (ROOT / "src/band7_speed.js").read_text(encoding="utf-8"), files)


def preview(vakit):
    deg = 5 * 30 + 5 if vakit else 10 * 30 + 5
    im = B.view(deg, dict(B.LIVE, hand=B.HAND_COLORS_DIG[0][1]) if vakit else B.LIVE)
    if vakit:
        import datetime
        im = vakit2.overlay(im, deg, B.CAMERA_R, datetime.date(2026, 12, 15), 17 * 60 + 10, FONT, 6)
    big = Image.new("L", (W * 4, H * 4), 0)
    from PIL import ImageDraw
    ImageDraw.Draw(big).rounded_rectangle([0, 0, W * 4 - 1, H * 4 - 1], radius=W * 2, fill=255)
    im.putalpha(big.resize((W, H), Image.LANCZOS))
    return im.resize((128, round(128 * H / W)), Image.LANCZOS)


if __name__ == "__main__":
    face("ZoomDial_Band7.bin", "Zoom Dial", 1212121208, "aem_zoomdial")
    test_face()
    speed_face()
    for i, (name, start, end, _) in enumerate(B.FINALS):
        face(name.replace("ZoomVakit", "ZoomVakit_Clock_Band7") + ".bin", "Zoom Vakit Clock", 1212121308, "aem_zvclock", (start, end))
