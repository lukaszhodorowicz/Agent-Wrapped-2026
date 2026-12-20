#!/usr/bin/env python3
"""Klatki z animowanej karty HTML (1080 x 1920) dla krytyków, którzy widzą tylko obrazy.

Co powstaje w katalogu --wyjscie:
  tNN.N.png     klatki co --co sekund od startu animacji (t00.0.png, t00.5.png, ...)
  arkusz.png    siatka wszystkich klatek z czasem podpisanym pod każdą
  koniec.png    gotowy kadr z ?static w pełnym 1080 x 1920
  nagranie.mp4  (tylko z --mp4) nagranie h264, 30 kl./s, od startu animacji

Czas zero: strona ładuje się, karta rusza sama po wczytaniu czcionek. Wtedy
włączamy nagrywanie ekranu przeglądarki (CDP screencast, każda klatka ma
znacznik czasu zegara przeglądarki), naciskamy R (odtworzenie od początku) i z
zapisu zdarzenia `play` na #card bierzemy chwilę startu. Czas klatki to jej
znacznik minus ta chwila, więc nie zależy od tego, jak długo trwa zrzut.

Przykłady:
  klatki.py karty/tokeny.html?p=3&k=1 --wyjscie /tmp/k --czas 8 --mp4
  klatki.py /sciezka/pazur-dni.html --wyjscie /tmp/k --co 0.25 --szerokosc 360
  klatki.py http://localhost:8000/karta.html?p=2 --wyjscie /tmp/k
  klatki.py karty/tokeny.html --wyjscie /tmp/k --czas 14 --co 2 --szerokosc 1080 --mp4 --zwolnij 10
"""
import argparse
import asyncio
import io
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import narzedzia  # noqa: E402

# Zapis chwili każdego zdarzenia `play` (faza przechwytywania, bo zdarzenie nie bąbelkuje).
# __t0 to PRAWDZIWY czas (epoka, jak znaczniki nagrania), także przy zwolnieniu.
# Przy zwolnieniu (N > 1) skrypt, uruchamiany przed kodem strony, zwalnia zegary i opóźnienia
# stron N razy: performance.now, Date.now / new Date(), znaczniki rAF, setTimeout, setInterval.
JS_INIT = """
(() => {
const N = __N__;
const realPerf = performance.now.bind(performance);
const realDate = Date.now.bind(Date);
const p0 = realPerf(), d0 = realDate();
window.__realNow = () => performance.timeOrigin + realPerf();
window.__plays = 0; window.__t0 = 0;
document.addEventListener('play', () => {
  window.__t0 = window.__realNow();
  window.__plays++;
}, true);
if (N === 1) return;
const slowPerf = () => p0 + (realPerf() - p0) / N;
performance.now = slowPerf;
const RealDate = Date;
class SlowDate extends RealDate {
  constructor(...a) { if (a.length === 0) super(d0 + (realDate() - d0) / N); else super(...a); }
  static now() { return d0 + (realDate() - d0) / N; }
}
window.Date = SlowDate;
const raf = window.requestAnimationFrame.bind(window);
window.requestAnimationFrame = (cb) => raf(() => cb(slowPerf()));
const st = window.setTimeout.bind(window), si = window.setInterval.bind(window);
window.setTimeout = (f, d, ...a) => st(f, (+d || 0) * N, ...a);
window.setInterval = (f, d, ...a) => si(f, (+d || 0) * N, ...a);
})();
"""


def adres(wej: str, dopisek: str = "") -> str:
    """Adres http bez zmian albo ścieżka pliku zamieniona na file:// z zachowaniem parametrów."""
    if wej.startswith(("http://", "https://", "file://")):
        baza, _, query = wej.partition("?")
    else:
        sciezka, _, query = wej.partition("?")
        baza = "file://" + quote(str(Path(sciezka).expanduser().resolve()))
    if dopisek:
        query = query + "&" + dopisek if query else dopisek
    return baza + ("?" + query if query else "")


def nazwa_klatki(t: float, co: float) -> str:
    dec = 1 if abs(co * 10 - round(co * 10)) < 1e-9 else 2
    return f"t{t:0{3 + dec}.{dec}f}.png"


def wybierz(ts_list, t_cel, t0):
    """Indeks klatki dla chwili t_cel: ostatnia nie późniejsza niż cel, ale nie sprzed startu animacji."""
    idx = None
    for i, ts in enumerate(ts_list):
        if ts <= t_cel:
            idx = i
        else:
            break
    if idx is None or ts_list[idx] < t0:
        for i, ts in enumerate(ts_list):
            if ts >= t0:
                return i
        return idx if idx is not None else 0
    return idx


