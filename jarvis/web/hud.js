"use strict";
// The Iron Man touches around the reactor: the J.A.R.V.I.S. opening, the target lock
// that follows the mouse, and the power-up sound.

const Hud = (() => {
  const calm = matchMedia("(prefers-reduced-motion: reduce)");

  const TAU = Math.PI * 2;
  const clamp = v => Math.min(1, Math.max(0, v));
  const ease = v => { v = clamp(v); return v < .5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2; };
  const BLUE = "#8fe0f2", GOLD = "#f4b740", WHITE = "#eefbff";
  const NAME = "JARVIS", MEANING = "Just A Rather Very Intelligent System";
  const FLY = 3.2, LAND = 4;   // seconds

  function setFont(ctx, size) {
    ctx.font = `700 ${size}px Saira, sans-serif`;
    ctx.fontStretch = "expanded";
    ctx.letterSpacing = "0px";
    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";
  }

  // One letter with its glow, drawn once and reused every frame.
  function drawLetter(letter, size, width, pad, color, glow) {
    const c = document.createElement("canvas"), ctx = c.getContext("2d");
    c.width = Math.ceil(width + pad * 2); c.height = Math.ceil(size + pad * 2);
    setFont(ctx, size);
    ctx.fillStyle = color; ctx.shadowColor = glow; ctx.shadowBlur = pad * .8;
    ctx.fillText(letter, c.width / 2, pad + size * .85);
    return c;
  }

  /** Play the opening. Returns the seconds until the reactor should ignite. */
  function play() {
    if (calm.matches) return 0;
    const canvas = document.createElement("canvas"), ctx = canvas.getContext("2d");
    canvas.id = "intro"; canvas.setAttribute("aria-hidden", "true");
    const W = canvas.width = innerWidth, H = canvas.height = innerHeight, CX = W / 2, CY = H * .46;
    const title = document.querySelector("h1");
    title.classList.add("away");
    document.body.append(canvas);

    setFont(ctx, 100);
    const GAP = 16, natural = [...NAME].map(l => ctx.measureText(l).width);
    const total = natural.reduce((a, b) => a + b) + GAP * (NAME.length - 1);
    const size = Math.min(W * .74 / total * 100, H * .27), scale = size / 100, pad = size * .3;
    let pen = CX - total * scale / 2;
    const letters = [...NAME].map((letter, i) => {
      const width = natural[i] * scale, x = pen + width / 2;
      pen += width + GAP * scale;
      return { x, at: .75 + i * .16, lit: drawLetter(letter, size, width, pad, WHITE, "#54c7e6"), gold: drawLetter(letter, size, width, pad, GOLD, GOLD) };
    });
    const big = Math.min(H * .42, W * .46);
    const dust = Array.from({ length: W < 860 ? 160 : 380 }, () => ({ a: Math.random() * TAU, r: .9 + Math.random() * 1.6, wait: Math.random() * .7, size: .8 + Math.random() * 1.6, gold: Math.random() < .15 }));
    // radius, turning speed, pieces, length of each piece, thickness, start time
    const rings = [[1, .35, 3, 1.6, 2.5, .1], [.93, -.5, 60, .035, 9, .3], [.84, .8, 2, 2.2, 1.5, .45], [.76, -.28, 10, .5, 14, .6], [1.09, -.18, 5, .8, 1.5, .7]];

    let t = 0, last = 0;
    function frame(ms) {
      t += last ? Math.min(.1, (ms - last) / 1000) : 0; last = ms;
      ctx.clearRect(0, 0, W, H);
      if (t >= LAND) {
        canvas.remove();
        title.classList.remove("away");
        title.classList.add("landed");
        return;
      }
      requestAnimationFrame(frame);
      const go = ease((t - FLY) / (LAND - FLY));
      const box = document.getElementById("reactor").getBoundingClientRect(), head = title.getBoundingClientRect();
      const cx = CX + (box.left + box.width / 2 - CX) * go, cy = CY + (box.top + box.height / 2 - CY) * go;
      const R = big + (box.width / 2 * .9 - big) * go;

      ctx.globalAlpha = .985 * clamp(t / .3) * (1 - go);
      ctx.fillStyle = "#061824"; ctx.fillRect(0, 0, W, H);

      // A spark in the dark becomes the glow behind the name.
      const glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, R * 1.25);
      glow.addColorStop(0, "rgba(84,199,230,.5)"); glow.addColorStop(1, "rgba(84,199,230,0)");
      ctx.globalAlpha = clamp(t / .8) * (.55 + .2 * Math.sin(t * 5)) * (1 - go * .6);
      ctx.fillStyle = glow; ctx.fillRect(0, 0, W, H);

      // Dust is pulled in and feeds the rings.
      for (const d of dust) {
        const k = clamp((t - d.wait) / 1.1);
        if (k <= 0 || k >= 1) continue;
        const r = R * (d.r + (.8 - d.r) * k * k), a = d.a + k * 1.6;
        ctx.globalAlpha = Math.sin(k * Math.PI); ctx.fillStyle = d.gold ? GOLD : BLUE;
        ctx.fillRect(cx + Math.cos(a) * r, cy + Math.sin(a) * r, d.size * 1.5, d.size * 1.5);
      }

      // Rings spin up fast, settle, then shrink into the reactor.
      rings.forEach(([radius, speed, count, length, thick, start], n) => {
        const open = ease((t - start) / .8);
        if (open <= 0) return;
        const turn = speed * t + (1 - open) * 4 * Math.sign(speed) + go * 3 * Math.sign(speed);
        ctx.strokeStyle = n === 2 ? GOLD : BLUE; ctx.lineWidth = thick * R / big;
        // The coil ring sits behind the letters, so it stays faint until they leave.
        ctx.globalAlpha = open * (n === 3 ? .14 + go * .5 : n === 1 ? .45 : .75);
        for (let i = 0; i < count; i++) {
          const from = turn + i * TAU / count;
          ctx.beginPath(); ctx.arc(cx, cy, R * radius * (1.35 - .35 * open), from, from + length * open); ctx.stroke();
        }
      });

      // Each letter flashes gold, then turns white. At the end they fly to the page title.
      const shrink = 1 + (head.width / (total * scale) - 1) * go;
      const tx = CX + (head.left + head.width / 2 - CX) * go, ty = CY + (head.top + head.height / 2 - CY) * go;
      for (const l of letters) {
        const k = clamp((t - l.at) / .28);
        if (k <= 0) continue;
        const pop = (1 + (1 - ease(k)) * 1.1) * shrink, x = tx + (l.x - CX) * shrink;
        const w = l.lit.width * pop, h = l.lit.height * pop, heat = 1 - clamp((t - l.at - .22) / .4);
        ctx.globalAlpha = k * (1 - heat); ctx.drawImage(l.lit, x - w / 2, ty - h / 2, w, h);
        if (heat > 0) { ctx.globalAlpha = k * heat; ctx.drawImage(l.gold, x - w / 2, ty - h / 2, w, h); }
      }

      // What the letters stand for, typed out beneath.
      const typed = Math.floor((t - 1.85) * 48);
      if (typed > 0 && t < FLY + .2) {
        const small = Math.max(14, Math.min(26, W / 46));
        ctx.font = `500 ${small}px Saira, sans-serif`; ctx.fontStretch = "normal"; ctx.textAlign = "left";
        const x = CX - ctx.measureText(MEANING).width / 2, y = CY + size * .56 + small * 1.5;
        ctx.globalAlpha = 1 - clamp((t - FLY) / .2); ctx.fillStyle = "#d3e8f0";
        ctx.fillText(MEANING.slice(0, typed), x, y);
        if (typed < MEANING.length) { ctx.fillStyle = GOLD; ctx.fillRect(x + ctx.measureText(MEANING.slice(0, typed)).width + 3, y - small * .75, 2, small * .9); }
      }
      ctx.globalAlpha = 1;
    }
    requestAnimationFrame(frame);
    return LAND - .12;
  }

  /** A rising hum that ends in a soft thump as the reactor ignites. */
  function sound(audio, ignition) {
    if (!audio) return;
    const now = audio.currentTime, out = audio.createGain();
    out.gain.value = .5; out.connect(audio.destination);
    const tone = (type, from, to, start, length, loud) => {
      const o = audio.createOscillator(), g = audio.createGain();
      o.type = type;
      o.frequency.setValueAtTime(from, now + start);
      o.frequency.exponentialRampToValueAtTime(to, now + start + length);
      g.gain.setValueAtTime(.0001, now + start);
      g.gain.exponentialRampToValueAtTime(loud, now + start + length * .6);
      g.gain.exponentialRampToValueAtTime(.0001, now + start + length);
      o.connect(g).connect(out); o.start(now + start); o.stop(now + start + length + .05);
    };
    tone("sine", 50, 210, 0, Math.max(1.6, ignition), .2);
    tone("triangle", 100, 840, .1, Math.max(1.5, ignition - .1), .035);
    tone("sine", 1250, 1900, 1.5, .12, .05);
    tone("sine", 150, 38, ignition, .8, .6);
  }

  // Target lock: four corners trail the mouse and snap to anything that can be pressed.
  const lock = document.getElementById("lock");
  const at = { x: 0, y: 0, w: 44, h: 44 }, mouse = { x: 0, y: 0 };
  let moving = false, target = null;
  function follow() {
    if (target && !target.isConnected) target = null;
    const r = target?.getBoundingClientRect();
    const want = r ? { x: r.left - 7, y: r.top - 7, w: r.width + 14, h: r.height + 14 } : { x: mouse.x - 22, y: mouse.y - 22, w: 44, h: 44 };
    let gap = 0;
    for (const k in at) { gap += Math.abs(want[k] - at[k]); at[k] += (want[k] - at[k]) * .24; }
    lock.style.transform = `translate(${at.x}px, ${at.y}px)`;
    lock.style.width = `${at.w}px`; lock.style.height = `${at.h}px`;
    if (gap > .5) requestAnimationFrame(follow); else moving = false;
  }
  addEventListener("pointermove", e => {
    if (calm.matches || e.pointerType !== "mouse") return;
    mouse.x = e.clientX; mouse.y = e.clientY;
    if (lock.hidden) { lock.hidden = false; at.x = mouse.x - 22; at.y = mouse.y - 22; }
    const found = e.target.closest?.("button, input");
    target = found && found.id !== "reactor" ? found : null;
    lock.classList.toggle("locked", !!found);
    if (!moving) { moving = true; requestAnimationFrame(follow); }
  });
  document.documentElement.addEventListener("pointerleave", () => { lock.hidden = true; });

  return { play, sound };
})();
