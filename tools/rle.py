#!/usr/bin/env python3
"""Xiaomi .rle pictures for Lua faces: no PNG decoding on the band.

Layout (as in m0tral/MiWatchLuaWatchfaces .rle files; the compressed stream is
the one documented by zhiquanchi/miband10pro-face, "native/xwf_rle.py"):

  u32 LVGL v8 image header: cf 10 (8-bit indexed) | w << 10 | h << 21
  e0 21 a5 5a                      compressed-image magic
  u32 ((w * h + 1024) << 4) | 1    unpacked size, method 1 (RLE)
  byte RLE of (1024-byte BGRA palette + w * h index bytes):
    flag < 0x80: repeat the next byte `flag` times
    flag >= 0x80: copy the next (flag & 0x7f) bytes

Every Zoom Dial picture is one colour with soft edges, so the palette is that
colour at 256 alpha levels and each index is the pixel's alpha: lossless.
Pictures with up to 256 distinct RGBA values also convert exactly.
"""
import struct
from PIL import Image

MAGIC = bytes.fromhex("e021a55a")

def _rle(src):
    out, i, n = bytearray(), 0, len(src)
    while i < n:
        run = 1
        while run < 127 and i + run < n and src[i + run] == src[i]:
            run += 1
        if run >= 2:
            out += bytes((run, src[i]))
            i += run
            continue
        j = i + 1
        while j < n and j - i < 127 and not (j + 2 < n and src[j] == src[j + 1] == src[j + 2]):
            j += 1
        out.append(0x80 | (j - i))
        out += src[i:j]
        i = j
    return bytes(out)

def unrle(src):
    out, i = bytearray(), 0
    while i < len(src):
        flag = src[i]; i += 1
        if flag & 0x80:
            k = flag & 0x7F
            out += src[i:i + k]; i += k
        else:
            out += bytes([src[i]]) * flag; i += 1
    return bytes(out)

def encode(im):
    im = im.convert("RGBA")
    w, h = im.size
    assert w < 2048 and h < 2048, (w, h)
    px = im.getdata()
    colors = {p[:3] for p in px if p[3]}
    if len(colors) <= 1:
        r, g, b = colors.pop() if colors else (0, 0, 0)
        palette = b"".join(bytes((b, g, r, a)) for a in range(256))
        idx = bytes(p[3] for p in px)
    else:
        uniq = sorted(set(px))
        if len(uniq) > 256:
            raise ValueError(f"{w}x{h} picture has {len(uniq)} colours; .rle needs <= 256")
        lut = {c: i for i, c in enumerate(uniq)}
        palette = b"".join(bytes((c[2], c[1], c[0], c[3])) for c in uniq) + bytes(4 * (256 - len(uniq)))
        idx = bytes(lut[p] for p in px)
    head = struct.pack("<I", 10 | (w << 10) | (h << 21))
    return head + MAGIC + struct.pack("<I", ((w * h + 1024) << 4) | 1) + _rle(palette + idx)

def decode(data):
    """Back to an RGBA picture (for checks)."""
    v = struct.unpack_from("<I", data)[0]
    w, h = (v >> 10) & 0x7FF, v >> 21
    assert data[4:8] == MAGIC
    raw = unrle(data[12:])
    pal, idx = raw[:1024], raw[1024:]
    assert len(idx) == w * h
    rgba = bytearray()
    for i in idx:
        b, g, r, a = pal[i * 4:i * 4 + 4]
        rgba += bytes((r, g, b, a))
    return Image.frombytes("RGBA", (w, h), bytes(rgba))

def convert_dir(path):
    """Every .png in path becomes .rle (checked by decoding it back)."""
    for p in sorted(path.glob("*.png")):
        im = Image.open(p).convert("RGBA")
        data = encode(im)
        back = decode(data)
        same = all(a[3] == b[3] and (a[3] == 0 or a[:3] == b[:3]) for a, b in zip(im.getdata(), back.getdata()))
        assert same, p
        p.with_suffix(".rle").write_bytes(data)
        p.unlink()
