"""Animated covers: the still cover HTML plus `data-a` motion hints, filmed frame by frame.

An element opts in with  data-a="kind:delay:duration"  (several joined with "|").
Kinds: slideL slideR fadeUp slam pop wipe drop count flicker split drift (glow and dim are optional emphasis, unused for now).
Without the animator the attributes do nothing, so stills are unchanged.

Timeline (one seamless loop, since Instagram always repeats videos):
  0 – ENTER   entrance; every element ends at its still state
  ENTER – HOLD  the finished cover, the whole slide gently breathing (whole pulses, rest to rest)
  HOLD – END  outro: the entrance played back fast in reverse, ending on the empty first frame
Stories play once and move on, so film(..., loop=False) leaves the outro out and ends on the finished cover.
"""
import pathlib
import shutil
import subprocess
import tempfile

ANIM_JS = r"""
(() => {
  const els = [...document.querySelectorAll('[data-a]')];
  els.forEach(el => { el.dataset.o = getComputedStyle(el).opacity; el.dataset.to = el.textContent.trim();
    el.dataset.cp = el.style.clipPath || ''; el.dataset.fi = el.style.filter || ''; });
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
      const own = el.dataset.a.split(':');
      if (own[0] === 'split') {                    // background: the colour split travels data-from percent to its place
        const off = +el.dataset.from * (1 - out3(clamp((te - +own[1]) / +own[2])));
        el.dataset.bg = el.dataset.bg || el.style.background;
        el.style.background = el.dataset.bg.replace(/([\d.]+)%%/g, (m, v) => +v === 0 || +v === 100 ? m : `${+v + off}%%`); continue; }
      if (own[0] === 'drift') { el.style.backgroundPosition = `${+own[1] * t}px 0`; continue; }   // px per second, never stops
      let tx = 0, ty = 0, sc = 1, op = 1, clip = null;
      for (const spec of el.dataset.a.split('|')) {
        const [k, d, u] = spec.split(':'); const p = clamp((te - +d) / +u), e = out3(p);
        if (k === 'dim') { op *= 1 - .65 * s; continue; }   // the loser fades while the winner pulses
        if (k === 'glow') { const c = el.dataset.gc || 'currentColor', g = s * +(el.dataset.gs || 1);  // team colour halo; gs = strength
          const br = +(el.dataset.gb ?? .5);          // gb = brightness boost (0 for already-glowing text)
          el.style.filter = g ? `${el.dataset.fi} brightness(${1 + br * g}) drop-shadow(0 0 ${28 * g}px ${c}) drop-shadow(0 0 ${70 * g}px ${c})` : el.dataset.fi;
          sc *= 1 + .04 * s; continue; }
        if (k === 'slideL') { tx -= (1 - e) * 1200; op *= clamp(p * 3); }
        else if (k === 'slideR') { tx += (1 - e) * 1200; op *= clamp(p * 3); }
        else if (k === 'fadeUp') { ty += (1 - e) * 70; op *= e; }
        else if (k === 'slam') { sc *= 1 + (1 - e) * 1.6; op *= clamp(p * 4); }
        else if (k === 'pop') { sc *= p <= 0 ? 0 : back(p); op *= p > 0 ? 1 : 0; }
        else if (k === 'wipe') { if (p < 1 && !el.dataset.cp) clip = `inset(0 ${(1 - e) * 100}%% 0 0)`;
          if (el.dataset.cp) op *= e; }   // a shape with its own clip outline fades in instead
        else if (k === 'drop') { ty -= (1 - bounce(p)) * 1500; }
        else if (k === 'count') { const to = +el.dataset.to;
          if (!isNaN(to)) el.textContent = String(Math.round(to * e)); }
        else if (k === 'flicker') {               // a neon tube catching: deterministic stutter, then on
          const f = Math.floor(p * 14);
          op *= p >= 1 ? 1 : p <= 0 ? 0 : ([0,1,0,0,1,1,0,1,1,1,0,1,1,1][f] ? 1 : .12); }
      }
      el.style.translate = `${tx}px ${ty}px`; el.style.scale = String(sc);
      el.style.opacity = String(op * +el.dataset.o); el.style.clipPath = clip || el.dataset.cp;
    }
  };
})();
"""


