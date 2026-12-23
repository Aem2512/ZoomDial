// Measures how fast a Smart Band 7 draws what Zoom Dial moves: some milliseconds a picture, on the screen.
try {
  (() => {
    const N = hmUI.show_level.ONLY_NORMAL, IMG = hmUI.widget.IMG, P = hmUI.prop, W = 192, H = 490;
    let clock = 0, over = false, busy = false, pics = [], hand, short, rows = [], taps = 0;
    const stop = () => { if (clock) { timer.stopTimer(clock); clock = 0; } };
    const show = (o, on) => o.setProperty(P.VISIBLE, on);
    const row = (i, s) => rows[i].setProperty(P.TEXT, s);
    const TESTS = [
      ["empty", 40, () => { }],
      ["short hand", 25, (n) => short.setProperty(P.ANGLE, (n * 4) % 360)],
      ["long hand", 25, (n) => hand.setProperty(P.ANGLE, (n * 4) % 360)],
      ["1 picture", 25, (n) => pics[0].setProperty(P.MORE, { x: 10 - n, y: 60 + n * 4 })],
      ["4 pictures", 25, (n) => pics.slice(0, 4).forEach((p, i) => p.setProperty(P.MORE, { x: -20 + (i % 2) * 90 - n, y: i * 110 - 60 + n * 3 }))],
      ["4 + hand", 25, (n) => { pics.slice(0, 4).forEach((p, i) => p.setProperty(P.MORE, { x: -20 + (i % 2) * 90 - n, y: i * 110 - 60 + n * 3 })); hand.setProperty(P.ANGLE, (80 + n * 2) % 360); }],
      ["everything", 25, (n) => { pics.forEach((p, i) => p.setProperty(P.MORE, i < 4 ? { x: -20 + (i % 2) * 90 - n, y: i * 110 - 60 + n * 3 } : { x: 60 + (i % 3) * 20 + n, y: i * 26 - 60 + n * 3 })); hand.setProperty(P.ANGLE, (80 + n * 2) % 360); }],
    ];
    const used = (k) => { show(short, k === 1); show(hand, k === 2 || k >= 5); pics.forEach((p, i) => show(p, k === 3 ? i === 0 : k === 4 || k === 5 ? i < 4 : k === 6)); };
    const run = (k) => {
      stop(); if (over || !busy) return; if (k >= TESTS.length) { used(-1); busy = false; rows.forEach((r) => show(r, true)); return; }
      const [name, count, f] = TESTS[k]; let n = 0, t0 = 0; used(k); rows.forEach((r) => show(r, false));
      clock = timer.createTimer(30, 10, () => { try { if (!n) t0 = Date.now(); else f(n); if (n++ === count || Date.now() - t0 > 6000) { const ms = (Date.now() - t0) / (n - 1); row(k, name + ": " + Math.round(ms) + " ms"); run(k + 1); } } catch (e) { row(k, name + ": " + ((e && e.message) || e)); run(k + 1); } }, {});
    };
    const start = () => { if (busy || over) return; busy = true; TESTS.forEach((t, i) => row(i, t[0] + ": -")); run(0); };
    __$$hmAppManager$$__.currentApp.current.module = DeviceRuntimeCore.WatchFace({
      init_view() {
        const near = { x: 0, y: 0, w: W, h: H, pos_x: 92, center_x: 96, center_y: 245, angle: 0, show_level: N };
        for (let i = 0; i < 4; i++) pics.push(hmUI.createWidget(IMG, { x: -900, y: -900, src: "p" + i + ".png", show_level: N }));
        for (let i = 0; i < 14; i++) pics.push(hmUI.createWidget(IMG, { x: -900, y: -900, src: i % 2 ? "a.png" : "b.png", show_level: N }));
        hand = hmUI.createWidget(IMG, Object.assign({ pos_y: -40, src: "hand.png" }, near)); short = hmUI.createWidget(IMG, Object.assign({ pos_y: 145, src: "short.png" }, near));
        hmUI.createWidget(hmUI.widget.TEXT, { x: 26, y: 40, w: 140, h: 32, color: 0xff8d28, text_size: 22, text: "Speed Test", align_h: hmUI.align.CENTER_H, show_level: N });
        TESTS.forEach((t, i) => rows.push(hmUI.createWidget(hmUI.widget.TEXT, { x: 22, y: 90 + i * 38, w: 168, h: 34, color: 0xffffff, text_size: 20, text: t[0], show_level: N })));
        const count = hmUI.createWidget(hmUI.widget.TEXT, { x: 22, y: 366, w: 150, h: 60, color: 0x9a9a9a, text_size: 18, text: "Tap to run again", text_style: hmUI.text_style.WRAP, align_h: hmUI.align.CENTER_H, show_level: N });
        hmUI.createWidget(hmUI.widget.TEXT, { x: 20, y: 200, w: 152, h: 90, color: 0x9a9a9a, text_size: 24, text: "Speed Test", align_h: hmUI.align.CENTER_H, show_level: hmUI.show_level.ONLY_AOD });
        hmUI.createWidget(IMG, { x: 0, y: 0, w: W, h: H, src: "blank.png", show_level: N }).addEventListener(hmUI.event.CLICK_DOWN, () => { taps++; count.setProperty(P.TEXT, "Taps: " + taps); start(); });
        hmUI.createWidget(hmUI.widget.WIDGET_DELEGATE, { resume_call: start, pause_call: () => { busy = false; stop(); } });
        used(-1);
      },
      onInit() { },
      build() { this.init_view(); },
      onDestory() { over = true; stop(); },
    });
  })();
} catch (e) {
  console.log(e);
  hmUI.createWidget(hmUI.widget.TEXT, { x: 16, y: 120, w: 160, h: 250, color: 0xffffff, text_size: 20, text_style: hmUI.text_style.WRAP, text: "Speed Test: " + ((e && e.message) || e) });
}
