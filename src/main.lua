-- Zoom Dial: a huge 12-hour dial seen through a small window.
-- The camera rides along the hour hand, so the hand stays on screen centre
-- and the dial slides under it, 1:1.
local lvgl = require("lvgl")
local dataman = require("dataman")

local CFG = {
    W = 212, H = 520,
    DIAL = 760,        -- size of the dial canvas (px)
    CAMERA_R = 225,    -- distance from dial centre to screen centre
    NUMBER_R = 190,
    MARK_R = 251,      -- hour lines and dots are centred on this radius
    HAND_LEN = 640,    -- longer than the screen diagonal: edge to edge
    HAND_W = 8,        -- hand image width, the drawn line is narrower
    STEP_MS = 700,     -- glide for each new minute
    WAKE_MS = 1200,    -- sweep from the full hour when the screen turns on
}
local C = CFG.DIAL // 2

local function img(name) return SCRIPT_PATH .. name end

local function plain(parent, props)
    props.border_width = 0
    props.pad_all = 0
    props.radius = 0
    local o = lvgl.Object(parent, props)
    o:clear_flag(lvgl.FLAG.SCROLLABLE)
    o:add_flag(lvgl.FLAG.EVENT_BUBBLE)
    return o
end

local root = plain(nil, {
    w = lvgl.HOR_RES(), h = lvgl.VER_RES(),
    bg_color = "#000000", bg_opa = lvgl.OPA(100),
})

-- Everything on the dial is a child of one canvas; only the canvas moves.
local dial = plain(root, { x = 0, y = 0, w = CFG.DIAL, h = CFG.DIAL, bg_opa = 0 })

local function round(v) return math.floor(v + 0.5) end

-- Place an image of size w*h centred at radius r, angle deg (clockwise from 12).
local function place(name, w, h, r, deg)
    local a = math.rad(deg)
    lvgl.Image(dial, {
        x = round(C + r * math.sin(a) - w / 2),
        y = round(C - r * math.cos(a) - h / 2),
        src = img(name),
    })
end

local SIZES = require_sizes
for i = 0, 35 do          -- every 10 degrees: a line on the hour, dots between
    local s = SIZES["t" .. i]
    place("t" .. i .. ".png", s[1], s[2], CFG.MARK_R, i * 10)
end
for n = 1, 12 do
    local s = SIZES["n" .. n]
    place("n" .. n .. ".png", s[1], s[2], CFG.NUMBER_R, n * 30)
end

-- The hand always passes through the screen centre, so it only rotates.
local hand = lvgl.Image(root, {
    x = CFG.W // 2 - CFG.HAND_W // 2,
    y = CFG.H // 2 - CFG.HAND_LEN // 2,
    src = img("hand.png"),
})
hand:set { pivot = { x = CFG.HAND_W // 2, y = CFG.HAND_LEN // 2 } }

-- Angles are in 1/100 degree: 0..35999.
local shown = 0

-- One function moves camera and hand together.
local function apply(value)
    shown = value
    local a = math.rad(value / 100)
    dial:set {
        x = round(CFG.W / 2 - C - CFG.CAMERA_R * math.sin(a)),
        y = round(CFG.H / 2 - C + CFG.CAMERA_R * math.cos(a)),
    }
    hand:set { angle = (value // 10) % 3600 }
end

local anim = dial:Anim {
    run = false, start_value = 0, end_value = 1, duration = CFG.STEP_MS,
    repeat_count = 1, path = "ease_in_out",
    exec_cb = function(_, v) apply(v) end,
}

local function glide(target, ms, path)
    local delta = (target - shown + 18000) % 36000 - 18000   -- shortest way
    if delta == 0 then return end
    anim:set {
        start_value = shown, end_value = shown + delta,
        duration = ms, path = path, run = true,
    }
end

local digits = {}
local target, pending = nil, nil
local screenOn = true

-- The AOD shows the dial resting on the full hour, so wake starts from there.
local function hourAngle() return target - target % 3000 end

local function rest()
    pcall(function() anim:stop() end)
    apply(hourAngle())
end

local function retarget()
    pending = nil
    local hh, hl, mh, ml = digits[1], digits[2], digits[3], digits[4]
    if not (hh and hl and mh and ml) then return end
    local hour, minute = (hh * 10 + hl) % 12, mh * 10 + ml
    local new = hour * 3000 + minute * 50
    if target == nil then
        target = new
        apply(new)
    elseif new ~= target then
        target = new
        if screenOn then glide(new, CFG.STEP_MS, "ease_in_out") else rest() end
    end
end

-- The four time digits arrive one by one; wait a moment so 09:59 -> 10:00
-- is handled as one change.
local function schedule()
    if pending then pcall(function() pending:delete() end) end
    pending = lvgl.Timer { period = 30, repeat_count = 1, cb = retarget }
end

function ScreenStateChangedCB(previous, current, reason)
    screenOn = (current == "ON")
    if not target then return end
    if not screenOn then
        rest()      -- already in place for the next wake, so nothing flashes
    elseif previous ~= "ON" then
        apply(hourAngle())
        glide(target, CFG.WAKE_MS, "ease_in_out")
    end
end

apply(0)
for i, key in ipairs { "timeHourHigh", "timeHourLow", "timeMinuteHigh", "timeMinuteLow" } do
    dataman.subscribe(key, dial, function(_, value)
        digits[i] = value // 256
        schedule()
    end)
end
