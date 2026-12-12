-- Zoom Dial: a huge 12-hour dial seen through a small window.
-- The camera rides along the hour hand, so the hand stays on screen centre
-- and the dial slides under it, 1:1. Pictures and sizes come from
-- require_layout, written by tools/build.py.
local lvgl = require("lvgl")
local dataman = require("dataman")

local L = require_layout
local CFG = {
    W = 212, H = 520,
    STEP_MS = 700,     -- glide for each new minute
    WAKE_MS = 1200,    -- sweep from the full hour (the AOD) when the screen turns on
}
local C = L.dial // 2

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

-- The dial is twelve pictures (one hour each) on one canvas; only the canvas moves.
-- A second, hollow set is the AOD: the Band 11 shows no native AOD under a Lua
-- face, but keeps this face's last frame, so the face draws its own AOD.
local dial = plain(root, { x = 0, y = 0, w = L.dial, h = L.dial, bg_opa = 0 })
local live, aod = {}, {}
for n = 0, 11 do
    local p, q = L.sectors[n + 1], L.aod[n + 1]
    live[n + 1] = lvgl.Image(dial, { x = p[1], y = p[2], src = SCRIPT_PATH .. "s" .. n .. ".png" })
    aod[n + 1] = lvgl.Image(dial, { x = q[1], y = q[2], src = SCRIPT_PATH .. "a" .. n .. ".png" })
    aod[n + 1]:add_flag(lvgl.FLAG.HIDDEN)
end

-- The hand always passes through the screen centre, so it only rotates.
local HW, HL = L.hand[1], L.hand[2]
local hand = lvgl.Image(root, {
    x = CFG.W // 2 - HW // 2, y = CFG.H // 2 - HL // 2,
    src = SCRIPT_PATH .. "hand.png",
})
hand:set { pivot = { x = HW // 2, y = HL // 2 } }

local function round(v) return math.floor(v + 0.5) end

-- Angles are in 1/100 degree: 0..35999.
local shown = 0
local function apply(value)
    shown = value
    local a = math.rad(value / 100)
    dial:set {
        x = round(CFG.W / 2 - C - L.camera * math.sin(a)),
        y = round(CFG.H / 2 - C + L.camera * math.cos(a)),
    }
    hand:set { angle = (value // 10) % 3600 }
end

-- One animation, made once and reused: no timers are created or deleted.
local anim = dial:Anim {
    run = false, start_value = 0, end_value = 1, duration = CFG.STEP_MS,
    repeat_count = 1, path = "ease_in_out",
    exec_cb = function(_, v) apply(v) end,
}

local function glide(target, ms)
    local delta = (target - shown + 18000) % 36000 - 18000   -- shortest way
    if delta == 0 then return end
    anim:set {
        start_value = shown, end_value = shown + delta,
        duration = ms, path = "ease_in_out", run = true,
    }
end

local digits = {}
local LIMIT = { 2, 9, 5, 9 }
local target = nil
local screenOn = true

-- Swap between the live dial (with hand) and the hollow AOD dial (no hand).
local function setAod(on)
    local show, hide = live, aod
    if on then show, hide = aod, live end
    for i = 1, 12 do
        show[i]:clear_flag(lvgl.FLAG.HIDDEN)
        hide[i]:add_flag(lvgl.FLAG.HIDDEN)
    end
    if on then hand:add_flag(lvgl.FLAG.HIDDEN) else hand:clear_flag(lvgl.FLAG.HIDDEN) end
end

-- The AOD rests on the full hour.
local function fullHour() return target - target % 3000 end

local function update()
    local hh, hl, mh, ml = digits[1], digits[2], digits[3], digits[4]
    if not (hh and hl and mh and ml) then return end
    local new = ((hh * 10 + hl) % 12) * 3000 + (mh * 10 + ml) * 50
    if new == target then return end
    local first = target == nil
    target = new
    if not screenOn then
        -- in the AOD only a new hour changes the picture
        if fullHour() ~= shown then apply(fullHour()) end
        return
    end
    if first then apply(new) else glide(new, CFG.STEP_MS) end
end

-- The four digits can arrive one by one (09:59 -> 10:00). Each one just
-- re-aims the same glide from where the hand is, so the last one wins.
for i, key in ipairs { "timeHourHigh", "timeHourLow", "timeMinuteHigh", "timeMinuteLow" } do
    dataman.subscribe(key, dial, function(_, value)
        if type(value) ~= "number" or value < 0 then return end
        local d = value // 256
        if d > LIMIT[i] then return end
        digits[i] = d
        update()
    end)
end

function ScreenStateChangedCB(previous, current, reason)
    if current ~= "ON" then
        if screenOn then
            screenOn = false
            pcall(function() anim:stop() end)
            setAod(true)
            if target then apply(fullHour()) end
        end
    elseif not screenOn or previous ~= "ON" then
        screenOn = true
        setAod(false)
        if target then
            -- the AOD showed the full hour, so start there and sweep to the minute
            apply(fullHour())
            glide(target, CFG.WAKE_MS)
        end
    end
end

apply(0)
