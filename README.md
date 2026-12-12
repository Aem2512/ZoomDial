# Zoom Dial

A zoomed-in, animated hour dial for the Xiaomi Smart Band 11 (212x520).
The hour hand stays on screen centre and the dial moves under it.

Inspired by a zoomed Pixel Watch dial: hour lines and upright numbers on a
huge circle, one hand from edge to edge. No digital clock.

- Live face (Lua): the dial glides 1:1 with the hand every minute. On wake it
  sweeps from the full hour (what the AOD shows) to the exact time.
- AOD (native, no Lua): the same view resting on the full hour, dimmed, built
  from four 212x130 picture lists chosen by the hour, like the AOD test that
  worked on the band.
- Nothing is drawn while the screen is off, and no timers are made or deleted.

## Build
The workflow builds `tools/build.py`. Download the `ZoomDial` artifact and
install `ZoomDial.bin` with the Mi Band 11 watch faces app.

## Change the look
- Dial geometry, colours and AOD: top of `tools/build.py`
- Glide and wake timing: `CFG` in `src/main.lua`

## Credits
Project layout and build flow follow ljbatwh/number-park-watchface and
sf-yuzifu/Monika. Licence: GPL-3.0. Numbers are drawn with Google Sans Flex (OFL).
