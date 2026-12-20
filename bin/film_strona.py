"""Strona w Chrome dla bin/film.py: wirtualny zegar, notatki tekstów kart, nagranie karty i przejścia."""
import asyncio
import base64
import json
import sys
import time
from pathlib import Path

SZ, WYS = 1080, 1920
JAKOSC = 95  # JPEG klatek pośrednich

# Wirtualny zegar strony. Czas płynie tylko w __v.step(ms). Animacje CSS i Web Animations dostają
# początek w chwili, w której pierwszy raz się pojawiły, i są pauzowane i ustawiane na czas zegara.
ZEGAR_JS = r"""
(() => {
  let vt = 0;
  const realPerf = performance.now.bind(performance);
  const base = realPerf();
  const dBase = Date.now();
  performance.now = () => base + vt;
  const RD = Date;
  class VDate extends RD {
    constructor(...a) { if (a.length === 0) super(dBase + vt); else super(...a); }
    static now() { return dBase + vt; }
  }
  window.Date = VDate;
  let seq = 0;
  const timers = new Map();
  window.setTimeout = (f, d, ...a) => { const id = ++seq; timers.set(id, { due: vt + Math.max(0, +d || 0), f, a, seq: id }); return id; };
  window.clearTimeout = (id) => { timers.delete(id); };
  window.setInterval = (f, d, ...a) => { const id = ++seq; const iv = Math.max(1, +d || 0); timers.set(id, { due: vt + iv, f, a, iv, seq: id }); return id; };
  window.clearInterval = (id) => { timers.delete(id); };
  let rseq = 0, rafs = new Map();
  window.requestAnimationFrame = (cb) => { const id = ++rseq; rafs.set(id, cb); return id; };
  window.cancelAnimationFrame = (id) => { rafs.delete(id); };
  window.__plays = 0;
  document.addEventListener("play", () => { window.__plays++; }, true);
  const seen = new WeakMap();
  let lastAct = 0, finEnd = 0;
  const errs = [];
  const call = (f, a) => { try { typeof f === "function" ? f(...a) : (0, eval)(f); } catch (e) { errs.push(String(e && e.stack || e)); } };
  // Chwila ostatniej WIDOCZNEJ zmiany animacji (ms od jej startu), null = animacja nic nie rysuje.
  // Animacja bez klatek kluczowych to zegar karty (np. bębny okładki). Gdy ostatnie klatki kluczowe są
  // takie same (kamera trzyma pełny kadr do 13 s), animacja kończy się wizualnie na pierwszej z nich.
  const NIE = ["offset", "computedOffset", "easing", "composite"];
  const stan = (k) => { const o = {}; for (const p in k) if (!NIE.includes(p)) o[p] = k[p]; return JSON.stringify(o); };
  const ostatniaZmiana = (a, t) => {
    const kf = a.effect.getKeyframes ? a.effect.getKeyframes() : [];
    if (!kf.length) return null;
    const tm = a.effect.getTiming ? a.effect.getTiming() : {};
    const prosta = t.iterations === 1 && (!tm.direction || tm.direction === "normal") && (!tm.easing || tm.easing === "linear")
      && (t.fill === "forwards" || t.fill === "both");
    if (!prosta) return t.endTime;
    const last = stan(kf[kf.length - 1]);
    let i = kf.length - 1;
    while (i > 0 && stan(kf[i - 1]) === last) i--;
    const off = kf[i].computedOffset != null ? kf[i].computedOffset : kf[i].offset;
    return t.delay + t.duration * (off == null ? 1 : off);
  };
  const register = () => {
    for (const a of document.getAnimations()) {
      if (seen.has(a)) continue;
      seen.set(a, vt);
      const t = a.effect && a.effect.getComputedTiming ? a.effect.getComputedTiming() : null;
      if (!t || !isFinite(t.endTime)) continue; // animacje bez końca (glitch, mruganie) nie wydłużają karty
      const z = ostatniaZmiana(a, t);
      if (z != null) finEnd = Math.max(finEnd, vt + z / Math.abs(a.playbackRate || 1));
    }
  };
  const sync = () => {
    register();
    for (const a of document.getAnimations()) {
      const s = seen.get(a);
      if (a.playState !== "paused") a.pause();
      a.currentTime = Math.max(0, (vt - s) * (a.playbackRate || 1));
    }
  };
  window.__v = {
    now: () => vt,
    sync,
    step(target) {
      for (;;) {
        let best = null;
        for (const [id, t] of timers)
          if (t.due <= target && (!best || t.due < best[1].due || (t.due === best[1].due && t.seq < best[1].seq))) best = [id, t];
        if (!best) break;
        const [id, t] = best;
        vt = Math.max(vt, t.due);
        if (t.iv) t.due += t.iv; else timers.delete(id);
        lastAct = vt;
        call(t.f, t.a);
        register();
      }
      vt = Math.max(vt, target);
      const cbs = [...rafs.values()];
      rafs = new Map();
      if (cbs.length) lastAct = vt;
      for (const cb of cbs) call(cb, [base + vt]);
      sync();
      let timeouts = 0;
      for (const t of timers.values()) if (!t.iv) timeouts++;
      return { vt, rafs: rafs.size, timeouts, finEnd, lastAct, errs: errs.splice(0) };
    },
  };
})();
"""

