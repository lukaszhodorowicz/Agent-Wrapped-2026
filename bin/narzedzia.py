"""Wykrywa zewnętrzne programy skilla (Chrome, ffmpeg, ffprobe) na Linuksie i Macu, bez ścieżek na sztywno.

Kolejność szukania ffmpeg (ffmpeg()):
  1. zmienna ROK_Z_AGENTEM_FFMPEG (ścieżka do istniejącego pliku),
  2. ffmpeg w PATH, a potem w katalogach z _KATALOGI (~/.local/bin, Homebrew, /usr/local/bin),
  3. binarka z pakietu pip imageio-ffmpeg (instaluje ją `sprawdz.py --instaluj`, gdy systemowego ffmpeg brak),
  4. brak: SystemExit z instrukcją instalacji.
ffmpeg_systemowy() robi tylko kroki 1-2 (bez imageio) i oddaje None zamiast SystemExit; sprawdz.py --instaluj
po tym decyduje, czy instalować imageio-ffmpeg.

ffprobe: ROK_Z_AGENTEM_FFPROBE, potem PATH i _KATALOGI. ffprobe() przy braku kończy SystemExit,
ffprobe_lub_none() oddaje None (pakiet imageio-ffmpeg ffprobe nie ma).

Chrome: ROK_Z_AGENTEM_CHROME (ścieżka albo "playwright"), potem PATH, potem ścieżki Maca; None = Chromium Playwrighta.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

_CHROME_NAZWY = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")
_CHROME_MAC = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
               "/Applications/Chromium.app/Contents/MacOS/Chromium")
_KATALOGI = (Path.home() / ".local" / "bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin"))


def _z_env(zmienna: str):
    """Ścieżka ze zmiennej środowiskowej, jeśli ustawiona i wskazuje istniejący plik."""
    s = os.environ.get(zmienna, "").strip()
    if s:
        p = Path(s).expanduser()
        if p.is_file():
            return str(p)
    return None


def chrome():
    """Ścieżka do Chrome albo Chromium; None = Playwright użyje własnej przeglądarki (playwright install chromium).

    ROK_Z_AGENTEM_CHROME=playwright wymusza przeglądarkę Playwrighta (bez executable_path).
    """
    if os.environ.get("ROK_Z_AGENTEM_CHROME", "").strip().lower() == "playwright":
        return None
    s = _z_env("ROK_Z_AGENTEM_CHROME")
    if s:
        return s
    for nazwa in _CHROME_NAZWY:
        s = shutil.which(nazwa)
        if s:
            return s
    for sc in _CHROME_MAC:
        if Path(sc).is_file():
            return sc
    return None


def _systemowy(nazwa: str, zmienna: str) -> str | None:
    """Program z zmiennej środowiskowej, z PATH albo ze stałych katalogów (_KATALOGI); None, gdy go nie ma."""
    s = _z_env(zmienna) or shutil.which(nazwa)
    if s:
        return s
    for kat in _KATALOGI:
        p = kat / nazwa
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def _program(nazwa: str, zmienna: str) -> str:
    s = _systemowy(nazwa, zmienna)
    if s:
        return s
    raise SystemExit(f"Brak programu {nazwa}: zainstaluj ffmpeg (Mac: brew install ffmpeg; "
                     f"Linux: sudo apt install ffmpeg) albo wskaż go zmienną {zmienna}.")


def ffmpeg_systemowy() -> str | None:
    """Ścieżka do ffmpeg z systemu (zmienna ROK_Z_AGENTEM_FFMPEG, PATH, _KATALOGI); None, gdy brak. Bez imageio-ffmpeg."""
    return _systemowy("ffmpeg", "ROK_Z_AGENTEM_FFMPEG")


def ffmpeg() -> str:
    """Ścieżka do ffmpeg: system (ffmpeg_systemowy), potem imageio-ffmpeg; brak = SystemExit z instrukcją instalacji."""
    s = ffmpeg_systemowy()
    if s:
        return s
    try:
        import imageio_ffmpeg  # opcjonalny pakiet pip; moduł działa też bez niego

        s = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001 — brak pakietu albo brak binarki w pakiecie = jak brak ffmpeg
        s = None
    if s:
        return s
    raise SystemExit("Brak programu ffmpeg: zainstaluj ffmpeg (Mac: brew install ffmpeg; "
                     "Linux: sudo apt install ffmpeg) albo wskaż go zmienną ROK_Z_AGENTEM_FFMPEG.")


def ffprobe() -> str:
    """Ścieżka do ffprobe; brak = SystemExit z instrukcją instalacji."""
    return _program("ffprobe", "ROK_Z_AGENTEM_FFPROBE")


def ffprobe_lub_none() -> str | None:
    """Ścieżka do ffprobe (zmienna ROK_Z_AGENTEM_FFPROBE, PATH, _KATALOGI); None, gdy brak."""
    return _systemowy("ffprobe", "ROK_Z_AGENTEM_FFPROBE")


def launch_args(**kw) -> dict:
    """Argumenty dla p.chromium.launch(**launch_args(headless=True, args=[...])): dodaje executable_path tylko gdy jest Chrome.

    Bez Chrome pole zostaje pominięte (Playwright przyjmuje też None, ale pominięcie jest czytelniejsze).
    """
    sc = chrome()
    if sc:
        kw["executable_path"] = sc
    return kw


async def launch(p, **kw):
    """Uruchamia Chromium w Playwright; brak przeglądarki Playwrighta daje jedno zdanie z poleceniem instalacji.

    Gdy przeglądarka z systemu nie wystartuje, jedna ponowna próba z Chromium Playwrighta.
    """
    args = launch_args(**kw)
    try:
        try:
            return await p.chromium.launch(**args)
        except Exception:
            if "executable_path" not in args:
                raise
            print("Przeglądarka z systemu nie wystartowała, próbuję Chromium Playwrighta.", file=sys.stderr)
            del args["executable_path"]
            return await p.chromium.launch(**args)
    except Exception as e:  # playwright.Error; import tylko tu, żeby moduł działał bez Playwrighta
        if "Executable doesn't exist" in str(e) or "playwright install" in str(e):
            raise SystemExit("Brak przeglądarki: zainstaluj Chrome albo uruchom: python3 -m playwright install chromium")
        raise
