#!/usr/bin/env python3
"""Run the real Lua script against a mock LVGL and render frames."""
import os, subprocess, sys
from pathlib import Path
from PIL import Image
from lupa.lua54 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "build" / os.environ.get("ZD_BUILD", "face") / "app/lua"
lua = LuaRuntime(unpack_returned_tuples=True)
MOCK = r'''
objects, subs, timers, anims = {}, {}, {}, {}
local M = {}
local function new(kind, parent, p)
  local o = {kind=kind, parent=parent, x=0, y=0, angle=0, kids={}}
  for k,v in pairs(p or {}) do o[k]=v end
  function o:set(t) for k,v in pairs(t) do self[k]=v end end
  function o:clear_flag(f) if f == 4 then self.hidden = false end end
  function o:add_flag(f) if f == 4 then self.hidden = true end end
  function o:onClicked(cb) self.click = cb end
  function o:Anim(a) function a:set(t) for k,v in pairs(t) do self[k]=v end; self.fresh=true end
    anims[#anims+1]=a; return a end
  if parent then table.insert(parent.kids,o) else root_obj=o end
  return o
end
setmetatable(M, {__call=function() end})
M.Object = function(parent,p) return new("obj",parent,p) end
M.Image = function(parent,p) return new("img",parent,p) end
M.Timer = function(t) t.delete=function(s) s.dead=true end; timers[#timers+1]=t; return t end
M.HOR_RES=function() return 212 end
M.VER_RES=function() return 520 end
M.OPA=function(v) return v end
M.FLAG={SCROLLABLE=1,EVENT_BUBBLE=2,HIDDEN=4}
package.loaded.lvgl = M
package.loaded.dataman = {subscribe=function(k,o,cb) subs[k]={o,cb} end}
function send(k,v) subs[k][2](subs[k][1], v*256) end
function flush() local t=timers; timers={}; for _,x in ipairs(t) do if not x.dead then x.cb() end end end
'''
lua.execute(MOCK)
g = lua.globals()
g.SCRIPT_PATH = str(APP) + "/"
lua.execute((APP / "main.lua").read_text())

cache = {}
def load(p):
    if p not in cache:
        if p.endswith(".rle"):
            import rle
            cache[p] = rle.decode(open(p, "rb").read())
        else:
            cache[p] = Image.open(p).convert("RGBA")
    return cache[p]

def render():
    frame = Image.new("RGBA", (212, 520), (0, 0, 0, 255))
    def draw(o, ox, oy):
        if o.hidden: return
        x, y = ox + o.x, oy + o.y
        if o.kind == "img":
            im = load(o.src)
            if o.angle:
                piv = o.pivot
                layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
                layer.paste(im, (x, y))
                frame.alpha_composite(layer if not o.angle else rotate_full(im, x, y, piv, o.angle))
            else:
                layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
                layer.paste(im, (x, y))
                frame.alpha_composite(layer)
        for i in range(1, len(o.kids) + 1):
            draw(o.kids[i], x, y)
    draw(g.root_obj, 0, 0)
    return frame.convert("RGB")

def rotate_full(im, x, y, piv, angle):
    big = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
    big.paste(im, (450 - piv.x, 450 - piv.y))
    big = big.rotate(-angle / 10, Image.BICUBIC, center=(450, 450))
    cx, cy = x + piv.x, y + piv.y
    return big.crop((450 - cx, 450 - cy, 450 - cx + 212, 450 - cy + 520))

def set_time(h, m):
    for k, v in zip(("timeHourHigh", "timeHourLow", "timeMinuteHigh", "timeMinuteLow"),
                    (h // 10, h % 10, m // 10, m % 10)):
        g.send(k, v)
    g.flush()

def run_anim(fps=60):
    a = g.anims[1]
    if not a.fresh: return []
    a.fresh = False
    n = round(a.duration / 1000 * fps)
    out = []
    for i in range(1, n + 1):
        t = i / n
        e = t if a.path == "linear" else 1 - (1 - t) ** 3 if a.path == "ease_out" else t * t * (3 - 2 * t)
        a.exec_cb(None, round(a.start_value + (a.end_value - a.start_value) * e))
        out.append(render())
    return out
