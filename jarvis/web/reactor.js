"use strict";
// Draws the reactor. Outer ring: a 24-hour clock with reminders in gold.
// Three arcs: processor, memory, battery. Centre: moves with real sound.
//
// Behind it, a full-window canvas shows what Jarvis is doing:
//   power-on   coils light one by one and a shockwave crosses the screen
//   standby    sparks drift and the core breathes
//   listening  sparks and ripples are drawn in
//   thinking   everything turns gold and orbits fast
//   speaking   each loud syllable pushes a wave outwards
// People who turn off animations in Windows get a still version.

const Reactor = (() => {
  const canvas = document.getElementById("dial");
  const ctx = canvas.getContext("2d");
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const TAU = Math.PI * 2, TOP = -Math.PI / 2;
  const COLOR = { seam: "#2b5871", steel: "#a3c0ce", arc: "#8fe0f2", core: "#eefbff", gold: "#f4b740", hull: "#0a2233" };
  const COILS = 10, BARS = 72;
  const ARC = [143, 224, 242], GOLD = [244, 183, 64];
  const button = document.getElementById("reactor");
  const field = document.getElementById("field"), fx = field.getContext("2d");
  // How sparks move: swirl is sideways, pull is outwards (+) or inwards (-).
  const FLOW = {
    off: { swirl: 0, pull: 0, light: 0 },
    standby: { swirl: .16, pull: .03, light: .55 },
    listening: { swirl: .3, pull: -.42, light: .85 },
    thinking: { swirl: 2.1, pull: 0, light: 1 },
    speaking: { swirl: .22, pull: .12, light: .8 },
  };
  const flow = { ...FLOW.off };
  const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
  const smooth = v => { v = clamp(v); return v * v * (3 - 2 * v); };

  const target = { cpu: 0, memory: 0, battery: 0 };
  const shown = { cpu: 0, memory: 0, battery: 0, power: 0, level: 0 };
  let hasStats = true, hasBattery = false, reminders = [], state = "off", analyser = null, bins = null, spin = 0, last = 0;
  let boot = Infinity;      // seconds since ignition; negative while the opening plays
  let hold = 0;             // how long ignition waits for the opening
  let grid = null;          // hexagonal shield, lit by passing waves
  const history = { cpu: [], memory: [] };
  const fading = rate => boot < 0 ? 0 : Math.exp(-boot * rate);
  let heat = 0;             // 0 = blue, 1 = gold
  let time = 0, waveClock = 0, frameTime = 1 / 60;
  let waves = [];
  let sparks = Array.from({ length: innerWidth < 860 ? 60 : 130 }, () => ({
    angle: Math.random() * TAU, r: .55 + Math.random() * 1.6, pace: .5 + Math.random(), size: .6 + Math.random() * 1.5,
  }));

  const tint = alpha => `rgba(${ARC.map((c, i) => Math.round(c + (GOLD[i] - c) * heat)).join()},${alpha})`;
  const wave = (r, speed, strength) => { if (!calm.matches && waves.length < 14) waves.push({ r, speed, strength, age: 0 }); };

  function arc(r, from, to, width, color, alpha = 1) {
    ctx.globalAlpha = alpha; ctx.strokeStyle = color; ctx.lineWidth = width;
    ctx.beginPath(); ctx.arc(0, 0, r, from, to); ctx.stroke(); ctx.globalAlpha = 1;
  }
  const dayAngle = d => TOP + TAU * (d.getHours() * 60 + d.getMinutes() + d.getSeconds() / 60) / 1440;

  function clock(R) {
    const now = new Date(), a = dayAngle(now);
    const swept = calm.matches ? 1 : smooth((boot - .5) / 1.4);
    const reach = state === "off" ? TOP - 1 : TOP + (a - TOP) * swept;
    const beam = time * .9 % TAU;
    ctx.lineCap = "butt";
    for (let i = 0; i < 96; i++) {
      const t = TOP + TAU * i / 96, hour = i % 4 === 0;
      const past = t <= reach;
      // A glint runs round the clock, leaving a short fading tail.
      const behind = (beam - (t - TOP) + TAU * 2) % TAU;
      const glint = calm.matches ? 0 : shown.power * Math.max(0, 1 - behind / .9);
      ctx.strokeStyle = glint > .55 ? COLOR.core : past || glint > .2 ? COLOR.arc : COLOR.seam;
      ctx.lineWidth = R * ((hour ? .008 : .004) + glint * .004);
      ctx.beginPath();
      ctx.moveTo(Math.cos(t) * R * .9, Math.sin(t) * R * .9);
      ctx.lineTo(Math.cos(t) * R * (hour ? .945 : .925), Math.sin(t) * R * (hour ? .945 : .925));
      ctx.stroke();
    }
    ctx.fillStyle = COLOR.steel;
    ctx.font = `500 ${Math.max(11, R * .05)}px Saira, sans-serif`;
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    for (const h of [0, 6, 12, 18]) {
      const t = TOP + TAU * h / 24;
      ctx.fillText(String(h).padStart(2, "0"), Math.cos(t) * R * .84, Math.sin(t) * R * .84);
    }
    for (const r of reminders) {
      const due = new Date(r.due);
      if (due - now > 864e5) continue;
      const t = dayAngle(due);
      ctx.fillStyle = COLOR.gold;
      ctx.beginPath(); ctx.arc(Math.cos(t) * R * .965, Math.sin(t) * R * .965, R * .016, 0, TAU); ctx.fill();
    }
    ctx.save(); ctx.rotate(a); ctx.fillStyle = COLOR.core;
    ctx.beginPath(); ctx.moveTo(R * .9, 0); ctx.lineTo(R * .985, -R * .02); ctx.lineTo(R * .985, R * .02); ctx.fill();
    ctx.restore();
  }

  function gauge(R, r, value, label) {
    // Each arc covers 270 degrees; its label sits in the open quarter.
    const width = R * .03;
    if (R > 190) {
      ctx.fillStyle = COLOR.steel; ctx.textAlign = "right"; ctx.textBaseline = "middle";
      ctx.font = `500 ${R * .048}px Saira, sans-serif`;
      ctx.fillText(label, -R * .025, -r);
    }
    const from = TOP, full = TAU * .75;
    arc(r, from, from + full, width, COLOR.seam, .55);
    if (value > .2) arc(r, from, from + full * value / 100, width, COLOR.arc);
  }

  function core(R) {
    const lit = shown.power, hot = state === "thinking";
    const color = tint(1);
    const flash = fading(2.4);
    const breath = calm.matches ? 0 : Math.sin(time * (state === "off" ? 2 : 1.5)) * .5 + .5;
    const glow = ctx.createRadialGradient(0, 0, 0, 0, 0, R * .5);
    glow.addColorStop(0, tint(clamp(.28 + breath * .1 + shown.level * .4 + flash)));
    glow.addColorStop(1, tint(0));
    ctx.globalAlpha = lit; ctx.fillStyle = glow;
    ctx.beginPath(); ctx.arc(0, 0, R * .5, 0, TAU); ctx.fill(); ctx.globalAlpha = 1;

    // Sound: 72 bars, mirrored left and right.
    if (bins && lit > .5) {
      ctx.strokeStyle = COLOR.core; ctx.lineWidth = R * .011; ctx.lineCap = "round";
      for (let i = 0; i < BARS; i++) {
        const k = i < BARS / 2 ? i : BARS - 1 - i;
        const v = bins[2 + k * 2] / 255, t = TOP + TAU * (i + .5) / BARS;
        if (v < .04) continue;
        ctx.beginPath();
        ctx.moveTo(Math.cos(t) * R * .43, Math.sin(t) * R * .43);
        ctx.lineTo(Math.cos(t) * R * (.43 + v * .09), Math.sin(t) * R * (.43 + v * .09));
        ctx.stroke();
      }
    }
    // Two broken rings turn in opposite directions, faster while thinking.
    if (!calm.matches && lit > .02) {
      ctx.lineCap = "butt";
      for (let i = 0; i < 3; i++) arc(R * .56, spin * .1 + i * TAU / 3, spin * .1 + i * TAU / 3 + 1.25 * lit, R * .008, color, .75 * lit);
      for (let i = 0; i < 6; i++) arc(R * .232, -spin * .17 + i * TAU / 6, -spin * .17 + i * TAU / 6 + .55 * lit, R * .014, color, .8 * lit);
    }
    // Ten coils, as on the arc reactor. At power-on they catch one after another. While thinking, they light in turn.
    const gap = .09, each = TAU / COILS;
    for (let i = 0; i < COILS; i++) {
      const from = TOP + i * each + gap / 2;
      const chase = hot ? Math.max(0, 1 - ((time * 9 - i + COILS * 1000) % COILS) / 4) : 0;
      const lighting = calm.matches ? lit : state === "off" ? 0 : smooth((boot - .15 - i * .1) / .2);
      const strike = lighting * Math.max(0, 1 - (boot - .25 - i * .1) / .45);
      const alpha = clamp(.18 + lighting * (hot ? .15 + chase * .67 : .4 + breath * .1 + shown.level * .37) + (strike < 1.5 ? strike * .5 : 0));
      ctx.lineCap = "butt";
      arc(R * .345, from, from + each - gap, R * .1, lighting > .05 ? color : COLOR.seam, alpha);
    }
    arc(R * .265, 0, TAU, R * .006, color, .3 + lit * .5);
    ctx.fillStyle = lit > .05 ? COLOR.core : COLOR.seam;
    ctx.globalAlpha = clamp(.35 + (1 - lit) * breath * .45 + lit * .65);
    ctx.beginPath(); ctx.arc(0, 0, R * (.12 + .02 * lit + breath * .008 + shown.level * .07 + flash * .09), 0, TAU); ctx.fill();
    ctx.globalAlpha = 1;
  }

  function ignite() {
    boot = 0;
    for (const p of sparks) p.r = .5 + Math.random() * .2;
    wave(.2, 1.9, 1); wave(.1, 1.35, .7); wave(0, .9, .45);
  }

  // Less light above and below the dial, where there is text to read.
  const clearOfText = y => 1 - .85 * clamp((Math.abs(y) - .92) / .12);

  function shield(R) {
    if (!grid || grid.R !== R) {
      const a = Math.max(14, R * .085), cells = [];
      for (let row = -30; row <= 30; row++) for (let col = -30; col <= 30; col++) {
        const x = (col + (row & 1) / 2) * a * Math.sqrt(3), y = row * a * 1.5, r = Math.hypot(x, y) / R;
        if (r > 1.02 && r < 2.5) cells.push({ x, y, r, clear: clearOfText(y / R), twinkle: Math.random() * TAU });
      }
      const hex = new Path2D();
      for (let i = 0; i < 6; i++) hex.lineTo(Math.sin(i * TAU / 6) * a * .93, Math.cos(i * TAU / 6) * a * .93);
      hex.closePath();
      grid = { R, cells, hex };
    }
    const w = innerWidth / 2 + R, h = innerHeight / 2 + R;
    fx.lineWidth = 1;
    for (const c of grid.cells) {
      if (Math.abs(c.x) > w || Math.abs(c.y) > h) continue;
      let light = .035 + .05 * Math.max(0, Math.sin(time * .8 + c.twinkle) - .8) * 5;
      for (const v of waves) {
        const gap = (c.r - v.r) / .11;
        if (gap > -3 && gap < 2) light += (v.shine || 0) * Math.exp(-gap * gap);
      }
      light *= c.clear * shown.power;
      if (light < .012) continue;
      fx.translate(c.x, c.y);
      fx.strokeStyle = tint(clamp(light)); fx.stroke(grid.hex);
      if (light > .12) { fx.fillStyle = tint(clamp(light * .3)); fx.fill(grid.hex); }
      fx.translate(-c.x, -c.y);
    }
  }

  // The last 90 seconds of processor (left) and memory (right), newest at the top.
  function trends(R, room) {
    if (room < R * 1.33 || !hasStats) return;
    const open = smooth((boot - .9) / .8);
    fx.lineCap = "butt"; fx.lineWidth = R * .014;
    for (const [key, side, label] of [["cpu", -1, "Processor trend"], ["memory", 1, "Memory trend"]]) {
      history[key].forEach((value, i) => {
        if (i / 30 > open) return;
        const t = (-.5 + i / 29) * 1.05, x = side * Math.cos(t), y = Math.sin(t);
        fx.strokeStyle = tint(.8 - i / 30 * .5);
        fx.beginPath(); fx.moveTo(x * R * 1.17, y * R * 1.17);
        fx.lineTo(x * R * (1.18 + value / 100 * .13), y * R * (1.18 + value / 100 * .13)); fx.stroke();
      });
      fx.fillStyle = `rgba(163,192,206,${open})`;
      fx.font = "500 13px Saira, sans-serif"; fx.textAlign = "center"; fx.textBaseline = "middle";
      fx.fillText(label, side * R * 1.13, R * .74);
    }
  }

  function surroundings(dt, R) {
    const w = innerWidth, h = innerHeight;
    if (field.width !== w || field.height !== h) { field.width = w; field.height = h; }
    fx.setTransform(1, 0, 0, 1, 0, 0);
    fx.clearRect(0, 0, w, h);
    if (calm.matches || (shown.power < .01 && !waves.length)) return;
    const box = button.getBoundingClientRect();
    fx.translate(box.left + box.width / 2, box.top + box.height / 2);
    fx.globalCompositeOperation = "lighter";

    const k = 1 - Math.exp(-dt * 3.5), want = FLOW[state];
    for (const key in flow) flow[key] += (want[key] - flow[key]) * k;
    const blast = fading(1.7) * 2.6;
    const pull = flow.pull + blast + (state === "speaking" ? shown.level * 1.3 : 0);

    // Halo that swells with the voice.
    const halo = fx.createRadialGradient(0, 0, R * .5, 0, 0, R * 1.7);
    halo.addColorStop(0, tint(clamp(.1 + shown.level * .22 + blast * .12) * shown.power));
    halo.addColorStop(1, tint(0));
    fx.fillStyle = halo;
    fx.beginPath(); fx.arc(0, 0, R * 1.7, 0, TAU); fx.fill();

    shield(R);
    trends(R, box.left + box.width / 2);

    // Two broken orbits outside the clock.
    fx.lineCap = "round";
    [[1.045, .05, 1.5, 2, .5], [1.1, -.032, .7, 4, .32]].forEach(([r, rate, length, count, alpha]) => {
      const open = smooth((boot - .7) / 1);
      fx.strokeStyle = tint(alpha * open); fx.lineWidth = 1.5;
      for (let i = 0; i < count; i++) {
        const from = spin * rate + i * TAU / count;
        fx.beginPath(); fx.arc(0, 0, R * r, from, from + length * open); fx.stroke();
      }
    });

    for (const s of sparks) {
      const turn = flow.swirl * s.pace / s.r, out = pull * s.pace;
      s.angle += turn * dt; s.r += out * dt;
      if (s.r < .5) { s.r = 1.5 + Math.random() * .8; s.angle = Math.random() * TAU; }
      if (s.r > 2.3) { s.r = .55 + Math.random() * .4; s.angle = Math.random() * TAU; }
      const clear = clearOfText(Math.sin(s.angle) * s.r);
      const alpha = clamp((s.r - .5) / .2) * clamp((2.3 - s.r) / .7) * flow.light * clear;
      if (alpha < .01) continue;
      const tail = .09, a2 = s.angle - turn * tail - .004, r2 = s.r - out * tail;
      fx.strokeStyle = tint(alpha * .85); fx.lineWidth = s.size;
      fx.beginPath();
      fx.moveTo(Math.cos(s.angle) * s.r * R, Math.sin(s.angle) * s.r * R);
      fx.lineTo(Math.cos(a2) * r2 * R, Math.sin(a2) * r2 * R);
      fx.stroke();
    }

    waveClock += dt;
    if (state === "listening" && waveClock > .85) { waveClock = 0; wave(1.75, -.75, .5); }
    if (state === "speaking" && shown.level > .3 && waveClock > .26) { waveClock = 0; wave(.98, .8, .25 + shown.level * .6); }
    waves = waves.filter(v => {
      v.age += dt; v.r += v.speed * dt;
      const alpha = v.speed > 0 ? v.strength * Math.exp(-v.age * 1.5) : v.strength * clamp(v.age * 2.5) * clamp((v.r - 1) / .35);
      if (v.speed > 0 ? alpha < .015 : v.r < 1) return false;
      v.shine = alpha;
      fx.strokeStyle = tint(alpha); fx.lineWidth = 1 + 3 * v.strength;
      fx.beginPath(); fx.arc(0, 0, v.r * R, 0, TAU); fx.stroke();
      return true;
    });

    // On a slow computer, use fewer sparks.
    frameTime += (dt - frameTime) * .03;
    if (frameTime > .034 && sparks.length > 40) { sparks.length -= 15; frameTime = 1 / 60; }
  }

  function frame(ms) {
    requestAnimationFrame(frame);
    if (calm.matches && ms - last < 250) return;
    const dt = Math.min(.25, (ms - last) / 1000); last = ms;
    const size = canvas.clientWidth, ratio = Math.min(devicePixelRatio || 1, 2);
    if (!size) return;
    if (canvas.width !== Math.round(size * ratio)) canvas.width = canvas.height = Math.round(size * ratio);
    let level = 0;
    if (analyser) {
      analyser.getByteFrequencyData(bins);
      for (let i = 2; i < 40; i++) level += bins[i];
      level = Math.min(1, level / 38 / 170);
    }
    const ease = 1 - Math.exp(-dt * 5);
    for (const k of ["cpu", "memory", "battery"]) shown[k] += (target[k] * shown.power - shown[k]) * ease;
    shown.level += (level - shown.level) * (1 - Math.exp(-dt * 18));
    shown.power += ((state === "off" || boot < 0 ? 0 : 1) - shown.power) * (calm.matches ? 1 : 1 - Math.exp(-dt * 2.6));
    heat += ((state === "thinking" ? 1 : 0) - heat) * (calm.matches ? 1 : 1 - Math.exp(-dt * 6));
    const waiting = boot < 0;
    boot += dt; time += dt;
    if (waiting && boot >= 0) ignite();
    if (!calm.matches) spin += dt * (4 + heat * 14);

    const R = size / 2;
    ctx.setTransform(ratio, 0, 0, ratio, R * ratio, R * ratio);
    ctx.clearRect(-R, -R, size, size);
    clock(R);
    if (hasStats) {
      gauge(R, R * .74, shown.cpu, "Processor");
      gauge(R, R * .675, shown.memory, "Memory");
    }
    if (hasBattery) gauge(R, R * .61, shown.battery, "Battery");
    core(R);
    surroundings(dt, R);
  }
  requestAnimationFrame(frame);

  // The dial leans gently towards the pointer.
  addEventListener("pointermove", e => {
    if (calm.matches || e.pointerType !== "mouse") return;
    const x = clamp(e.clientX / innerWidth * 2 - 1, -1, 1), y = clamp(e.clientY / innerHeight * 2 - 1, -1, 1);
    canvas.style.transform = `perspective(900px) rotateX(${-y * 7}deg) rotateY(${x * 7}deg)`;
  });

  return {
    setState(s) {
      if (state === "off" && s !== "off") {
        if (hold > 0) boot = -hold; else ignite();
      } else if (s === "listening" && state !== "listening") {
        wave(1, 1.1, .7);
      }
      state = s;
    },
    setStats(s) {
      hasStats = s.cpu !== null;  // the hosted version can't see the visitor's computer
      target.cpu = s.cpu; target.memory = s.memory; hasBattery = s.battery !== null; target.battery = s.battery || 0;
      reminders = s.reminders;
      if (hasStats) for (const key in history) { history[key].unshift(s[key]); history[key].length = Math.min(30, history[key].length); }
    },
    holdFor(seconds) { hold = seconds; },
    listenTo(node) { analyser = node; bins = node ? new Uint8Array(node.frequencyBinCount) : null; },
  };
})();