async def nagraj(url, szer, czas, zw=1.0, cele=()):
    """Zwraca (lista (ts, jpeg_bytes), t0, rozmiar); ts i t0 w sekundach PRAWDZIWEGO zegara.

    Czas animacji klatki = (ts - t0) / zw. `cele` to chwile animacji, dla których będą
    potrzebne klatki: reszta jest odrzucana na bieżąco (oszczędza pamięć przy długich nagraniach).
    """
    import base64
    import bisect
    from playwright.async_api import async_playwright

    wys = round(szer * 1920 / 1080)
    cele_real = None  # po ustaleniu t0: posortowane chwile prawdziwego zegara
    async with async_playwright() as p:
        b = await narzedzia.launch(
            p, headless=True,
            args=["--no-sandbox", "--hide-scrollbars", "--autoplay-policy=no-user-gesture-required", "--allow-file-access-from-files"],
        )
        ctx = await b.new_context(viewport={"width": szer, "height": wys}, device_scale_factor=1)
        page = await ctx.new_page()
        await page.add_init_script(JS_INIT.replace("__N__", repr(float(zw))))
        cdp = await ctx.new_cdp_session(page)

        async def zwolnij_css():  # animacje CSS i Web Animations (w tym kamera cam.animate)
            if zw != 1:
                await cdp.send("Animation.enable")
                await cdp.send("Animation.setPlaybackRate", {"playbackRate": 1.0 / zw})

        await zwolnij_css()
        await page.goto(url, wait_until="load")
        await zwolnij_css()
        try:  # karta rusza sama po czcionkach (najpóźniej po 1,2 s, przy zwolnieniu N razy dłużej)
            await page.wait_for_function("window.__plays > 0", timeout=4000 + 1500 * zw)
        except Exception:
            print("Uwaga: karta nie ruszyła sama, klikam #card.", file=sys.stderr)
            await page.click("#card", timeout=3000)
            await page.wait_for_function("window.__plays > 0", timeout=3000)
        await page.evaluate("document.fonts ? document.fonts.ready.then(() => 1) : 1")

        klatki = []
        stan = {"t0": None, "pierwsza": None}

        def przytnij():
            """Wyrzuca poprzednią klatkę, jeśli żaden cel nie wypada w jej przedziale."""
            if cele_real is None or len(klatki) < 2:
                return
            prev, nowa_k = klatki[-2], klatki[-1]
            if prev[0] < stan["t0"] or prev is stan["pierwsza"]:
                return
            i = bisect.bisect_left(cele_real, prev[0])
            if not (i < len(cele_real) and cele_real[i] < nowa_k[0]):
                del klatki[-2]

        def na_klatke(ev):
            klatki.append((ev["metadata"]["timestamp"], base64.b64decode(ev["data"])))
            if stan["t0"] is not None and stan["pierwsza"] is None and klatki[-1][0] >= stan["t0"]:
                stan["pierwsza"] = klatki[-1]
            przytnij()
            async def potwierdz(sid=ev["sessionId"]):
                try:
                    await cdp.send("Page.screencastFrameAck", {"sessionId": sid})
                except Exception:  # przeglądarka już zamknięta
                    pass

            asyncio.ensure_future(potwierdz())

        cdp.on("Page.screencastFrame", na_klatke)
        await cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "everyNthFrame": 1})
        await asyncio.sleep(0.5)

        przed = await page.evaluate("window.__plays")
        await page.keyboard.press("r")  # odtworzenie od początku, wysyła `play` na #card
        await page.wait_for_function(f"window.__plays > {przed}", timeout=3000 + 1500 * zw)
        t0 = await page.evaluate("window.__t0") / 1000.0
        stan["t0"] = t0
        cele_real = sorted(t0 + c * zw for c in cele)
        while time.time() < t0 + (czas + 0.4) * zw:
            await asyncio.sleep(0.05)
        await cdp.send("Page.stopScreencast")
        await asyncio.sleep(0.1)
        await b.close()
    return klatki, t0, (szer, wys)


async def kadr_koncowy(url_static, plik):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        b = await narzedzia.launch(p, headless=True,
                                   args=["--no-sandbox", "--hide-scrollbars", "--allow-file-access-from-files"])
        page = await b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        await page.goto(url_static, wait_until="load")
        await page.evaluate("document.fonts ? document.fonts.ready.then(() => 1) : 1")
        await asyncio.sleep(0.6)
        await page.screenshot(path=str(plik))
        await b.close()


