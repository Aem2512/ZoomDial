# Zoom Dial

A zoomed-in, animated hour dial for the Xiaomi Smart Band 11 (212x520).
The hour hand stays on screen centre and the dial moves under it.

Inspired by a zoomed Pixel Watch dial: hour lines and upright numbers on a
huge circle, one hand from edge to edge. No digital clock.

![Zoom Dial at 10:10 and 14:35, and its AOD at 10:00](docs/zoomdial.png)

- Live face (Lua): the dial glides 1:1 with the hand every minute. On wake it
  sweeps from the full hour (what the AOD shows) to the exact time.
- Triple tap the face to change the hand colour: red, orange, teal, blue,
  purple, mint, grey, hollow. The pick is saved and kept after a restart.
- AOD (native screen, no Lua): the dial resting on the full hour with hollow
  dots, lines and numbers and no hand. Every shape is a small picture shown
  only at its hour, so the raw pictures stay around 2 MB.
- No timers are made or deleted.

## Install
Download a `.bin` from the [latest release](https://github.com/Aem2512/ZoomDial/releases/latest)
and install it with the Mi Band 11 watch faces app. Each face has its own id,
so all three can be on the band together:

| File | Face |
|---|---|
| `ZoomDial.bin` | Zoom Dial |
| `ZoomVakit.bin` | Zoom Vakit: prayer times on an outer ring |
| `ZoomNamaz.bin` | Zoom Namaz: prayer times on the dial's own dots |

## Prayer times: Zoom Vakit and Zoom Namaz
Zoom Dial plus the prayer times of the Türkiye Takvimi for Istanbul, with the
red hand by default. For the next hours, the names of İmsak, Sabah, Güneş,
İşrak, Zeval, Öğle, İkindi, İsfirar, Akşam, İştibak and Yatsı sit just outside
the dial at their exact times, each in its own colour. Every kerahat span is
red: Güneş to İşrak, Zeval to Öğle, İsfirar to Akşam, İştibak to Yatsı.

**Zoom Vakit** leaves the dial white. An outer ring carries a white dot at
each time and small dots between times, in the earlier time's colour.

![Zoom Vakit at 06:40, 08:45, 12:55 and 17:15](docs/zoomvakit.png)

**Zoom Namaz** colours the dial's own 10-minute dots by the span they fall in.
A kerahat starts on the dot before its time, a prayer on the dot after it;
dots in kuşluk and at night stay white.

![Zoom Namaz at 06:40, 08:45, 12:55 and 17:15](docs/zoomnamaz.png)

The times are the Türkiye Takvimi table itself (turktakvim.com, Istanbul,
`data/istanbul_turktakvim.csv`, 2026-12-01 to 2030-12-31); the face only
looks up today's row (`tools/vakit.py`). The AOD is the plain Zoom Dial AOD.

## Build
`python tools/build.py` draws the pictures and the Lua faces, then
`python tools/repack.py` packs `dist/ZoomDial.bin`, `ZoomVakit.bin` and
`ZoomNamaz.bin`. The workflow runs both and uploads them as the `ZoomDial`
artifact.

Why not EasyFace: it stores AOD pictures compressed, and the Band 11 shows no
such AOD under a Lua face. The packer (`tools/facebin.py`) is from
AIR-pixel/miband11-watchface-maker (MIT), whose raw AOD works.

## Face chamber
`python tools/chamber.py` (after build.py) writes `build/chamber/`: a web page
that runs each face's own `main.lua` in the browser (fengari) on a mock of the
band's LVGL, with a clock you can set and speed up, triple tap, AOD and wake.
`python tools/screens.py` renders the screenshots above the same way.

## Change the look
- Dial geometry, colours and AOD: top of `tools/build.py`
- Prayer colours, names and spans: top of `tools/vakit.py`
- Glide and wake timing: `CFG` in `src/main.lua`

## Credits
Project layout follows ljbatwh/number-park-watchface and sf-yuzifu/Monika;
the packer is from AIR-pixel/miband11-watchface-maker (MIT). Prayer times:
Türkiye Takvimi (turktakvim.com). Licence: GPL-3.0. Numbers are drawn with
Google Sans Flex (OFL).