# How each style's pieces enter when its template has no hand-placed data-a hints.
STYLE_MOTION = {
    "swiss": "fadeUp", "newspaper": "wipe", "sportspaper": "wipe", "brutal": "slam", "broadcast": "slide",
    "riso": "slide", "chart": "fadeUp", "minimal": "fadeUp", "card": "drop", "construct": "slide", "comic": "pop",
    "split": "slide", "stack": "slide", "scorebug": "slide", "bracket": "slide", "stamp": "slam", "magazine": "fadeUp",
    "gradient": "fadeUp", "pixel": "flicker", "court": "pop", "receipt": "drop", "tape": "pop", "outline": "wipe",
    "bauhaus": "pop", "fighter": "slide", "typo": "wipe",
}

AUTO_JS = r"""
(flavor) => {
  const slide = document.querySelector('.slide'); if (!slide || slide.querySelector('[data-a]')) return 0;
  const pieces = [...slide.children].filter(c => !c.matches('[data-league-tab]') && !/@pro_sport/.test(c.textContent));
  pieces.sort((x, y) => x.getBoundingClientRect().top - y.getBoundingClientRect().top);
  const step = Math.min(.2, 1.6 / Math.max(1, pieces.length)); let n = 0;
  pieces.forEach((c, i) => {
    const d = (.1 + i * step).toFixed(2), text = c.textContent.trim().length > 0;
    let k = flavor;
    if (!text) k = flavor === 'drop' ? 'fadeUp' : 'wipe';          // shapes and stripes sweep in
    else if (flavor === 'slide') { const side = c.dataset.team || (c.querySelector('[data-team]') || {dataset: {}}).dataset.team;
      k = side === 'home' ? 'slideR' : side === 'away' ? 'slideL' : 'fadeUp'; }
    const u = {drop: 1.0, slam: .45, pop: .5, flicker: .8, wipe: .7}[k] || .6;
    c.dataset.a = `${k}:${d}:${u}`; n++;
    for (const el of c.querySelectorAll('*')) {                      // big numbers count up
      if (el.children.length || !/^\d{1,3}$/.test(el.textContent.trim())) continue;
      if (parseFloat(getComputedStyle(el).fontSize) < 90 || el.closest('svg')) continue;
      el.dataset.a = `count:${(+d + .1).toFixed(2)}:1.0`;
    }
  });
  return n;
}
"""

ENTER, PULSE, PULSES, OUT = 2.6, 3.6, 2, 0.9   # entrance as before; two slow breaths
SECONDS = ENTER + PULSE * PULSES + OUT          # 10.7 s


def film(page, html, out, seconds=None, fps=30, size=(1080, 1350), style=None, loop=True):
    """Render `html` (a full document) to an H.264 MP4 at `out`, within Instagram's video rules. Returns the path.
    loop=True ends on the first frame (feed videos repeat); loop=False ends on the finished cover (stories)."""
    seconds = seconds or (SECONDS if loop else SECONDS - OUT)
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.set_content(html)
    page.wait_for_timeout(300)                     # fonts
    page.evaluate(AUTO_JS, STYLE_MOTION.get(style, "fadeUp"))   # no-op where the template has its own hints
    hold = ENTER + PULSE * PULSES
    page.evaluate(ANIM_JS % {"enter": ENTER, "hold": hold if loop else seconds + 1, "out": (seconds - hold) or 1, "pulse": PULSE})
    tmp = pathlib.Path(tempfile.mkdtemp())
    try:
        for i in range(round(seconds * fps)):
            page.evaluate(f"__seek({i / fps})")
            page.screenshot(path=str(tmp / f"f{i:04d}.jpg"), type="jpeg", quality=92)
        # bt709 so team colours match the still; silent AAC track, no edit list and index first: Instagram's specs
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(tmp / "f%04d.jpg"),
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest",
                        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-maxrate", "20M", "-bufsize", "20M",
                        "-bf", "0", "-flags", "+cgop", "-c:a", "aac", "-b:a", "128k",
                        "-use_editlist", "0", "-movflags", "+faststart", str(out)], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out