# Stan tekstów karty w jednej klatce. Dla każdego węzła tekstu: klucz, grupa (najbliższy przodek
# blokowy), treść, prostokąt na ekranie, prostokąt w układzie karty bez kamery (.cam), krycie,
# rozmycie, część niezasłonięta przez przycięcie, zasłonięcie przez płótno, ukrycie, pominięcie,
# skrót clip-path przodków.
PROBA_JS = r"""
window.__probe = (() => {
  const ids = new WeakMap();
  let nid = 0;
  const eid = (e) => { let v = ids.get(e); if (!v) { v = ++nid; ids.set(e, v); } return v; };
  const BLOCK = /^(block|flex|grid|list-item|table|flow-root|table-cell)$/;
  const blurPx = (f) => { let m, mx = 0; const re = /blur\(([\d.]+)px\)/g; while ((m = re.exec(f || ""))) mx = Math.max(mx, +m[1]); return mx; };
  const hash = (s) => { let h = 0; for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0; return s ? String(h >>> 0) : ""; };
  const isect = (a, b) => [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
  const area = (r) => Math.max(0, r[2] - r[0]) * Math.max(0, r[3] - r[1]);
  const r1 = (x) => Math.round(x * 10) / 10;
  return () => {
    const card = document.getElementById("card");
    if (!card) return [];
    const sel = window.__pomin || "";
    const cam = card.querySelector(".cam") || document.getElementById("cam");
    const cr = card.getBoundingClientRect();
    let toCam = (x, y) => [x - cr.left, y - cr.top];
    if (cam) {
      const cs = getComputedStyle(cam);
      if (cs.transform && cs.transform !== "none") {
        const inv = new DOMMatrix(cs.transform).inverse();
        const o = cs.transformOrigin.split(" ").map(parseFloat);
        let cx = 0, cy = 0, e = cam;
        while (e && e !== card) { cx += e.offsetLeft; cy += e.offsetTop; e = e.offsetParent; }
        const ox = cx + o[0], oy = cy + o[1];
        toCam = (x, y) => { const p = inv.transformPoint(new DOMPoint(x - cr.left - ox, y - cr.top - oy)); return [p.x + ox, p.y + oy]; };
      }
    }
    const covers = [...card.querySelectorAll("canvas")]
      .filter((c) => { const s = getComputedStyle(c); return s.display !== "none" && s.visibility === "visible" && +s.opacity > 0.05; })
      .map((c) => { const r = c.getBoundingClientRect(); return { el: c, r: [r.left, r.top, r.right, r.bottom] }; });
    // płótno zasłania tekst tylko wtedy, gdy jest w dokumencie po nim (rysuje się później)
    const memo = new Map();
    const info = (el) => {
      if (memo.has(el)) return memo.get(el);
      const cs = getComputedStyle(el);
      const up = el === card || !el.parentElement ? { op: 1, blur: 0, clip: "", rect: null } : info(el.parentElement);
      const own = {
        op: up.op * +cs.opacity,
        blur: Math.max(up.blur, blurPx(cs.filter)),
        clip: cs.clipPath && cs.clipPath !== "none" ? up.clip + "|" + cs.clipPath : up.clip,
        rect: up.rect,
      };
      if (cs.overflowX !== "visible" || cs.overflowY !== "visible") {
        const r = el.getBoundingClientRect();
        const rr = [r.left, r.top, r.right, r.bottom];
        own.rect = own.rect ? isect(own.rect, rr) : rr;
      }
      memo.set(el, own);
      return own;
    };
    const out = [];
    const tw = document.createTreeWalker(card, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    let n;
    while ((n = tw.nextNode())) {
      const t = n.nodeValue;
      if (!t || !t.trim()) continue;
      const pe = n.parentElement;
      if (!pe || pe.closest("svg,script,style,noscript")) continue;
      range.selectNodeContents(n);
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (const r of range.getClientRects()) {
        if (r.width < 0.5 && r.height < 0.5) continue;
        x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom);
      }
      if (x0 === Infinity) continue;
      let g = pe;
      while (g && g !== card && !BLOCK.test(getComputedStyle(g).display)) g = g.parentElement;
      let idx = 0;
      for (let c = pe.firstChild; c && c !== n; c = c.nextSibling) if (c.nodeType === 3) idx++;
      const I = info(pe);
      const pts = [toCam(x0, y0), toCam(x1, y0), toCam(x0, y1), toCam(x1, y1)];
      const cx0 = Math.min(...pts.map((p) => p[0])), cy0 = Math.min(...pts.map((p) => p[1]));
      const cx1 = Math.max(...pts.map((p) => p[0])), cy1 = Math.max(...pts.map((p) => p[1]));
      const rect = [x0, y0, x1, y1];
      const frac = I.rect ? area(isect(I.rect, rect)) / Math.max(1e-6, area(rect)) : 1;
      const covered = covers.some((c) => area(isect(c.r, rect)) > 0
        && (c.el.compareDocumentPosition(pe) & Node.DOCUMENT_POSITION_PRECEDING)) ? 1 : 0;
      const hidden = getComputedStyle(pe).visibility !== "visible" ? 1 : 0;
      const excl = sel && pe.closest(sel) ? 1 : 0;
      out.push([eid(pe) + ":" + idx, eid(g), t.replace(/\s+/g, " ").trim(),
        r1(x0), r1(y0), r1(x1), r1(y1), r1(cx0), r1(cy0), r1(cx1), r1(cy1),
        Math.round(I.op * 1000) / 1000, r1(I.blur), Math.round(frac * 1000) / 1000, covered, hidden, excl, hash(I.clip)]);
    }
    return out;
  };
})();
"""

