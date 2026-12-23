// Zoom Dial and Zoom Vakit Clock for the Xiaomi Smart Band 7 (Zepp OS 1.0), after src/main.lua.
// Everything stays inside this block: the band may run the script more than once in the same place, and a name
// defined outside could then not be defined again, which leaves the screen black.
try {
  (() => {
/*DATA*/    // L (layout), V (prayer times, or null) and D (digital layer, or null) are written here by tools/band7.py
    const W = 192, H = 490, C = L.dial / 2, RC = V ? V.box / 2 : 0, FRAME = 40, STEP_MS = 700, WAKE_MS = 1200, TAP_MS = 450;
    const app = __$$hmAppManager$$__.currentApp;
    // what goes wrong is written on the screen: a black face helps nobody
    let told = false;
    const tell = (where, e) => { try { console.log(where, e); if (told) return; told = true; hmUI.createWidget(hmUI.widget.TEXT, { x: 16, y: 120, w: 160, h: 250, color: 0xffffff, text_size: 20, text_style: hmUI.text_style.WRAP, text: "Zoom Dial, " + where + ": " + ((e && e.message) || e), show_level: hmUI.show_level.ONLY_NORMAL | hmUI.show_level.ONLY_AOD }); } catch (x) { } };
    const safe = (where, f) => () => { try { f(); } catch (e) { tell(where, e); } };
    const P = hmUI.prop, SHOW = hmUI.show_level, IMG = hmUI.widget.IMG;
    const rad = (d) => (d * Math.PI) / 180, round = Math.round, mod = (a, b) => ((a % b) + b) % b;
    const time = hmSensor.createSensor(hmSensor.id.TIME);

    // ---- settings of the owner: hand colour, digital layer, bottom text, "+time left"
    const save = { color: L.hand_default, digital: D ? 1 : 0, bottom: 1, plus: 0 };
    const load = () => { try { const s = String(hmFS.SysProGetChars(L.save) || ""); if (/^\d+,[01],[01],[01]$/.test(s)) { const a = s.split(",").map(Number); if (a[0] < L.hands) { save.color = a[0]; save.digital = D ? a[1] : 0; save.bottom = a[2]; save.plus = a[3]; } } } catch (e) { } };
    const store = () => { try { hmFS.SysProSetChars(L.save, [save.color, save.digital, save.bottom, save.plus].join(",")); } catch (e) { } };

    // ---- pictures that move with the dial. Only those on the screen are touched.
    const image = (src, level, more) => { const c = { x: 0, y: 0, src: src + ".png", show_level: level }; for (const k in more || {}) c[k] = more[k]; return hmUI.createWidget(IMG, c); };
    const piece = (src, w, h, level) => ({ o: image(src, level, { x: -900, y: -900 }), src, w, h, mx: 0, my: 0, x: -900, y: -900, on: false, seen: null });
    const place = (p, ox, oy) => {
      const x = ox + p.mx, y = oy + p.my, inside = p.on && x > -p.w && x < W && y > -p.h && y < H;
      if (inside && (x !== p.x || y !== p.y)) { p.x = x; p.y = y; p.o.setProperty(P.MORE, { x, y }); }
      if (inside !== p.seen) { p.seen = inside; p.o.setProperty(P.VISIBLE, inside); }
    };
    const picture = (p, src) => { if (p.src !== src) { p.src = src; p.o.setProperty(P.SRC, src + ".png"); } };

    // the always-on screen: the dial rests on the full hour, hollow, without a hand
    let rest = [], restHour = -1;
    const aod = () => {
      const h = time.hour % 12; if (h === restHour) return; restHour = h;
      const a = rad(h * 30), ox = round(W / 2 - C - L.camera * Math.sin(a)), oy = round(H / 2 - C + L.camera * Math.cos(a));
      for (const p of rest) place(p, ox, oy);
    };
    const makeAod = () => { rest = L.rest.map((q, i) => { const p = piece("a" + i, q[2], q[3], SHOW.ONLY_AOD); p.mx = q[0]; p.my = q[1]; p.on = true; return p; }); restHour = -1; aod(); };

    // ------------------------------------------------------------------ the lit screen
    const N = SHOW.ONLY_NORMAL;
    let secs = [], dots = [], marks = [], names = [], hand, shown = 0, target = null, clock = 0, from = 0, delta = 0, t0 = 0, span = 1, tapClock = 0, taps = 0, awake = false, next = null;
    let capFill, capLine, digits = [], capK = 0, fadeN = [], fadeD = [], left = [], nameObj, top = [], lastTime = "", lastLeft = "", lastTop = "";
    let last = 1e9; const turn = (o, a) => o.setProperty(P.ANGLE, a);
    let poll = 0, over = false;                                             // the band starts the face anew now and then; the old one must stop

    const apply = (v) => {
      shown = v; if (v === last) return; last = v;                         // nothing moved, nothing to draw
      const deg = v / 100, a = rad(deg), ox = round(W / 2 - C - L.camera * Math.sin(a)), oy = round(H / 2 - C + L.camera * Math.cos(a));
      for (const p of secs) place(p, ox, oy);
      if (V) { const rx = ox + C - RC, ry = oy + C - RC; for (const p of dots) place(p, rx, ry); for (const p of marks) place(p, rx, ry); for (const p of names) place(p, rx, ry); }
      turn(hand, mod(deg, 360));
      if (D && save.digital) { turn(capFill, mod(deg, 360)); turn(capLine, mod(deg, 360)); const r = mod(deg - 90 - 90 * capK, 360); for (const d of digits) if (d.on) turn(d.o, r); }
    };
    // a critically damped spring from rest, as on the Band 11
    const K = 7.5, END = 1 - (1 + K) * Math.exp(-K), spring = (t) => (t >= 1 ? 1 : (1 - (1 + K * t) * Math.exp(-K * t)) / END);
    const halt = () => { if (clock) { timer.stopTimer(clock); clock = 0; } };
    const glide = (to, ms) => {
      const d = mod(to - shown + 18000, 36000) - 18000; halt(); if (!d) { last = 1e9; apply(to); return; }
      from = shown; delta = d; t0 = Date.now(); span = ms;
      clock = timer.createTimer(1, FRAME, () => { const t = (Date.now() - t0) / span; apply(round(from + delta * spring(t))); if (t >= 1 || t < 0) { halt(); apply(to); } }, {});
    };
    const aim = () => (time.hour % 12) * 3000 + time.minute * 50;

    // ---- prayer times: today's row of the Türkiye Takvimi table; nothing is calculated
    const at = (m, r, w, h) => { const a = rad((m % 720) * 0.5); return [round(RC + r * Math.sin(a) - w / 2), round(RC - r * Math.cos(a) - h / 2)]; };
    const times = (k) => { if (k < 0 || k >= V.days) return null; const t = []; for (let i = 0; i < V.n; i++) { const s = (k * V.n + i) * 2; t.push(V.alph.indexOf(V.data.charAt(s)) * 64 + V.alph.indexOf(V.data.charAt(s + 1))); } return t; };
    let lastKey = "";
    const vakit = () => {
      if (!V) return;
      const now = time.hour * 60 + time.minute, day = round((Date.UTC(time.year, time.month - 1, time.day) - Date.UTC(V.base[0], V.base[1] - 1, V.base[2])) / 86400000);
      const lo = now - V.behind, hi = now + 720 - V.behind, ev = [], dm = [], dc = [];
      for (let k = -1; k <= 1; k++) {
        const t = times(day + k); if (!t) continue;
        for (let i = 0; i < V.n; i++) { const m = k * 1440 + t[i]; if (m >= lo && m < hi) ev[i] = m; }
        for (const sp of V.spans2) {
          const kind = sp[2], ta = k * 1440 + t[sp[0] - 1], add = (m, f) => { if (m >= lo && m < hi && dm.length < V.pool) { dm.push(m); dc.push(kind === 2 ? 0 : sp[3] + Math.min(V.q - 1, Math.floor(f * V.q))); } };
          if (kind === 3 || kind === 4) { const n = Math.max(1, Math.floor(V.fade / V.step + 0.5)); for (let j = 1; j <= n; j++) if (kind === 3) add(ta + (V.fade * j) / n, j / n); else add(ta - V.fade + (V.fade * (j - 1)) / n, (j - 1) / n); }
          else { const tb = k * 1440 + t[sp[1] - 1], n = Math.max(0, Math.floor((tb - ta) / V.step + 0.5) - 1); for (let j = 1; j <= n; j++) add(ta + ((tb - ta) * j) / (n + 1), j / (n + 1)); }
        }
      }
      next = null; const a = times(day), b = times(day + 1);
      if (a) { for (let i = 0; i < V.n && !next; i++) if (a[i] > now) next = [a[i], i, a[i] - now]; if (!next && b) next = [b[0], 0, b[0] + 1440 - now]; }
      let key = dm.join() + "|"; for (let i = 0; i < V.n; i++) key += ev[i] === undefined ? "-," : (ev[i] % 720) + (ev[i] <= now ? "e," : ",");
      if (key === lastKey) return; lastKey = key;
      dots.forEach((p, i) => { p.on = dm[i] !== undefined; if (p.on) { picture(p, "vd" + dc[i]); const q = at(dm[i], V.ring, V.dot[0], V.dot[1]); p.mx = q[0]; p.my = q[1]; } });
      for (let i = 0; i < V.n; i++) {
        const m = ev[i], mk = marks[i], nm = names[i]; mk.on = nm.on = m !== undefined; if (!mk.on) continue;
        const entered = m <= now; picture(mk, entered ? "vmc" + V.mark_color[i] : "vm"); picture(nm, (entered ? "v" : "vw") + i);
        let q = at(m, V.ring, V.mark[0], V.mark[1]); mk.mx = q[0]; mk.my = q[1]; q = at(m, V.label_r, nm.w, nm.h); nm.mx = q[0]; nm.my = q[1];
        let deg = (m % 720) * 0.5; if (deg > 90 && deg < 270) deg -= 180; turn(nm.o, mod(deg, 360));
      }
    };

    // ---- the digital layer: the time in the hand's capsule, the next prayer time below, the real time above
    const arc = (objs, prefix, list, a, atTop) => {
      const R = W / 2; let total = a.gap * (list.length - 1); for (const g of list) total += a.w[g]; let pos = -total / 2;
      list.forEach((g, i) => { const w = a.w[g], ang = (pos + w / 2) / a.r, x = R + a.r * Math.sin(ang), y = atTop ? R - a.r * Math.cos(ang) : H - R + a.r * Math.cos(ang); pos += w + a.gap;
        const o = objs[i]; o.setProperty(P.SRC, prefix + g + ".png"); o.setProperty(P.MORE, { x: round(x - a.box / 2), y: round(y - a.box / 2) }); turn(o, mod(((atTop ? ang : -ang) * 180) / Math.PI, 360)); o.setProperty(P.VISIBLE, true); });
      for (let i = list.length; i < objs.length; i++) objs[i].setProperty(P.VISIBLE, false);
    };
    const pair = (n) => [Math.floor(n / 10), n % 10];
    const syncTime = () => {
      if (!D || !save.digital) return;
      const h = time.hour, m = time.minute, k = Math.floor((aim() / 100 - 90) / 90 + 0.5), key = h + ":" + m + ":" + mod(k, 2); capK = k; if (key === lastTime) return; lastTime = key;
      const d = pair(h).concat(pair(m)), one = mod(k, 2) === 0, list = one ? [d[0], d[1], 10, d[2], d[3]] : d, spots = one ? D.one : D.two;
      digits.forEach((g, i) => { g.on = i < list.length; g.o.setProperty(P.VISIBLE, g.on); if (g.on) { const s = spots[i]; g.o.setProperty(P.SRC, "td" + list[i] + ".png"); g.o.setProperty(P.MORE, { pos_x: s[0], pos_y: s[1] }); } });
    };
    const syncLeft = () => {
      if (!D) return;
      const on = !!save.bottom && !!next, key = on ? next.join() + save.plus : "";
      fadeN.forEach((o) => o.setProperty(P.VISIBLE, !save.bottom)); fadeD.forEach((o) => o.setProperty(P.VISIBLE, !!save.bottom));
      nameObj.setProperty(P.VISIBLE, on); if (!on) { left.forEach((o) => o.setProperty(P.VISIBLE, false)); lastLeft = ""; return; }
      if (key === lastLeft) return; lastLeft = key;
      const v = save.plus ? next[2] : next[0], l = pair(Math.floor(v / 60)).concat([10], pair(v % 60)); arc(left, "bd" + D.name_color[next[1]] + "_", save.plus ? [11].concat(l) : l, D.left, false);
      const p = D.names[next[1]]; nameObj.setProperty(P.SRC, "bn" + next[1] + ".png"); nameObj.setProperty(P.MORE, { x: p[0], y: p[1] });
    };
    const syncTop = () => { if (!D || !D.top) return; const key = time.hour + ":" + time.minute; if (key === lastTop) return; lastTop = key; arc(top, "tt", pair(time.hour).concat([10], pair(time.minute)), D.top, true); };
    const look = () => {                                                    // the dial with or without numbers, the hand with or without the capsule
      const on = D && save.digital, l = on ? D.sectors : L.sectors; secs.forEach((p, i) => { picture(p, (on ? "sn" : "s") + i); p.mx = l[i][0]; p.my = l[i][1]; p.w = l[i][2]; p.h = l[i][3]; });
      hand.setProperty(P.SRC, (on ? "hg" : "hand") + save.color + ".png");
      if (D) { capLine.setProperty(P.SRC, "co" + save.color + ".png"); capFill.setProperty(P.VISIBLE, !!on); capLine.setProperty(P.VISIBLE, !!on); if (!on) digits.forEach((g) => { g.on = false; g.o.setProperty(P.VISIBLE, false); }); }
      lastTime = lastLeft = ""; syncTime(); syncLeft(); last = 1e9; apply(shown);
    };
    const minute = () => {
      if (over) return; aod(); if (!awake) return; const t = aim(); if (t === target) return;
      const first = target === null; target = t; vakit(); syncTime(); syncLeft(); syncTop(); last = 1e9; if (first) apply(t); else glide(t, STEP_MS);
    };
    const wake = () => {                                                    // from the full hour, where the always-on screen rested, to the minute
      if (over) return; awake = true; target = aim(); vakit(); last = 1e9; apply(target - (target % 3000)); syncTime(); syncLeft(); syncTop(); glide(target, WAKE_MS);
    };
    const gesture = (n) => {
      if (!D) { if (n >= 3) { save.color = (save.color + 1) % L.hands; store(); look(); } return; }
      if (n === 1) save.color = (save.color + 1) % L.hands; else if (n === 2) save.plus = save.plus ? 0 : 1; else if (n === 3) save.bottom = save.bottom ? 0 : 1; else save.digital = save.digital ? 0 : 1; store(); look();
    };

    const build = () => {
      load();
      secs = L.sectors.map((q, i) => { const p = piece("s" + i, q[2], q[3], N); p.mx = q[0]; p.my = q[1]; p.on = true; return p; });
      if (V) {
        for (let i = 0; i < V.pool; i++) dots.push(piece("vd0", V.dot[0], V.dot[1], N));
        for (let i = 0; i < V.n; i++) marks.push(piece("vm", V.mark[0], V.mark[1], N));
        for (let i = 0; i < V.n; i++) { const w = V.labels[i][0], h = V.labels[i][1], s = Math.ceil(Math.sqrt(w * w + h * h)) + 2, p = { o: image("vw" + i, N, { x: -900, y: -900, w: s, h: s, pos_x: round((s - w) / 2), pos_y: round((s - h) / 2), center_x: round(s / 2), center_y: round(s / 2), angle: 0 }), src: "vw" + i, w: s, h: s, mx: 0, my: 0, x: -900, y: -900, on: false, seen: null }; names.push(p); }
      }
      const box = (w, h) => ({ x: 0, y: 0, w: W, h: H, pos_x: round((W - w) / 2), pos_y: round((H - h) / 2), center_x: W / 2, center_y: H / 2, angle: 0 });
      hand = image("hand" + save.color, N, box(L.hand[0], L.hand[1]));
      if (D) {
        const s = D.cap[1], near = { x: (W - s) / 2, y: (H - s) / 2, w: s, h: s, center_x: s / 2, center_y: s / 2, angle: 0 }, mid = Object.assign({ pos_x: round((s - D.cap[0]) / 2), pos_y: 0 }, near);
        capFill = image("cf", N, mid); capLine = image("co" + save.color, N, mid); for (let i = 0; i < 5; i++) digits.push({ o: image("td0", N, Object.assign({ pos_x: 0, pos_y: 0 }, near)), on: false });
        fadeN = D.fade_n.map((f) => image(f[2], N, { x: f[0], y: f[1] })); fadeD = D.fade_d.map((f) => image(f[2], N, { x: f[0], y: f[1] }));
        const cell = (a) => ({ x: -900, y: -900, w: a.box, h: a.box, pos_x: round((a.box - a.cw) / 2), pos_y: round((a.box - a.ch) / 2), center_x: a.box / 2, center_y: a.box / 2, angle: 0 });
        for (let i = 0; i < 6; i++) left.push(image("bd0_0", N, cell(D.left))); nameObj = image("bn0", N, { x: -900, y: -900 }); if (D.top) for (let i = 0; i < 5; i++) top.push(image("tt0", N, cell(D.top)));
      }
      image("blank", N, { w: W, h: H }).addEventListener(hmUI.event.CLICK_DOWN, () => { taps++; if (tapClock) timer.stopTimer(tapClock); tapClock = timer.createTimer(TAP_MS, 5000, safe("tap", () => { const n = taps; taps = 0; if (tapClock) timer.stopTimer(tapClock); tapClock = 0; gesture(n); }), {}); });
      look();
    };

    const end = () => { over = true; awake = false; halt(); if (poll) { timer.stopTimer(poll); poll = 0; } if (tapClock) { timer.stopTimer(tapClock); tapClock = 0; } };
    app.current.module = DeviceRuntimeCore.WatchFace({
      init_view() {
        safe("always-on", makeAod)();
        safe("clock", () => time.addEventListener(time.event.MINUTEEND, safe("minute", minute)))();
        let type = false; try { type = hmSetting.getScreenType() === hmSetting.screen_type.AOD; } catch (e) { } if (type) return;
        let up = false; safe("build", () => { build(); up = true; })(); if (!up) return;
        safe("wake", wake)();
        safe("timer", () => { poll = timer.createTimer(1000, 1000, safe("second", minute), {}); })();      // in case the minute's event comes late
        let first = true;
        safe("resume", () => hmUI.createWidget(hmUI.widget.WIDGET_DELEGATE, { resume_call: safe("resume", () => { if (first) { first = false; return; } restHour = -1; wake(); }), pause_call: () => { awake = false; first = false; halt(); } }))();
      },
      onInit() { }, build() { this.init_view(); }, onDestory() { end(); }, onDestroy() { end(); },
    });
  })();
} catch (e) { console.log(e); }
