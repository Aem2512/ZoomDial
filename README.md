# Zoom Dial

A zoomed-in, animated hour dial for the Xiaomi Smart Band 11 (212x520).
The hour hand stays on screen centre and the dial moves under it.

Inspired by a zoomed Pixel Watch dial: hour lines and upright numbers on a
huge circle, one hand from edge to edge. No digital clock.

- Live face (Lua): the dial glides 1:1 with the hand every minute. On wake it
  sweeps from the full hour (what the AOD shows) to the exact time.
- Triple tap the face to change the hand colour: red, orange, teal, blue,
  purple, mint, grey, hollow. The pick is saved and kept after a restart.
- AOD (native screen, no Lua): the dial resting on the full hour with hollow
  dots, lines and numbers and no hand. Every shape is a small picture shown
  only at its hour, so the raw pictures stay around 2 MB.
- No timers are made or deleted.

## Zoom Namaz
`ZoomNamaz.bin` is Zoom Dial plus prayer times for Istanbul, as its own face
(own id and name, red hand by default, own hand colour). For the next hours,
the names of İmsak, Sabah, Güneş, İşrak, Zeval, Öğle, İkindi, İsfirar, Akşam,
İştibak and Yatsı sit just outside the dial at their exact times, each in its
own colour, and the dial's 10-minute dots take the colour of the span they fall
in: red over every kerahat (Güneş to İşrak, Zeval to Öğle, İsfirar to Akşam,
İştibak to Yatsı, starting on the dot before), the earlier time's colour
otherwise (starting on the dot after), white in kuşluk and at night.
`ZoomVakit.bin` (Zoom Vakit) is the same with the dial left white: an outer ring
carries a white dot at each time and small dots between times in the same
colours, red over every kerahat. Own id and name, own hand colour.
The times are the Türkiye Takvimi table itself (turktakvim.com, Istanbul,
`data/istanbul_turktakvim.csv`, 2026-12-01 to 2030-12-31); the face only
looks up today's row (`tools/vakit.py`). The AOD is the plain Zoom Dial AOD.

## Build
`python tools/build.py` draws the pictures and the Lua face, then
`python tools/repack.py` packs `dist/ZoomDial.bin`, `ZoomNamaz.bin` and `ZoomVakit.bin`. The workflow runs both;
download the `ZoomDial` artifact and install `ZoomDial.bin` with the Mi Band 11
watch faces app.

Why not EasyFace: it stores AOD pictures compressed, and the Band 11 shows no
such AOD under a Lua face. The packer (`tools/facebin.py`) is from
AIR-pixel/miband11-watchface-maker (MIT), whose raw AOD works.

## Face chamber
`python tools/chamber.py` (after build.py) writes `build/chamber/`: a web page
that runs both faces' own `main.lua` in the browser (fengari) on a mock of the
band's LVGL, with a clock you can set and speed up, triple tap, AOD and wake.

## Change the look
- Dial geometry, colours and AOD: top of `tools/build.py`
- Glide and wake timing: `CFG` in `src/main.lua`

## Credits
Project layout follows ljbatwh/number-park-watchface and sf-yuzifu/Monika;
the packer is from AIR-pixel/miband11-watchface-maker (MIT). Licence: GPL-3.0. Numbers are drawn with Google Sans Flex (OFL).
