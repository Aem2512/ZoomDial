// Tries what Zoom Dial needs on a Smart Band 7, one thing at a time, and writes the results on the screen.
try {
  (() => {
    const G = typeof globalThis !== "undefined" ? globalThis : this || {}, runs = (G.__aemRuns = (G.__aemRuns || 0) + 1);
    const both = hmUI.show_level.ONLY_NORMAL | hmUI.show_level.ONLY_AOD, N = hmUI.show_level.ONLY_NORMAL, IMG = hmUI.widget.IMG, P = hmUI.prop;
    const lines = []; let y = 66;
    const line = (text, color) => { const o = hmUI.createWidget(hmUI.widget.TEXT, { x: 20, y, w: 168, h: 19, color: color || 0xffffff, text_size: 14, text, show_level: N }); y += 18; lines.push(o); return o; };
    const test = (name, f) => { let r; try { r = f(); line(name + ": " + (r === undefined ? "ok" : r), 0x7dff8a); } catch (e) { line(name + ": " + ((e && e.message) || e), 0xff6b5e); } };
    __$$hmAppManager$$__.currentApp.current.module = DeviceRuntimeCore.WatchFace({
      init_view() {
        hmUI.createWidget(hmUI.widget.TEXT, { x: 30, y: 30, w: 132, h: 34, color: 0xff8d28, text_size: 22, text: "Zoom Test", align_h: hmUI.align.CENTER_H, show_level: both });
        test("run", () => runs);
        test("screen", () => hmSetting.getScreenType() + "/" + hmSetting.screen_type.AOD);
        let pic, hand, time, moved = 0;
        test("picture", () => { pic = hmUI.createWidget(IMG, { x: 160, y: 96, src: "a.png", show_level: N }); });
        test("outside", () => { hmUI.createWidget(IMG, { x: -900, y: -900, src: "a.png", show_level: N }); });
        test("hand", () => { hand = hmUI.createWidget(IMG, { x: 0, y: 0, w: 192, h: 490, pos_x: 92, pos_y: -40, center_x: 96, center_y: 245, angle: 20, src: "hand.png", show_level: N }); });
        test("angle", () => { hand.setProperty(P.ANGLE, 25); });
        test("move", () => { pic.setProperty(P.MORE, { x: 160, y: 118 }); });
        test("source", () => { pic.setProperty(P.SRC, "b.png"); });
        test("visible", () => { pic.setProperty(P.VISIBLE, false); pic.setProperty(P.VISIBLE, true); });
        test("time", () => { time = hmSensor.createSensor(hmSensor.id.TIME); return time.hour + ":" + time.minute + " " + time.day + "." + time.month + "." + time.year; });
        test("minute", () => { time.addEventListener(time.event.MINUTEEND, () => { }); });
        test("store", () => { hmFS.SysProSetChars("aem_zd_test", "7"); return hmFS.SysProGetChars("aem_zd_test"); });
        test("Date.now", () => String(Date.now()).length);
        const t = line("timer: waiting"), w = line("wakes: 0"), c = line("taps: 0"); let n = 0, wakes = 0, taps = 0; const t0 = Date.now();
        test("timer", () => { const id = timer.createTimer(1, 40, () => { n++; if (hand) hand.setProperty(P.ANGLE, (25 + n * 3) % 360); if (n === 50) { timer.stopTimer(id); hand.setProperty(P.VISIBLE, false); t.setProperty(P.TEXT, "timer: 50 in " + (Date.now() - t0) + " ms"); } }, {}); });
        test("resume", () => { hmUI.createWidget(hmUI.widget.WIDGET_DELEGATE, { resume_call: () => { wakes++; w.setProperty(P.TEXT, "wakes: " + wakes); }, pause_call: () => { } }); });
        test("tap", () => { hmUI.createWidget(IMG, { x: 0, y: 0, w: 192, h: 490, src: "blank.png", show_level: N }).addEventListener(hmUI.event.CLICK_DOWN, () => { taps++; c.setProperty(P.TEXT, "taps: " + taps); }); });
        hmUI.createWidget(hmUI.widget.TEXT, { x: 20, y: 200, w: 152, h: 90, color: 0x9a9a9a, text_size: 24, text: "Always-on works", text_style: hmUI.text_style.WRAP, align_h: hmUI.align.CENTER_H, show_level: hmUI.show_level.ONLY_AOD });
      },
      onInit() { },
      build() { this.init_view(); },
      onDestory() { },
    });
  })();
} catch (e) {
  console.log(e);
  hmUI.createWidget(hmUI.widget.TEXT, { x: 16, y: 120, w: 160, h: 250, color: 0xffffff, text_size: 20, text_style: hmUI.text_style.WRAP, text: "Test: " + ((e && e.message) || e) });
}
