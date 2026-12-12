# Zoom Dial

A zoomed-in, animated hour dial for the Xiaomi Smart Band 11 (212x520).
The hour hand stays on screen centre and the dial moves under it.

Status: **do not install Zoom Dial builds.** Both made a Band 11 restart and the
cause is not known yet.

## Build
The workflow currently builds only test 1 (`tools/build_test1.py`): a still face
with a tiny AOD and no animation. Download the `AodTest` artifact and install
`AodTest.bin`.

## Change the look
- Sizes and timing: `CFG` in `src/main.lua`; the AOD geometry is in `tools/build.py`
- Hand colour and number size: top of `tools/build.py`

## Credits
Project layout and build flow follow ljbatwh/number-park-watchface and
sf-yuzifu/Monika. Licence: GPL-3.0. Numbers are drawn with Google Sans Flex (OFL).