INFO_JS = r"""
(() => {
  const c = document.getElementById("card");
  const cs = getComputedStyle(c);
  const p = c.querySelector(".panel");
  let panel = null;
  if (p) { const r = p.getBoundingClientRect(); panel = [r.left, r.top, r.width, r.height]; }
  return { bg: cs.getPropertyValue("--bg").trim(), acc: cs.getPropertyValue("--acc").trim(), panel };
})()
"""


async def nowa_strona(ctx, bledy):
    page = await ctx.new_page()
    page.on("pageerror", lambda e: bledy.append(str(e)))
    page.on("console", lambda m: bledy.append(m.text) if m.type == "error" else None)
    await page.add_init_script(ZEGAR_JS + PROBA_JS)
    return page


async def nagraj_karte(ctx, url, kat: Path, fps, pomin, zrzuty=True, maks_s=40.0, ogon_s=4.5, min_dlugosc_s=0.0):
    """Gra kartę na wirtualnym zegarze. Zapisuje k00000.jpg… (gdy zrzuty) i zwraca meta z notatkami tekstów."""
    bledy = []
    page = await nowa_strona(ctx, bledy)
    cdp = await ctx.new_cdp_session(page)
    await page.goto(url, wait_until="networkidle", timeout=90000)
    await page.evaluate("document.fonts ? document.fonts.ready.then(() => 1) : 1")
    await page.evaluate(f"window.__pomin = {json.dumps(pomin)}")
    for _ in range(3):
        await page.evaluate("__v.step(0)")
    try:  # karta rusza sama po czcionkach; czekamy na to, żeby nie ruszyła drugi raz w trakcie nagrania
        await page.wait_for_function("window.__plays > 0", timeout=20000)
    except Exception:
        await page.evaluate("__v.step(1300)")  # zapasowy start base.js po 1,2 s
    przed = await page.evaluate("window.__plays")
    await page.keyboard.press("r")  # odtworzenie od początku = zdarzenie play, czas zero
    if await page.evaluate("window.__plays") <= przed:
        await page.click("#card")
    await page.evaluate("__v.sync()")
    # czas zero: od nowa liczymy chwile końca animacji
    dt = 1000.0 / fps
    probki, i, koniec_anim, t_start = [], 0, None, time.time()
    t0 = await page.evaluate("__v.now()")
    while True:
        vt = t0 + i * dt
        st, pr = await page.evaluate(f"[__v.step({vt}), __probe()]")
        bledy.extend(st["errs"])
        probki.append(pr)
        if zrzuty:
            r = await cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": JAKOSC})
            (kat / f"k{i:05d}.jpg").write_bytes(base64.b64decode(r["data"]))
        cichy = st["rafs"] == 0 and st["timeouts"] == 0 and vt >= st["finEnd"]
        if koniec_anim is None and cichy:
            koniec_anim = max(st["finEnd"], st["lastAct"]) - t0
        t = i * dt
        if koniec_anim is not None and t >= max(koniec_anim + ogon_s * 1000, min_dlugosc_s * 1000):
            break
        if t >= maks_s * 1000:
            print(f"  Uwaga: animacja nie ucichła po {maks_s:g} s, przyjmuję koniec animacji = {maks_s:g} s.", file=sys.stderr)
            koniec_anim = koniec_anim or t
            break
        if i and i % 60 == 0:
            print(f"  {t / 1000:5.1f} s karty, {time.time() - t_start:5.0f} s pracy", flush=True)
        i += 1
    info = await page.evaluate(INFO_JS)
    await page.close()
    bg, acc = info["bg"].lower(), info["acc"]
    neon = info["bg"] if bg and bg not in ("#0a0a0a", "#000", "#000000") else (acc or "#D6FF2E")
    return {"n": len(probki), "koniec_anim_ms": koniec_anim, "neon": neon, "panel": info["panel"],
            "bledy": bledy[:20]}, probki


