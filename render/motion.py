"""Animated covers: the still cover HTML plus `data-a` motion hints, filmed frame by frame.

An element opts in with  data-a="kind:delay:duration"  (several joined with "|").
Kinds: slideL slideR fadeUp slam pop wipe drop count flicker (glow and dim are optional emphasis, unused for now).
Without the animator the attributes do nothing, so stills are unchanged.

Timeline (one seamless loop, since Instagram always repeats videos):
  0 – ENTER   entrance; every element ends at its still state
  ENTER – HOLD  the finished cover, the whole slide gently breathing (whole pulses, rest to rest)
  HOLD – END  outro: the entrance played back fast in reverse, ending on the empty first frame
"""
import pathlib
import shutil
import subprocess
import tempfile

ANIM_JS = r"""
(() => {
  const els = [...document.querySelectorAll('[data-a]')];
  els.forEach(el => { el.dataset.o = getComputedStyle(el).opacity; el.dataset.to = el.textContent.trim(); });
  const clamp = x => Math.max(0, Math.min(1, x));
  const out3 = p => 1 - Math.pow(1 - p, 3);
  const back = p => { const c = 1.9; return 1 + (c + 1) * Math.pow(p - 1, 3) + c * Math.pow(p - 1, 2); };
  const bounce = p => { const n = 7.5625, d = 2.75;
    if (p < 1 / d) return n * p * p; if (p < 2 / d) return n * (p -= 1.5 / d) * p + .75;
    if (p < 2.5 / d) return n * (p -= 2.25 / d) * p + .9375; return n * (p -= 2.625 / d) * p + .984375; };
  const ENTER = %(enter)s, HOLD = %(hold)s, OUT = %(out)s, PULSE = %(pulse)s;
  window.__seek = t => {
    let te = t, s = 0;
    if (t >= HOLD) { const q = clamp((t - HOLD) / OUT); te = ENTER * (1 - q * q * (3 - 2 * q)); }
    else if (t > ENTER) { s = .5 - .5 * Math.cos(2 * Math.PI * (t - ENTER) / PULSE); }
    const slide = document.querySelector('.slide');   // the whole cover breathes, gently
    if (slide) {                                    // slow zoom in/out with a slight drift; no colour change
      const ph = 2 * Math.PI * Math.max(0, t - ENTER) / PULSE;
      slide.style.scale = String(1 + .022 * s);
      slide.style.translate = s ? `${4 * Math.sin(ph / 2) * s}px ${-6 * s}px` : ''; slide.style.filter = ''; }
    for (const el of els) {
      let tx = 0, ty = 0, sc = 1, op = 1, clip = null;
      for (const spec of el.dataset.a.split('|')) {
        const [k, d, u] = spec.split(':'); const p = clamp((te - +d) / +u), e = out3(p);
        if (k === 'dim') { op *= 1 - .65 * s; continue; }   // the loser fades while the winner pulses
        if (k === 'glow') { const c = el.dataset.gc || 'currentColor', g = s * +(el.dataset.gs || 1);  // team colour halo; gs = strength
          const br = +(el.dataset.gb ?? .5);          // gb = brightness boost (0 for already-glowing text)
          el.style.filter = g ? `brightness(${1 + br * g}) drop-shadow(0 0 ${28 * g}px ${c}) drop-shadow(0 0 ${70 * g}px ${c})` : '';
          sc *= 1 + .04 * s; continue; }
        if (k === 'slideL') { tx -= (1 - e) * 1200; op *= clamp(p * 3); }
        else if (k === 'slideR') { tx += (1 - e) * 1200; op *= clamp(p * 3); }
        else if (k === 'fadeUp') { ty += (1 - e) * 70; op *= e; }
        else if (k === 'slam') { sc *= 1 + (1 - e) * 1.6; op *= clamp(p * 4); }
        else if (k === 'pop') { sc *= p <= 0 ? 0 : back(p); op *= p > 0 ? 1 : 0; }
        else if (k === 'wipe') { clip = `inset(0 ${(1 - e) * 100}%% 0 0)`; }
        else if (k === 'drop') { ty -= (1 - bounce(p)) * 1500; }
        else if (k === 'count') { const to = +el.dataset.to;
          if (!isNaN(to)) el.textContent = String(Math.round(to * e)); }
        else if (k === 'flicker') {               // a neon tube catching: deterministic stutter, then on
          const f = Math.floor(p * 14);
          op *= p >= 1 ? 1 : p <= 0 ? 0 : ([0,1,0,0,1,1,0,1,1,1,0,1,1,1][f] ? 1 : .12); }
      }
      el.style.translate = `${tx}px ${ty}px`; el.style.scale = String(sc);
      el.style.opacity = String(op * +el.dataset.o); el.style.clipPath = clip || '';
    }
  };
})();
"""


ENTER, PULSE, PULSES, OUT = 2.6, 3.6, 2, 0.9   # entrance as before; two slow breaths
SECONDS = ENTER + PULSE * PULSES + OUT          # 10.7 s


def film(page, html, out, seconds=SECONDS, fps=30, size=(1080, 1350)):
    """Render `html` (a full document) to a seamlessly looping H.264 MP4 at `out`. Returns the path."""
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.set_content(html)
    page.wait_for_timeout(300)                     # fonts
    hold = ENTER + PULSE * PULSES
    page.evaluate(ANIM_JS % {"enter": ENTER, "hold": hold, "out": seconds - hold, "pulse": PULSE})
    tmp = pathlib.Path(tempfile.mkdtemp())
    try:
        for i in range(round(seconds * fps)):
            page.evaluate(f"__seek({i / fps})")
            page.screenshot(path=str(tmp / f"f{i:04d}.jpg"), type="jpeg", quality=92)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(tmp / "f%04d.jpg"),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", str(out)], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out
