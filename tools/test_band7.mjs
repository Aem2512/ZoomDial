// Runs the Band 7 script with a pretend Zepp OS and compares the next prayer time with the takvim table.
// node tools/test_band7.mjs <face.bin unpacked index.js> <csv> <from> <to>
import fs from "node:fs";
const [, , js, csv, from, to] = process.argv, code = fs.readFileSync(js, "utf8");
const rows = new Map(fs.readFileSync(csv, "utf8").trim().split(/\r?\n/).slice(1).map((l) => { const [d, ...t] = l.split(","); return [d, t.map((x) => +x.slice(0, 2) * 60 + +x.slice(3))]; }));
let T = null, clockMs = 0, sets = 0, store = "0,1,1,0"; const widgets = [], timers = new Map(); let tid = 1, resume = null, ends = null, click = null;
const self = (o) => new Proxy({}, { get: (_, k) => o[k] ?? k });
const hmUI = { prop: self({}), widget: self({}), event: self({}), show_level: { ONLY_NORMAL: 1, ONLY_AOD: 2 }, createWidget(type, c) { const w = { type, c: { ...c }, v: true, setProperty(k, v) { sets++; if (k === "MORE") Object.assign(w.c, v); else if (k === "VISIBLE") w.v = v; else w.c[k.toLowerCase()] = v; }, addEventListener(e, f) { click = f; } }; if (type === "WIDGET_DELEGATE") resume = c.resume_call; widgets.push(w); return w; } };
const time = { event: { MINUTEEND: "m" }, addEventListener(e, f) { ends = f; }, get hour() { return T.getUTCHours(); }, get minute() { return T.getUTCMinutes(); }, get year() { return T.getUTCFullYear(); }, get month() { return T.getUTCMonth() + 1; }, get day() { return T.getUTCDate(); } };
const app = { current: {} }, D0 = Date; class FakeDate extends D0 { static now() { return clockMs; } }
const env = { hmUI, hmSensor: { id: {}, createSensor: () => time }, hmFS: { SysProGetChars: () => store, SysProSetChars: (k, v) => (store = v) }, hmSetting: { getScreenType: () => 1, screen_type: { AOD: 2 } }, timer: { createTimer(d, p, f) { timers.set(tid, { p, f }); return tid++; }, stopTimer: (i) => timers.delete(i) }, DeviceRuntimeCore: { WatchFace: (c) => c }, __$$hmAppManager$$__: { currentApp: app }, Date: FakeDate, console: { log(e) { throw e; } } };
T = new D0(D0.UTC(2026, 11, 22, 15, 20)); new Function(...Object.keys(env), code)(...Object.values(env)); app.current.module.build();
const name = widgets.find((w) => /^bn\d/.test(w.c.src)), left = widgets.filter((w) => /^bd\d/.test(w.c.src)), names = widgets.filter((w) => /^vw\d/.test(w.c.src));
const run = () => { let n = 0, most = 0; while ([...timers.values()].some((t) => t.p === 40)) { clockMs += 40; const b = sets; for (const t of [...timers.values()]) if (t.p === 40) t.f(); most = Math.max(most, sets - b); if (++n > 200) throw new Error("the sweep never ends"); } return [n, most]; };
run(); let bad = 0, n = 0, frames = 0, most = 0, total = 0; const a = D0.parse(from), b = D0.parse(to), days = (b - a) / 864e5;
for (let i = 0; i < 4000; i++) {
  T = new D0(a + Math.floor(Math.random() * days) * 864e5 + Math.floor(Math.random() * 1440) * 6e4); resume(); if (i === 0) { resume(); } sets = 0; const [f, m] = run(); frames += f; most = Math.max(most, m); total += sets;
  const d = T.toISOString().slice(0, 10), now = T.getUTCHours() * 60 + T.getUTCMinutes(), t = rows.get(d), t2 = rows.get(new D0(T.getTime() + 864e5).toISOString().slice(0, 10)); let k = t.findIndex((x) => x > now), at = k < 0 ? t2[0] : t[k]; if (k < 0) k = 0;
  const shown = left.filter((w) => w.v).map((w) => ({ 10: ":", 11: "+" }[w.c.src.match(/_(\d+)/)[1]] ?? w.c.src.match(/_(\d+)/)[1])).join(""), want = `${String((at / 60) | 0).padStart(2, "0")}:${String(at % 60).padStart(2, "0")}`; n++;
  const hh = widgets.filter((w) => /^td\d/.test(w.c.src) && w.v).map((w) => +w.c.src.match(/\d+/)[0]).filter((x) => x < 10).join(""), hw = String(T.getUTCHours()).padStart(2, "0") + String(T.getUTCMinutes()).padStart(2, "0");
  if (shown !== want || name.c.src !== `bn${k}.png` || hh !== hw) { if (bad++ < 5) console.log("WRONG", d, now, shown, want, name.c.src, k, hh, hw); }
}
console.log(`${n} random moments, wrong: ${bad}; a wake sweep takes ${Math.round(frames / n)} frames, ${Math.round(total / frames)} changes a frame, at most ${most}; ${widgets.length} elements`);
if (bad) process.exit(1);