def nagraj_zwolnione(url, kat: Path, n, fps, zw):
    """Klatki karty przez klatki.py: prawdziwy zegar zwolniony zw razy, nagranie ekranu."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import klatki

    cele = [i / fps for i in range(n)]
    lista, t0, _ = asyncio.run(klatki.nagraj(url, SZ, n / fps, zw, cele))
    ts = [k[0] for k in lista]
    bledy = []
    for i in range(n):
        j = klatki.wybierz(ts, t0 + i / fps * zw, t0)
        bledy.append(abs((ts[j] - t0) / zw - i / fps))
        (kat / f"k{i:05d}.jpg").write_bytes(lista[j][1])
    return max(bledy) if bledy else 0.0


# ---------------------------------------------------------------- przejścia

async def renderuj_przejscie(ctx, srv, typ, kolor, punkt, rozmycie, a_klatki, b_klatki, kat: Path, fps):
    """a_klatki, b_klatki: ścieżki (względem robocze/) klatek warstw dla kolejnych klatek przejścia."""
    bledy = []
    page = await nowa_strona(ctx, bledy)
    cdp = await ctx.new_cdp_session(page)
    await page.goto(srv.url("karty/film.html"), wait_until="load")
    await page.evaluate("__v.step(0)")
    adr = lambda p: srv.url("robocze/" + p)
    await page.evaluate(f"__film.klatki({json.dumps(adr(a_klatki[0]))}, {json.dumps(adr(b_klatki[0]))})")
    dl = await page.evaluate(f"__film.start({json.dumps(typ)}, {json.dumps(kolor)}, {json.dumps(punkt)}, {rozmycie})")
    await page.evaluate("__v.sync()")
    for j in range(len(a_klatki)):
        await page.evaluate(f"__film.klatki({json.dumps(adr(a_klatki[j]))}, {json.dumps(adr(b_klatki[j]))})")
        st = await page.evaluate(f"__v.step({j * 1000.0 / fps})")
        bledy.extend(st["errs"])
        r = await cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": JAKOSC})
        (kat / f"p{j:03d}.jpg").write_bytes(base64.b64decode(r["data"]))
    await page.close()
    if bledy:
        print("  Błędy strony przejścia: " + " | ".join(bledy[:5]), file=sys.stderr)
    return dl


# ---------------------------------------------------------------- nieruchomy kadr karty

async def zrzut_png(ctx, url, plik: Path, czekaj_ms=1500):
    """Gotowy kadr karty (adres z ?static) jako PNG bez strat: zwykła strona, bez wirtualnego zegara."""
    bledy = []
    page = await ctx.new_page()
    page.on("pageerror", lambda e: bledy.append(str(e)))
    page.on("console", lambda m: bledy.append(m.text) if m.type == "error" else None)
    await page.goto(url, wait_until="load", timeout=90000)
    await page.evaluate("document.fonts ? document.fonts.ready.then(() => 1) : 1")
    await page.wait_for_timeout(czekaj_ms)
    await page.screenshot(path=str(plik), type="png", full_page=False)
    await page.close()
    return bledy
