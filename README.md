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
Download from the [latest release](https://github.com/Aem2512/ZoomDial/releases/latest)
and install with the Mi Band 11 watch faces app.

| File | Face |
|---|---|
| `ZoomDial.bin` | Zoom Dial |
| `ZoomVakit_Istanbul_2026-12_to_2033-12.bin` | Zoom Vakit, prayer times until the end of 2033 |
| `ZoomVakit_Istanbul_2034-01_to_2040-12.bin` | Zoom Vakit, prayer times 2034 to 2040 |
| `ZoomNamaz.bin` | Zoom Namaz (older variant, times until 2030) |

The two Zoom Vakit files are one face: install the 2034 file in January 2034 and it
replaces the first (same face id, the hand colour stays). The release zip holds
just these two.

## Smart Band 7
Zoom Dial and Zoom Vakit Clock also exist for the Xiaomi Smart Band 7 (Zepp OS 1.0, 192x490):
`src/band7.js`, built with `python tools/band7.py` from the same drawings and prayer table.
`tools/test_band7.mjs` compares the next prayer time with the table at thousands of random
moments. The picture format was learned from [zmake](https://github.com/melianmiko/zmake) (GPL-3.0).

## Zoom Vakit: prayer times
Zoom Dial plus the prayer times of the Türkiye Takvimi for Istanbul, with the red
hand by default (triple tap changes it).

- The names of İmsak, Sabah, Güneş, İşrak, Zeval, Öğle, İkindi, İsfirar, Akşam,
  İştibak and Yatsı sit just outside the dial at their exact times, each with a dot
  under it. Name and dot are white until the time enters, then take its colour.
- Small dots, evenly spaced, run from one time to the next and fade from the
  earlier time's colour into the next one's. Every kerahat span is red: Güneş to
  İşrak, Zeval to Öğle, İsfirar to Akşam, İştibak to Yatsı.
- After İşrak and Yatsı the dots fade out to black over an hour; before Zeval and
  İmsak they grow out of black over an hour.
- Colours: İmsak lavender, Sabah sky, İşrak amber, Öğle yellow, İkindi sunset
  coral, Akşam blue, Yatsı lacivert; Güneş, Zeval, İsfirar and İştibak red.
- The screen edges fade to black, over everything.

![Zoom Vakit at 05:50, 08:50, 10:00, 12:30, 16:55, 19:50 and 20:40](docs/zoomvakit.png)

The times are the Türkiye Takvimi table itself, from
[turktakvim.com](https://www.turktakvim.com/) ("Diğer Vakitler", Istanbul), in
`data/istanbul_turktakvim.csv` (2026-12-01 to 2040-12-31). Nothing is calculated:
the face looks up today's row. Each time is stored as 2 characters (the minute of
the day in base 64), so seven years fit in about 57 KB; the build decodes every
time back and stops if one differs from the table. Pictures are Xiaomi `.rle`
(`tools/rle.py`), so the band does no PNG decoding. The AOD is the plain Zoom Dial
AOD.

**Zoom Namaz** is an older variant that colours the dial's own dots instead.

![Zoom Namaz](docs/zoomnamaz.png)

## Build
`python tools/build.py` draws the pictures and the Lua faces, then
`python tools/repack.py` packs everything into `dist/`. The workflow runs both and uploads them as the `ZoomDial`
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
- Zoom Vakit colours, spans and fades: top of `tools/vakit2.py`; its date ranges: `FINALS` in `tools/build.py`
- Glide and wake timing: `CFG` in `src/main.lua`

## Credits
Project layout follows ljbatwh/number-park-watchface and sf-yuzifu/Monika;
the packer is from AIR-pixel/miband11-watchface-maker (MIT). Prayer times:
Türkiye Takvimi (turktakvim.com). Licence: GPL-3.0. Numbers are drawn with
Google Sans Flex (OFL).
