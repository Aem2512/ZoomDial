-- Zoom Dial: a huge 12-hour dial seen through a small window.
-- The camera rides along the hour hand, so the hand stays on screen centre
-- and the dial slides under it, 1:1. Pictures and sizes come from
-- require_layout, written by tools/build.py.
local lvgl = require("lvgl")
local dataman = require("dataman")

local L = require_layout
local EXT = L.ext or ".png"      -- ".rle" in builds whose pictures need no PNG decoding
local CFG = {
    W = 212, H = 520,
    STEP_MS = 700,     -- glide for each new minute
    WAKE_MS = 1200,    -- sweep from the full hour (the AOD) when the screen turns on
    SETTLE_MS = 100,   -- wait for all four time digits before gliding
    TAP_MS = 450,      -- longest gap between two taps of one gesture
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
-- The AOD is a separate native screen (tools/repack.py), resting on the full hour.
local dial = plain(root, { x = 0, y = 0, w = L.dial, h = L.dial, bg_opa = 0 })
local secs = {}
for n = 0, 11 do
    local p = L.sectors[n + 1]
    secs[n + 1] = lvgl.Image(dial, { x = p[1], y = p[2], src = SCRIPT_PATH .. "s" .. n .. EXT })
end

-- Zoom Namaz and Zoom Vakit: the prayer names (and Zoom Vakit's ring of dots) lie just
-- outside the dial, so they get their own, slightly larger canvas that moves with the dial.
local V = require_vakit
local ring, RC
if V then
    RC = V.box // 2
    ring = plain(root, { x = 0, y = 0, w = V.box, h = V.box, bg_opa = 0 })
end

-- Hand colour: red, orange, teal, blue, purple, mint, grey, hollow (tools/build.py).
-- Triple tap steps to the next one; the pick is saved in a small file.
local SAVE = { "/data/" .. (L.save or "zoomdial_hand"), SCRIPT_PATH .. "hand.cfg" }
local function loadColor()
    for _, path in ipairs(SAVE) do
        local ok, n = pcall(function()
            local f = io.open(path, "r")
            if not f then return nil end
            local v = tonumber(f:read("l"))
            f:close()
            return v
        end)
        if ok and n and n >= 0 and n < L.hands then return math.floor(n) end
    end
    return L.hand_default
end
local function saveColor(n)
    for _, path in ipairs(SAVE) do
        local ok, done = pcall(function()
            local f = io.open(path, "w")
            if not f then return false end
            f:write(tostring(n))
            f:close()
            return true
        end)
        if ok and done then return end
    end
end
local color = loadColor()

-- The hand always passes through the screen centre, so it only rotates.
local HW, HL = L.hand[1], L.hand[2]
local hand = lvgl.Image(root, {
    x = CFG.W // 2 - HW // 2, y = CFG.H // 2 - HL // 2,
    src = SCRIPT_PATH .. "hand" .. color .. EXT,
})
hand:set { pivot = { x = HW // 2, y = HL // 2 } }

-- Edge fade (L.fade): black at the screen edges, over everything, the hand included.
-- Placed after the prayer layer is filled in below, so it stays on top.
local function addFade()
    for _, f in ipairs(L.fade or {}) do
        lvgl.Image(root, { x = f[1], y = f[2], src = SCRIPT_PATH .. f[3] .. EXT })
    end
end

local function round(v) return math.floor(v + 0.5) end

-- the digital layer (L.dig), made further down
local digitalOn = false
local capLine, capFill, capK, tg, tgOn = nil, nil, 0, {}, {}

-- Angles are in 1/100 degree: 0..35999.
local shown = 0
local function apply(value)
    shown = value
    local a = math.rad(value / 100)
    local x = round(CFG.W / 2 - C - L.camera * math.sin(a))
    local y = round(CFG.H / 2 - C + L.camera * math.cos(a))
    dial:set { x = x, y = y }
    if ring then ring:set { x = x + C - RC, y = y + C - RC } end
    hand:set { angle = (value // 10) % 3600 }
    if digitalOn then
        local ang = (value // 10) % 3600
        capFill:set { angle = ang }
        capLine:set { angle = ang }
        local ra = round((value / 100 - 90 - 90 * capK) * 10) % 3600
        for i = 1, 5 do
            if tgOn[i] then tg[i]:set { angle = ra } end
        end
    end
end

-- Apple-style motion: a critically damped spring (no bounce) starting from rest.
-- It picks up speed within the first tenth, then settles very gently.
-- x(t) = 1 - (1 + w t) e^(-w t), scaled so it ends exactly at 1.
-- LVGL only runs a linear 0..STEPS clock; the curve is ours.
local STEPS = 1024
local SPRING_W = 7.5           -- stiffness: higher = quicker start, longer soft tail
local SPRING_END = 1 - (1 + SPRING_W) * math.exp(-SPRING_W)
local function spring(t)
    if t >= 1 then return 1 end
    return (1 - (1 + SPRING_W * t) * math.exp(-SPRING_W * t)) / SPRING_END
end

local from, delta = 0, 0
local target = nil
local screenOn = true
local pending = false
local waking = false    -- the wake sweep is running
local wakeHour = 0      -- the full hour it started from
-- One animation, made once and reused: no timers are created or deleted.
local anim = dial:Anim {
    run = false, start_value = 0, end_value = STEPS, duration = CFG.STEP_MS,
    repeat_count = 1, path = "linear",
    exec_cb = function(_, v)
        apply(round(from + delta * spring(v / STEPS)))
        if v >= STEPS then waking = false end
    end,
}

local function glide(target, ms)
    local d = (target - shown + 18000) % 36000 - 18000   -- shortest way
    if d == 0 then waking = false; return end
    from, delta = shown, d                                -- a new glide starts from where the hand is
    anim:set {
        start_value = 0, end_value = STEPS,
        duration = ms, path = "linear", run = true,
    }
end

-- The band sends the four digits one by one (10:19 -> 10:20 can pass 10:29
-- or 10:10 on the way). Wait until they stop changing, then glide once.
-- Also an animation, made once and reused, so still no timers.
local refreshVakit = function() end    -- Zoom Namaz sets it below
local nextLeft, nextIdx, nextAt = nil, nil, nil   -- minutes left, which time, and when (minutes)
local toggleLeftMode = function() end
local toggleBottom = function() end
local addDigitalTop = function() end
local setDigital = function() end
local startDigital = function() end
local settle = dial:Anim {
    run = false, start_value = 0, end_value = 1, duration = CFG.SETTLE_MS,
    repeat_count = 1, path = "linear",
    exec_cb = function(_, v)
        if v >= 1 and pending then
            pending = false
            if not screenOn then return end
            refreshVakit()
            if waking then
                -- The band sends the time a moment after waking when the screen
                -- was off long: aim the same wake sweep at it, at wake speed
                -- (the hour too, if it changed while asleep).
                local h = target - target % 3000
                if h ~= wakeHour then wakeHour = h; apply(h) end
                glide(target, CFG.WAKE_MS)
            else
                glide(target, CFG.STEP_MS)
            end
        end
    end,
}

local digits = {}
local LIMIT = { 2, 9, 5, 9 }

-- Test builds (L.test): the face's own clock, not synced to the band's: one tap
-- moves it an hour on, two taps 10 minutes on, three taps an hour back.
-- shift is in minutes, within -12..+12 hours.
local shift = 0
local function nowHM()
    local hh, hl, mh, ml = digits[1], digits[2], digits[3], digits[4]
    if not (hh and hl and mh and ml) then return nil end
    local t = ((hh * 10 + hl) * 60 + mh * 10 + ml + shift) % 1440
    return t // 60, t % 60
end

-- The AOD rests on the full hour.
local function fullHour() return target - target % 3000 end

local function update()
    local h, m = nowHM()
    if not h then return end
    local new = (h % 12) * 3000 + m * 50
    if new == target then return end
    local first = target == nil
    target = new
    if not screenOn then return end      -- nothing is drawn while the screen is off
    if first then apply(new); refreshVakit(); return end
    pending = true
    settle:set { start_value = 0, end_value = 1, duration = CFG.SETTLE_MS, path = "linear", run = true }
end

for i, key in ipairs { "timeHourHigh", "timeHourLow", "timeMinuteHigh", "timeMinuteLow" } do
    dataman.subscribe(key, dial, function(_, value)
        if type(value) ~= "number" or value < 0 then return end
        local d = value // 256
        if d > LIMIT[i] then return end
        digits[i] = d
        update()
    end)
end

-- Prayer times (Zoom Namaz, Zoom Vakit): today's row of the Türkiye Takvimi table
-- (tools/vakit.py), shown for the next 12 hours (from BEHIND minutes ago), so no time
-- shows twice on the 12-hour dial. Nothing is calculated, only looked up.
-- Both put the names just outside the dial at the exact times. Then:
--   style "dial" (Zoom Namaz): the dial's own 10-minute dots take the colour of their span;
--   style "ring" (Zoom Vakit): an outer ring, a white dot at each time and small
--   coloured dots between times.
if V and V.style ~= "ring2" then
    local HIDDEN = lvgl.FLAG.HIDDEN
    local RING = V.style == "ring"
    local BASE = os.time { year = V.base[1], month = V.base[2], day = V.base[3], hour = 12 }
    local DW, DH = V.dot[1], V.dot[2]
    local function show(o, on)
        if on then o:clear_flag(HIDDEN) else o:add_flag(HIDDEN) end
    end
    local function hidden(parent, src)
        local o = lvgl.Image(parent, { x = 0, y = 0, src = SCRIPT_PATH .. src })
        o:add_flag(HIDDEN)
        return o
    end
    -- top-left for a picture of size w x h centred at minute m of the turn, radius r
    local function at(c, m, r, w, h)
        local a = math.rad((m % 720) * 0.5)
        return round(c + r * math.sin(a) - w / 2), round(c - r * math.cos(a) - h / 2)
    end

    local covers, smalls, marks = {}, {}, {}
    if RING then
        -- under the names: the small dots, then the white dots at the times
        for i = 1, V.pool do smalls[i] = { obj = hidden(ring, "vd0" .. EXT), color = 0 } end
        for i = 1, V.n do marks[i] = hidden(ring, "vm" .. EXT) end
    else
        -- one coloured cover per dial dot (:10 to :50 of every hour), fixed on the dial
        for h = 0, 11 do
            for k = 1, 5 do
                local m12 = h * 60 + k * 10
                local o = hidden(dial, "vd0" .. EXT)
                local x, y = at(C, m12, V.dot_r, DW, DH)
                o:set { x = x, y = y }
                covers[#covers + 1] = { obj = o, m12 = m12, color = 0 }
            end
        end
    end

    local names, nameIn = {}, {}
    for i = 1, V.n do
        -- Zoom Vakit: names (and their dots) are white until their time enters
        names[i] = hidden(ring, (RING and "vw" or "v") .. (i - 1) .. EXT)
        names[i]:set { pivot = { x = V.labels[i][1] // 2, y = V.labels[i][2] // 2 } }
    end

    -- the times of day k (days from V.base), in minutes from midnight
    local function times(k)
        if k < 0 or k >= V.days then return nil end
        local t, o = {}, k * V.n * 4
        for i = 1, V.n do
            local s = o + (i - 1) * 4
            t[i] = tonumber(V.data:sub(s + 1, s + 2)) * 60 + tonumber(V.data:sub(s + 3, s + 4))
        end
        return t
    end

    -- Today's date from the system clock, checked against the hour the face shows
    -- (in case the clock runs in another time zone).
    local function today(hour)
        local now = os.time()
        local t = os.date("*t", now)
        local dh = (hour - t.hour) % 24
        if dh > 12 then dh = dh - 24 end
        if dh ~= 0 then t = os.date("*t", now + dh * 3600) end
        local noon = os.time { year = t.year, month = t.month, day = t.day, hour = 12 }
        return math.floor((noon - BASE) / 86400 + 0.5)
    end

    -- Dial dots: a kerahat starts on the dot at or before its time (early) and wins;
    -- a prayer span starts on the dot at or after its time (late).
    local function colorAt(t, spans)
        local hit = nil
        for _, s in ipairs(spans) do
            local a, e = s[1], s[2]
            if s[4] == 1 then
                if t >= a - a % 10 and t < e then return s[3] end
            elseif hit == nil and t >= a + (-a) % 10 and t < e then
                hit = s[3]
            end
        end
        return hit
    end

    local function setColor(c, col)
        if col ~= c.color then
            c.color = col
            c.obj:set { src = SCRIPT_PATH .. "vd" .. col .. EXT }
        end
    end

    local last = nil
    local function refresh(hour, minute)
        local now = hour * 60 + minute
        local day = today(hour)
        local lo, hi = now - V.behind, now + 720 - V.behind
        local ev, spans = {}, {}
        for k = -1, 1 do
            local t = times(day + k)
            if t then
                for i = 1, V.n do
                    local m = k * 1440 + t[i]
                    if m >= lo and m < hi then ev[i] = m end
                end
                for _, s in ipairs(V.spans) do
                    spans[#spans + 1] = { k * 1440 + t[s[1]], k * 1440 + t[s[2]], s[3], s[4] }
                end
            end
        end
        local key = {}
        for i = 1, V.n do
            key[i] = ev[i] and ((ev[i] % 720) .. ((RING and ev[i] <= now) and "e" or "")) or "-"
        end
        local dm, dc = {}, {}
        if RING then
            -- small dots every STEP minutes between two times, inside the window
            for _, s in ipairs(spans) do
                local m = s[1] + V.step
                while m < s[2] - V.step / 2 and #dm < V.pool do
                    if m >= lo and m < hi then
                        local j = #dm + 1
                        dm[j], dc[j] = m % 720, s[3]
                    end
                    m = m + V.step
                end
            end
            key[#key + 1] = table.concat(dm, ",")
        else
            for i, c in ipairs(covers) do
                dc[i] = colorAt(lo + (c.m12 - lo) % 720, spans) or "-"
            end
            key[#key + 1] = table.concat(dc, ",")
        end
        -- only touch the objects when what the face shows changes
        key = table.concat(key, ",")
        if key == last then return end
        last = key

        if RING then
            for i, c in ipairs(smalls) do
                show(c.obj, dm[i])
                if dm[i] then
                    setColor(c, dc[i])
                    local x, y = at(RC, dm[i], V.ring, DW, DH)
                    c.obj:set { x = x, y = y }
                end
            end
        else
            for i, c in ipairs(covers) do
                show(c.obj, dc[i] ~= "-")
                if dc[i] ~= "-" then setColor(c, dc[i]) end
            end
        end
        for i = 1, V.n do
            local m = ev[i]
            show(names[i], m)
            if RING then show(marks[i], m) end
            if m and RING then
                -- white until the time enters, then the time's colour
                local entered = m <= now
                if entered ~= nameIn[i] then
                    nameIn[i] = entered
                    names[i]:set { src = SCRIPT_PATH .. (entered and "v" or "vw") .. (i - 1) .. EXT }
                    names[i]:set { pivot = { x = V.labels[i][1] // 2, y = V.labels[i][2] // 2 } }
                    marks[i]:set { src = SCRIPT_PATH .. (entered and ("vmc" .. V.mark_color[i]) or "vm") .. EXT }
                end
            end
            if m then
                local x, y = at(RC, m, V.label_r, V.labels[i][1], V.labels[i][2])
                names[i]:set { x = x, y = y }
                -- names run along the ring, never upside down
                local deg = (m % 720) * 0.5
                if deg > 90 and deg < 270 then deg = deg - 180 end
                names[i]:set { angle = round(deg * 10) % 3600 }
                if RING then
                    local mx, my = at(RC, m, V.ring, V.mark[1], V.mark[2])
                    marks[i]:set { x = mx, y = my }
                end
            end
        end
    end

    refreshVakit = function()
        local h, m = nowHM()
        if not h then return end
        pcall(refresh, h, m)
    end
end

-- Zoom Vakit test look (style "ring2", tools/vakit2.py): dots fade from one time's
-- colour to the next (kerahat spans red), fade to black after İşrak and Yatsı.
-- Names and their dots are white until their time enters. V.chunk > 0 draws that
-- many dots as one picture; V.names = false and V.step = 0 leave names or dots out
-- (the speed tests).
if V and V.style == "ring2" then
    local HIDDEN = lvgl.FLAG.HIDDEN
    local BASE = os.time { year = V.base[1], month = V.base[2], day = V.base[3], hour = 12 }
    local DW, DH = V.dot[1], V.dot[2]
    local function show(o, on)
        if on then o:clear_flag(HIDDEN) else o:add_flag(HIDDEN) end
    end
    local function hidden(src)
        local o = lvgl.Image(ring, { x = 0, y = 0, src = SCRIPT_PATH .. src })
        o:add_flag(HIDDEN)
        return o
    end
    local function at(m, r, w, h)
        local a = math.rad((m % 720) * 0.5)
        return round(RC + r * math.sin(a) - w / 2), round(RC - r * math.cos(a) - h / 2)
    end

    -- under the names: chunks, single dots, then the dots at the times
    local chunks, dots, marks, names, state = {}, {}, {}, {}, {}
    local CW, CH = V.chunk_size[1], V.chunk_size[2]
    for i = 1, V.cpool do
        local o = hidden("vk0" .. EXT)
        o:set { pivot = { x = V.chunk_pivot[1], y = V.chunk_pivot[2] } }
        chunks[i] = { obj = o, color = 0 }
    end
    for i = 1, V.pool do dots[i] = { obj = hidden("vd0" .. EXT), color = 0 } end
    for i = 1, V.n do marks[i] = hidden("vm" .. EXT) end
    if V.names then
        for i = 1, V.n do
            names[i] = hidden("vw" .. (i - 1) .. EXT)
            names[i]:set { pivot = { x = V.labels[i][1] // 2, y = V.labels[i][2] // 2 } }
        end
    end

    -- V.enc == 2: each time is 2 characters of V.alph, the minute of the day in base 64
    local IDX = {}
    if V.alph then for i = 1, #V.alph do IDX[V.alph:byte(i)] = i - 1 end end
    local function times(k)
        if k < 0 or k >= V.days then return nil end
        local t = {}
        if V.enc == 2 then
            local o = k * V.n * 2
            for i = 1, V.n do
                local s = o + (i - 1) * 2
                t[i] = IDX[V.data:byte(s + 1)] * 64 + IDX[V.data:byte(s + 2)]
            end
            return t
        end
        local o = k * V.n * 4
        for i = 1, V.n do
            local s = o + (i - 1) * 4
            t[i] = tonumber(V.data:sub(s + 1, s + 2)) * 60 + tonumber(V.data:sub(s + 3, s + 4))
        end
        return t
    end
    local function today(hour)
        local now = os.time()
        local t = os.date("*t", now)
        local dh = (hour - t.hour) % 24
        if dh > 12 then dh = dh - 24 end
        if dh ~= 0 then t = os.date("*t", now + dh * 3600) end
        local noon = os.time { year = t.year, month = t.month, day = t.day, hour = 12 }
        return math.floor((noon - BASE) / 86400 + 0.5)
    end
    local function setSrc(c, prefix, col)
        if col ~= c.color then
            c.color = col
            c.obj:set { src = SCRIPT_PATH .. prefix .. col .. EXT }
        end
    end

    local last = nil
    local function refresh(hour, minute)
        local now = hour * 60 + minute
        local day = today(hour)
        local lo, hi = now - V.behind, now + 720 - V.behind
        local ev, dm, dc, cm, cc = {}, {}, {}, {}, {}
        local step, Q = V.step, V.q
        for k = -1, 1 do
            local t = times(day + k)
            if t then
                for i = 1, V.n do
                    local m = k * 1440 + t[i]
                    if m >= lo and m < hi then ev[i] = m end
                end
                for _, sp in ipairs(step > 0 and V.spans2 or {}) do
                    -- this span's dots, evenly spaced: between two times at equal gaps
                    -- from both; a fade (3 out, 4 in) fills V.fade minutes
                    local kind, ta = sp[3], k * 1440 + t[sp[1]]
                    local run = {}
                    local function add(m, f)
                        local c = 0
                        if kind ~= 2 then c = sp[4] + math.min(Q - 1, math.floor(f * Q)) end
                        run[#run + 1] = { m, c }
                    end
                    if kind == 3 or kind == 4 then
                        local n = math.max(1, math.floor(V.fade / step + 0.5))
                        for j = 1, n do
                            if kind == 3 then add(ta + V.fade * j / n, j / n)
                            else add(ta - V.fade + V.fade * (j - 1) / n, (j - 1) / n) end
                        end
                    else
                        local tb = k * 1440 + t[sp[2]]
                        local n = math.max(0, math.floor((tb - ta) / step + 0.5) - 1)
                        for j = 1, n do add(ta + (tb - ta) * j / (n + 1), j / (n + 1)) end
                    end
                    local j = 1
                    while j <= #run do
                        if V.chunk > 0 and j + V.chunk - 1 <= #run then
                            local mid = run[j + V.chunk // 2]
                            if mid[1] >= lo and mid[1] < hi and #cm < V.cpool then
                                local n = #cm + 1
                                cm[n], cc[n] = mid[1], mid[2]
                            end
                            j = j + V.chunk
                        else
                            local d = run[j]
                            if d[1] >= lo and d[1] < hi and #dm < V.pool then
                                local n = #dm + 1
                                dm[n], dc[n] = d[1], d[2]
                            end
                            j = j + 1
                        end
                    end
                end
            end
        end
        do
            local t0, t1 = times(day), times(day + 1)
            if t0 then
                local nx, ni = nil, nil
                for i = 1, V.n do
                    if t0[i] > now then nx, ni = t0[i], i; break end
                end
                if not nx and t1 then nx, ni = t1[1] + 1440, 1 end
                if nx then nextLeft, nextIdx, nextAt = nx - now, ni, nx end
            end
        end
        local key = {}
        for i = 1, V.n do key[i] = ev[i] and ((ev[i] % 720) .. (ev[i] <= now and "e" or "")) or "-" end
        key = table.concat(key, ",") .. "|" .. table.concat(dm, ",") .. "|" .. table.concat(cm, ",")
        if key == last then return end
        last = key

        for i, c in ipairs(chunks) do
            show(c.obj, cm[i])
            if cm[i] then
                setSrc(c, "vk", cc[i])
                local mid = cm[i]
                local a = math.rad((mid % 720) * 0.5)
                c.obj:set {
                    x = round(RC + V.ring * math.sin(a) - V.chunk_pivot[1]),
                    y = round(RC - V.ring * math.cos(a) - V.chunk_pivot[2]),
                    angle = round((mid % 720) * 5) % 3600,
                }
            end
        end
        for i, c in ipairs(dots) do
            show(c.obj, dm[i])
            if dm[i] then
                setSrc(c, "vd", dc[i])
                local x, y = at(dm[i], V.ring, DW, DH)
                c.obj:set { x = x, y = y }
            end
        end
        for i = 1, V.n do
            local m = ev[i]
            show(marks[i], m)
            if names[i] then show(names[i], m) end
            if m then
                local entered = m <= now
                if entered ~= state[i] then
                    state[i] = entered
                    marks[i]:set { src = SCRIPT_PATH .. (entered and ("vmc" .. V.mark_color[i]) or "vm") .. EXT }
                    if names[i] then
                        names[i]:set { src = SCRIPT_PATH .. (entered and "v" or "vw") .. (i - 1) .. EXT }
                        names[i]:set { pivot = { x = V.labels[i][1] // 2, y = V.labels[i][2] // 2 } }
                    end
                end
                local mx, my = at(m, V.ring, V.mark[1], V.mark[2])
                marks[i]:set { x = mx, y = my }
                if names[i] then
                    local x, y = at(m, V.label_r, V.labels[i][1], V.labels[i][2])
                    local deg = (m % 720) * 0.5
                    if deg > 90 and deg < 270 then deg = deg - 180 end
                    names[i]:set { x = x, y = y, angle = round(deg * 10) % 3600 }
                end
            end
        end
    end

    refreshVakit = function()
        local h, m = nowHM()
        if not h then return end
        pcall(refresh, h, m)
    end
end


-- Digital layer (L.dig: Zoom Vakit test, tools/digital.py). On: no dial numbers, the hand
-- opens into a capsule with the time inside (turning with the hand), and at the bottom
-- the time left to the next prayer time and its name, over a deeper bottom fade.
-- Test builds switch it with 4 taps, others with 2; the choice is saved.
local DG = L.dig
if DG then
    local HIDDEN = lvgl.FLAG.HIDDEN
    local function show(o, on)
        if on then o:clear_flag(HIDDEN) else o:add_flag(HIDDEN) end
    end
    local function img(src, x, y)
        local o = lvgl.Image(root, { x = x or 0, y = y or 0, src = SCRIPT_PATH .. src .. EXT })
        o:add_flag(HIDDEN)
        return o
    end
    local CW, CH = DG.cap[1], DG.cap[2]
    capFill = img("cf", CFG.W // 2 - CW // 2, CFG.H // 2 - CH // 2)
    capLine = img("co" .. color, CFG.W // 2 - CW // 2, CFG.H // 2 - CH // 2)
    capFill:set { pivot = { x = CW // 2, y = CH // 2 } }
    capLine:set { pivot = { x = CW // 2, y = CH // 2 } }
    for i = 1, 5 do tg[i] = img("td0"); tgOn[i] = false end
    local fadeN, fadeD, left, nameObj = {}, {}, {}, nil
    local topObj, lastTop = {}, nil            -- the real time along the top (DG.top)
    local lastText, lastLeft = nil, nil
    local bottomOn, plusMode = true, false     -- bottom text shown; "+01:24" instead of "17:46"

    local DSAVE = { "/data/" .. (L.save or "zoomdial_hand") .. "_dig", SCRIPT_PATH .. "dig.cfg" }
    local function loadDig()
        for _, path in ipairs(DSAVE) do
            local ok, v = pcall(function()
                local f = io.open(path, "r")
                if not f then return nil end
                local s = f:read("l")
                f:close()
                return s
            end)
            if ok and v then
                bottomOn = v:sub(2, 2) ~= "0"
                plusMode = v:sub(3, 3) == "1"
                return v:sub(1, 1) ~= "0"
            end
        end
        return true
    end
    local function saveDig(on)
        for _, path in ipairs(DSAVE) do
            local ok, done = pcall(function()
                local f = io.open(path, "w")
                if not f then return false end
                f:write((on and "1" or "0") .. (bottomOn and "1" or "0") .. (plusMode and "1" or "0"))
                f:close()
                return true
            end)
            if ok and done then return end
        end
    end

    -- Digits along a round end of the screen (same centre as the screen's curve), centred by
    -- what is visible, each leaning with the curve. a: DG.left or DG.top.
    local function arc(objs, prefix, list, a, atTop)
        local R, total = CFG.W / 2, a.gap * (#list - 1)
        for _, g in ipairs(list) do total = total + a.w[g + 1] end
        local pos = -total / 2
        for i, g in ipairs(list) do
            local w = a.w[g + 1]
            local ang = (pos + w / 2) / a.r
            pos = pos + w + a.gap
            local x = R + a.r * math.sin(ang)
            local y = atTop and (R - a.r * math.cos(ang)) or (CFG.H - R + a.r * math.cos(ang))
            objs[i]:set { src = SCRIPT_PATH .. prefix .. g .. EXT,
                x = math.floor(x - a.cw / 2 + 0.5), y = math.floor(y - a.ch / 2 + 0.5) }
            objs[i]:set { pivot = { x = a.cw // 2, y = a.ch // 2 },
                angle = math.floor(math.deg(atTop and ang or -ang) * 10 + 0.5) % 3600 }
        end
    end

    -- The time in the capsule: its layout (one line along the capsule, or two across it)
    -- comes from where the hand will stop, so it never flips during a sweep.
    local function syncTime()
        if not digitalOn or not target then return end
        local h, m = nowHM()
        if not h then return end
        local k = math.floor((target / 100 - 90) / 90 + 0.5)
        capK = k
        local key = (h * 100 + m) .. ":" .. (k % 2)
        if key == lastText then apply(shown); return end
        lastText = key
        local d = { h // 10, h % 10, m // 10, m % 10 }
        if k % 2 == 0 then
            local srcs = { d[1], d[2], 10, d[3], d[4] }
            for i = 1, 5 do
                local s = DG.one[i]
                tg[i]:set { src = SCRIPT_PATH .. "td" .. srcs[i] .. EXT, x = s[1], y = s[2] }
                tg[i]:set { pivot = { x = s[3], y = s[4] } }
                tgOn[i] = true
                show(tg[i], true)
            end
        else
            for i = 1, 4 do
                local s = DG.two[i]
                tg[i]:set { src = SCRIPT_PATH .. "td" .. d[i] .. EXT, x = s[1], y = s[2] }
                tg[i]:set { pivot = { x = s[3], y = s[4] } }
                tgOn[i] = true
                show(tg[i], true)
            end
            tgOn[5] = false
            show(tg[5], false)
        end
        apply(shown)
    end

    -- Time left to the next prayer time, in its colour, and its name.
    -- the deeper bottom fade goes with the bottom text
    local function syncFade()
        for _, o in ipairs(fadeN) do show(o, not bottomOn) end
        for _, o in ipairs(fadeD) do show(o, bottomOn) end
    end

    local function syncLeft()
        if not left[1] then return end
        -- the bottom text does not depend on the digital layer (4 taps); 3 taps hide it
        local on = bottomOn and nextLeft ~= nil
        for i = 1, 6 do show(left[i], false) end
        show(nameObj, on)
        if not on then lastLeft = nil; return end
        local key = nextLeft .. ":" .. nextIdx .. ":" .. tostring(plusMode)
        local c = DG.name_color[nextIdx]
        local d
        if plusMode then
            local hh, mm = nextLeft // 60, nextLeft % 60
            d = { 11, hh // 10, hh % 10, 10, mm // 10, mm % 10 }
        else
            local at = nextAt % 1440
            local hh, mm = at // 60, at % 60
            d = { hh // 10, hh % 10, 10, mm // 10, mm % 10 }
        end
        if key ~= lastLeft then arc(left, "bd" .. c .. "_", d, DG.left, false) end
        for i = 1, #d do show(left[i], true) end
        if key ~= lastLeft then
            local p = DG.names[nextIdx]
            nameObj:set { src = SCRIPT_PATH .. "bn" .. (nextIdx - 1) .. EXT, x = p[1], y = p[2] }
        end
        lastLeft = key
    end

    -- the fades and the bottom text, on top of everything (made after the prayer layer)
    addDigitalTop = function()
        for _, f in ipairs(DG.fade_n) do fadeN[#fadeN + 1] = img(f[3], f[1], f[2]) end
        for _, f in ipairs(DG.fade_d) do fadeD[#fadeD + 1] = img(f[3], f[1], f[2]) end
        for i = 1, 6 do left[i] = img("bd0_0") end
        nameObj = img("bn0")
        if DG.top then
            for i = 1, 5 do
                topObj[i] = img("tt0")               -- shown once placed (syncTop)
            end
        end
    end

    setDigital = function(on)
        digitalOn = on
        for n = 1, 12 do
            local p = on and DG.sectors[n] or L.sectors[n]
            secs[n]:set { src = SCRIPT_PATH .. (on and "sn" or "s") .. (n - 1) .. EXT, x = p[1], y = p[2] }
        end
        hand:set { src = SCRIPT_PATH .. (on and "hg" or "hand") .. color .. EXT }
        hand:set { pivot = { x = HW // 2, y = HL // 2 }, angle = (shown // 10) % 3600 }
        capLine:set { src = SCRIPT_PATH .. "co" .. color .. EXT }
        capLine:set { pivot = { x = CW // 2, y = CH // 2 } }
        show(capFill, on)
        show(capLine, on)
        for i = 1, 5 do show(tg[i], on and tgOn[i]) end
        syncFade()
        lastText, lastLeft = nil, nil
        saveDig(on)
        syncTime()
        syncLeft()
        apply(shown)
    end
    startDigital = function() setDigital(loadDig()) end
    toggleBottom = function()
        bottomOn = not bottomOn
        saveDig(digitalOn)
        syncFade()
        syncLeft()
    end
    toggleLeftMode = function()
        plusMode = not plusMode
        saveDig(digitalOn)
        syncLeft()
    end

    -- the real time along the top: always shown, whatever the taps
    local function syncTop()
        if not topObj[1] then return end
        local h, m = nowHM()
        if not h then return end
        local key = h * 100 + m
        if key == lastTop then return end
        lastTop = key
        arc(topObj, "tt", { h // 10, h % 10, 10, m // 10, m % 10 }, DG.top, true)
        for i = 1, 5 do show(topObj[i], true) end
    end

    local baseRefresh = refreshVakit
    refreshVakit = function()
        baseRefresh()
        syncTime()
        syncLeft()
        syncTop()
    end
end

-- Triple tap: three taps, each within TAP_MS of the one before.
-- A see-through layer on top takes the taps; an animation (made once) times the gap.
local taps = 0
local function shiftMinutes(dm)
    shift = (shift + dm + 720) % 1440 - 720
    local h, m = nowHM()
    if not h then return end
    target = (h % 12) * 3000 + m * 50
    if screenOn then
        refreshVakit()
        glide(target, CFG.WAKE_MS)
    end
end
local function nextColor()
    color = (color + 1) % L.hands
    hand:set { src = SCRIPT_PATH .. (digitalOn and "hg" or "hand") .. color .. EXT }
    if capLine then
        capLine:set { src = SCRIPT_PATH .. "co" .. color .. EXT }
        capLine:set { pivot = { x = L.dig.cap[1] // 2, y = L.dig.cap[2] // 2 } }
    end
    hand:set { pivot = { x = HW // 2, y = HL // 2 }, angle = (shown // 10) % 3600 }
    saveColor(color)
end
local tapWindow = dial:Anim {
    run = false, start_value = 0, end_value = 1, duration = CFG.TAP_MS,
    repeat_count = 1, path = "linear",
    exec_cb = function(_, v)
        if v < 1 then return end
        local n = taps
        taps = 0
        -- the digital Zoom Vakit: 1 hand colour, 2 next time / time left,
        -- 3 bottom text on/off, 4 digital layer on/off
        if L.dig and not L.test then
            if n == 1 then nextColor()
            elseif n == 2 then toggleLeftMode()
            elseif n == 3 then toggleBottom()
            elseif n >= 4 then setDigital(not digitalOn) end
            return
        end
        if L.test and n == 1 then shiftMinutes(60) end
        if L.test and n == 2 then shiftMinutes(10) end
        if L.test and n == 3 then shiftMinutes(-60) end
    end,
}
addFade()
addDigitalTop()
startDigital()
local touch = plain(root, { x = 0, y = 0, w = CFG.W, h = CFG.H, bg_opa = 0 })
touch:onClicked(function()
    taps = taps + 1
    if taps >= 3 and not L.test and not L.dig then
        taps = 0
        pcall(function() tapWindow:stop() end)
        nextColor()
        return
    end
    tapWindow:set { start_value = 0, end_value = 1, duration = CFG.TAP_MS, path = "linear", run = true }
end)

function ScreenStateChangedCB(previous, current, reason)
    if current ~= "ON" then
        if screenOn then
            screenOn = false
            pending = false
            waking = false
            pcall(function() anim:stop() end)
            pcall(function() settle:stop() end)
        end
    elseif not screenOn or previous ~= "ON" then
        screenOn = true
        if target then
            -- the AOD showed the full hour, so start there and sweep to the minute
            waking = true
            wakeHour = fullHour()
            apply(wakeHour)
            refreshVakit()
            glide(target, CFG.WAKE_MS)
        end
    end
end

apply(0)
