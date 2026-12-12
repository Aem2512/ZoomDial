# Zoom Dial

A zoomed-in, animated hour dial for the Xiaomi Smart Band 11 (212x520).
The hour hand stays on screen centre and the dial moves under it.

Status: tested only in a simulator, not yet on a real band.

## Build
Every push to `main` builds the face on GitHub Actions. Download the
`ZoomDial` artifact and install `ZoomDial.bin` from your phone.

## Change the look
- Sizes and timing: `CFG` in `src/main.lua`
- Hand colour and number size: top of `tools/build.py`

## Credits
Project layout and build flow follow ljbatwh/number-park-watchface and
sf-yuzifu/Monika. Licence: GPL-3.0. Numbers are drawn with Google Sans Flex (OFL).