def arkusz(pliki_czasy, wyj, szer_kom=300, kolumny=6):
    from PIL import Image, ImageDraw, ImageFont

    n = len(pliki_czasy)
    kol = min(kolumny, n)
    wier = -(-n // kol)
    wys_kom = round(szer_kom * 1920 / 1080)
    rozmiar_czcionki = max(18, round(szer_kom * 0.14))
    czcionka = None
    for sc in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if Path(sc).exists():
            czcionka = ImageFont.truetype(sc, rozmiar_czcionki)
            break
    if czcionka is None:
        czcionka = ImageFont.load_default(size=rozmiar_czcionki)
    odstep, podpis = 12, rozmiar_czcionki + 16
    W = kol * (szer_kom + odstep) + odstep
    H = wier * (wys_kom + podpis + odstep) + odstep
    obraz = Image.new("RGB", (W, H), (28, 28, 32))
    d = ImageDraw.Draw(obraz)
    for i, (plik, t) in enumerate(pliki_czasy):
        x = odstep + (i % kol) * (szer_kom + odstep)
        y = odstep + (i // kol) * (wys_kom + podpis + odstep)
        k = Image.open(plik).convert("RGB").resize((szer_kom, wys_kom), Image.LANCZOS)
        obraz.paste(k, (x, y))
        tekst = f"{t:.1f} s" if abs(t * 10 - round(t * 10)) < 1e-9 else f"{t:.2f} s"
        d.text((x + 6, y + wys_kom + 4), tekst, fill=(255, 255, 255), font=czcionka)
    obraz.save(wyj)


def mp4(klatki, t0, czas, wyj, rozmiar, zw=1.0, fps=30):
    ts_list = [k[0] for k in klatki]
    cmd = [narzedzia.ffmpeg(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps),
           "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", str(wyj)]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(round(czas * fps))):  # czas animacji i/fps = prawdziwy czas i/fps * zw
        pr.stdin.write(klatki[wybierz(ts_list, t0 + i / fps * zw, t0)][1])
    pr.stdin.close()
    if pr.wait() != 0:
        raise RuntimeError("ffmpeg zwrócił błąd przy składaniu MP4")


def main():
    ap = argparse.ArgumentParser(description="Klatki, arkusz i kadr końcowy z animowanej karty HTML.",
                                 epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("adres", help="adres http albo ścieżka pliku z parametrami (np. karty/tokeny.html?p=3&k=1)")
    ap.add_argument("--wyjscie", required=True, help="katalog na wyniki (zostanie utworzony)")
    ap.add_argument("--co", type=float, default=0.5, help="odstęp klatek w sekundach (domyślnie 0,5)")
    ap.add_argument("--czas", type=float, default=10.0, help="długość w sekundach (domyślnie 10)")
    ap.add_argument("--szerokosc", type=int, default=540, help="szerokość klatki w px (domyślnie 540)")
    ap.add_argument("--zwolnij", type=float, default=1.0, metavar="N",
                    help="animacja strony biegnie N razy wolniej, nagranie trwa N razy dłużej, "
                         "czasy klatek i MP4 liczone w czasie animacji (domyślnie 1 = bez zwolnienia)")
    ap.add_argument("--mp4", action="store_true", help="zapisz też nagranie.mp4 (h264)")
    a = ap.parse_args()

    if a.co <= 0 or a.czas <= 0 or a.szerokosc < 100:
        ap.error("--co i --czas muszą być dodatnie, --szerokosc co najmniej 100")
    if a.zwolnij < 1:
        ap.error("--zwolnij musi być co najmniej 1")
    if not a.adres.startswith(("http://", "https://", "file://")):
        if not Path(a.adres.partition("?")[0]).expanduser().exists():
            ap.error(f"nie ma pliku: {a.adres.partition('?')[0]}")
    if a.mp4:
        narzedzia.ffmpeg()  # brak ffmpeg = jedno zdanie z instrukcją instalacji; Chrome nie jest wymagany (Playwright ma własny)
    try:
        import playwright, PIL  # noqa: F401,E401
    except ImportError as e:
        ap.error(f"brak biblioteki Pythona: {e.name}")

    wyj = Path(a.wyjscie).expanduser().resolve()
    wyj.mkdir(parents=True, exist_ok=True)
    url = adres(a.adres)

    zw = a.zwolnij
    n = int(a.czas / a.co + 1e-9) + 1
    cele = [k * a.co for k in range(n)]
    if a.mp4:
        cele += [i / 30 for i in range(int(round(a.czas * 30)))]
    print(f"Nagrywam {url} ({a.czas:g} s animacji, zwolnienie {zw:g}x, ok. {a.czas * zw:.0f} s pracy)...")
    klatki, t0, rozmiar = asyncio.run(nagraj(url, a.szerokosc, a.czas, zw, cele))
    if not klatki:
        sys.exit("Błąd: przeglądarka nie oddała żadnej klatki.")
    ts_list = [k[0] for k in klatki]
    print(f"Zachowano {len(klatki)} klatek nagrania, start animacji w {t0:.3f} (zegar przeglądarki).")

    from PIL import Image
    pliki_czasy = []
    for k in range(n):
        t = k * a.co
        i = wybierz(ts_list, t0 + t * zw, t0)
        plik = wyj / nazwa_klatki(t, a.co)
        Image.open(io.BytesIO(klatki[i][1])).convert("RGB").save(plik)
        pliki_czasy.append((plik, t))
        print(f"  t={t:5.2f} s -> klatka z {(ts_list[i] - t0) / zw:+.3f} s")

    wyniki = [p for p, _ in pliki_czasy]
    ark = wyj / "arkusz.png"
    arkusz(pliki_czasy, ark)
    wyniki.append(ark)

    koniec = wyj / "koniec.png"
    asyncio.run(kadr_koncowy(adres(a.adres, "static"), koniec))
    wyniki.append(koniec)

    if a.mp4:
        film = wyj / "nagranie.mp4"
        mp4(klatki, t0, a.czas, film, rozmiar, zw)
        wyniki.append(film)

    print("\nGotowe, pliki:")
    for p in wyniki:
        print(f"  {p}")


if __name__ == "__main__":
    main()
