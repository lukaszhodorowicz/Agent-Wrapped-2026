#!/usr/bin/env python3
"""Sprawdza, czy ten komputer ma wszystko do AI Wrapped, i podaje polecenia instalacji tego, czego brakuje.
Z opcją --instaluj instaluje brakujące części sam.

Zbieranie danych (zbierz_dane.py, polacz_dane.py, zloz_karty.py) potrzebuje tylko Pythona 3.9+.
Film, karty PNG i MP4 oraz strona (eksport.py, film.py, klatki.py) potrzebują jeszcze:
  - biblioteki playwright i Pillow (pip),
  - przeglądarki: Chrome albo Chromium Playwrighta (python3 -m playwright install chromium),
  - ffmpeg (systemowy albo z pakietu imageio-ffmpeg) i ffprobe.

Bez opcji skrypt tylko sprawdza i podaje polecenia. Kod wyjścia: 0 = wszystko jest, 1 = czegoś brakuje do filmu,
2 = za stary Python.

--instaluj  zakłada środowisko ~/.cache/rok-z-agentem/venv (ścieżkę zmienia zmienna ROK_Z_AGENTEM_VENV) albo
            używa istniejącego i instaluje w nim brakujące: playwright, Pillow oraz imageio-ffmpeg (tylko gdy
            w systemie nie ma ffmpeg). Gdy nie ma przeglądarki, instaluje Chromium Playwrighta. Gdy środowiska
            nie da się założyć (np. brak ensurepip na Debianie), próbuje pip install --user tym samym Pythonem.
            Wyjście pip i playwright idzie do dziennika, nie na terminal. Na końcu sprawdza, że Python ze
            środowiska importuje playwright i PIL, że przeglądarka startuje i że ffmpeg odpowiada.
            Skrypty filmu uruchamiaj potem tym Pythonem (ścieżkę podaje ostatnia linia bez --cicho).
            Kod wyjścia: 0 = gotowe, 1 = błąd (także za stary Python).
--cicho     cały zwykły wypis (OK/brak każdej pozycji, wyjście pip) idzie do dziennika
            ~/.cache/rok-z-agentem/log/sprawdz.log. Na sukces terminal zostaje pusty (kod 0). Przy błędzie jedna
            linia "Błąd: ... Szczegóły: <dziennik>." na stderr.

Przykład:
  python3 bin/sprawdz.py
  python3 bin/sprawdz.py --instaluj --cicho
"""
import argparse
import asyncio
import importlib.util
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

KATALOG_BIN = Path(__file__).resolve().parent
sys.path.insert(0, str(KATALOG_BIN))
import narzedzia  # noqa: E402

_TEST_BRAKUJACYCH = """\
import importlib.util, sys
print("BRAK:" + " ".join(m for m in sys.argv[1:] if importlib.util.find_spec(m) is None))
"""

_TEST_PRZEGLADARKI = """\
import asyncio, sys
sys.path.insert(0, sys.argv[1])
import narzedzia
from playwright.async_api import async_playwright


async def start():
    async with async_playwright() as p:
        b = await narzedzia.launch(p, headless=True)
        await b.close()


asyncio.run(start())
"""

_TEST_FFMPEG = """\
import sys
sys.path.insert(0, sys.argv[1])
import narzedzia
print("SCIEZKA:" + narzedzia.ffmpeg())
"""


class Wyjscie:
    """Kieruje tekst na terminal (bez --cicho) i do dziennika (zawsze, gdy jest otwarty)."""

    def __init__(self, cicho):
        self.cicho = cicho
        self.sciezka = None
        self._plik = None

    def otworz(self, opis):
        """Otwiera dziennik ~/.cache/rok-z-agentem/log/sprawdz.log; gdy się nie da, plik w katalogu tymczasowym."""
        katalog = Path.home() / ".cache" / "rok-z-agentem" / "log"
        try:
            katalog.mkdir(parents=True, exist_ok=True)
            sciezka = katalog / "sprawdz.log"
            plik = open(sciezka, "a", encoding="utf-8")
        except OSError:
            sciezka = Path(tempfile.gettempdir()) / "rok-z-agentem-sprawdz.log"
            try:
                plik = open(sciezka, "a", encoding="utf-8")
            except OSError:
                plik = None
        self.sciezka = sciezka
        self._plik = plik
        self.zapisz(f"=== {time.strftime('%Y-%m-%d %H:%M:%S')} {opis} ===")

    def zapisz(self, tekst):
        """Tylko do dziennika."""
        if self._plik:
            try:
                self._plik.write(tekst + "\n")
                self._plik.flush()
            except OSError:
                pass

    def wypisz(self, tekst=""):
        """Na terminal (chyba że --cicho) i do dziennika."""
        if not self.cicho:
            print(tekst)
        self.zapisz(tekst)

    def blad(self, opis):
        """Jedna linia błędu na stderr (zawsze, także przy --cicho); zwraca 1."""
        self.zapisz(f"BŁĄD: {opis}")
        print(f"Błąd: {opis} Szczegóły: {self.sciezka}.", file=sys.stderr)
        return 1


def program(funkcja):
    try:
        return funkcja(), None
    except SystemExit as e:
        return None, str(e)


async def przegladarka_playwright():
    """True, gdy Playwright uruchamia przeglądarkę (Chrome z systemu albo własne Chromium)."""
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        b = await narzedzia.launch(p, headless=True)
        await b.close()
    return True


def sprawdz_domyslnie(wyj):
    """Tryb bez --instaluj: sprawdza i podaje polecenia. Kod: 0 jest wszystko, 1 brakuje, 2 za stary Python."""
    braki = []
    mac = platform.system() == "Darwin"
    pip = f"{Path(sys.executable).name} -m pip install"

    wersja = ".".join(map(str, sys.version_info[:3]))
    if sys.version_info < (3, 9):
        wyj.wypisz(f"Python {wersja}: za stary, potrzebny 3.9 albo nowszy.")
        return 2
    wyj.wypisz(f"Python {wersja}: OK")

    for modul, pakiet in (("playwright", "playwright"), ("PIL", "Pillow")):
        if importlib.util.find_spec(modul):
            wyj.wypisz(f"Biblioteka {pakiet}: OK")
        else:
            wyj.wypisz(f"Biblioteka {pakiet}: brak")
            braki.append(f"{pip} {pakiet}")

    for nazwa, funkcja in (("ffmpeg", narzedzia.ffmpeg), ("ffprobe", narzedzia.ffprobe)):
        sciezka, _ = program(funkcja)
        if sciezka:
            wyj.wypisz(f"{nazwa}: {sciezka}")
        else:
            wyj.wypisz(f"{nazwa}: brak")
            polecenie = "brew install ffmpeg" if mac else "sudo apt install ffmpeg"
            if polecenie not in braki:
                braki.append(polecenie)

    chrome = narzedzia.chrome()
    if importlib.util.find_spec("playwright"):
        try:
            asyncio.run(przegladarka_playwright())
            wyj.wypisz(f"Przeglądarka: {chrome or 'Chromium Playwrighta'}: OK")
        except SystemExit:
            wyj.wypisz("Przeglądarka: brak")
            braki.append(f"{Path(sys.executable).name} -m playwright install chromium")
        except Exception as e:  # noqa: BLE001 — każdy inny błąd startu przeglądarki to też brak
            wyj.wypisz(f"Przeglądarka: nie startuje ({str(e).splitlines()[0][:160]})")
            braki.append(f"{Path(sys.executable).name} -m playwright install chromium")
    else:
        wyj.wypisz(f"Przeglądarka: {chrome or 'nie znaleziono Chrome'} (sprawdzę po instalacji playwright)")

    if braki:
        wyj.wypisz("\nDo filmu i strony brakuje. Zainstaluj:")
        for b in braki:
            wyj.wypisz(f"  {b}")
        return 1
    wyj.wypisz("\nWszystko jest. Można robić film i stronę.")
    return 0


# --- --instaluj ---------------------------------------------------------------------------------------------

def uruchom(wyj, opis, polecenie, limit):
    """Uruchamia polecenie z przechwyconym wyjściem (stdout i stderr razem) i wpisuje je do dziennika.

    Zwraca CompletedProcess albo None, gdy się nie uruchomiło lub przekroczyło limit sekund.
    """
    pokaz = " ".join("<skrypt>" if "\n" in str(a) else str(a) for a in polecenie)
    wyj.zapisz(f"--- {opis}: {pokaz}")
    env = dict(os.environ)
    env.setdefault("PIP_DISABLE_PIP_VERSION_CHECK", "1")
    env.setdefault("PIP_NO_INPUT", "1")
    start = time.time()
    try:
        w = subprocess.run([str(a) for a in polecenie], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, universal_newlines=True, errors="replace",
                           timeout=limit, env=env)
    except subprocess.TimeoutExpired:
        wyj.zapisz(f"    przekroczono limit czasu ({limit} s)")
        return None
    except OSError as e:
        wyj.zapisz(f"    nie udało się uruchomić: {e}")
        return None
    if w.stdout:
        wyj.zapisz(w.stdout.rstrip("\n"))
    wyj.zapisz(f"    kod wyjścia: {w.returncode}, czas: {time.time() - start:.1f} s")
    return w


def udalo_sie(w):
    return w is not None and w.returncode == 0


def sciezka_venv():
    s = os.environ.get("ROK_Z_AGENTEM_VENV", "").strip()
    return Path(s).expanduser() if s else Path.home() / ".cache" / "rok-z-agentem" / "venv"


def usun_katalog(wyj, katalog):
    """Usuwa katalog środowiska, które sprawdz.py założył w tym przebiegu albo odtwarza; True, gdy go już nie ma.

    Odmawia dla dowiązania, zwykłego pliku, głównego katalogu użytkownika i ścieżek płytszych niż 3 człony.
    """
    if not os.path.lexists(katalog):
        return True
    cel = katalog.resolve()
    if katalog.is_symlink() or not katalog.is_dir() or len(cel.parts) < 3 or cel == Path.home().resolve():
        wyj.zapisz(f"    nie usuwam {katalog}: to nie jest katalog środowiska")
        return False
    try:
        shutil.rmtree(katalog)
    except OSError as e:
        wyj.zapisz(f"    nie udało się usunąć {katalog}: {e}")
    wyj.zapisz(f"    usunięto katalog {katalog}" if not os.path.lexists(katalog) else f"    katalog {katalog} został")
    return not os.path.lexists(katalog)


def mozna_odtworzyc(venv):
    """True, gdy venv to prawdziwy katalog, który jest pusty albo wygląda na środowisko Pythona (ma pyvenv.cfg)."""
    try:
        return venv.is_dir() and not venv.is_symlink() and (not any(venv.iterdir()) or (venv / "pyvenv.cfg").is_file())
    except OSError:
        return False


def zaloz_venv(wyj, venv):
    """Python ze środowiska venv (działającego, odtworzonego albo założonego teraz); None, gdy się nie da.

    Po porażce nie zostaje katalog, który sprawdz.py sam założył: venv/bin/python bez bibliotek wyglądałby na gotowe
    środowisko. Istniejące środowisko, którego python nie działa (wiszące dowiązanie, nie startuje, brak pip),
    jest zakładane od nowa. Katalog niepusty i bez pyvenv.cfg zostaje nietknięty (zwraca None).
    """
    py = venv / "bin" / "python"
    if py.is_file() and udalo_sie(uruchom(wyj, "pip w środowisku", [py, "-m", "pip", "--version"], 60)):
        wyj.wypisz(f"Środowisko {venv}: jest")
        return py
    if os.path.lexists(venv):
        if not mozna_odtworzyc(venv):
            wyj.zapisz(f"Środowisko {venv}: ścieżka jest zajęta przez coś, co nie jest środowiskiem Pythona, nie ruszam")
            return None
        wyj.wypisz(f"Środowisko {venv}: nie działa, zakładam od nowa")
        if not usun_katalog(wyj, venv):
            return None
    w = uruchom(wyj, "zakładam środowisko", [sys.executable, "-m", "venv", venv], 300)
    if udalo_sie(w) and py.is_file() and udalo_sie(uruchom(wyj, "pip w środowisku", [py, "-m", "pip", "--version"], 60)):
        wyj.wypisz(f"Środowisko {venv}: założone")
        return py
    usun_katalog(wyj, venv)  # tu był wcześniej pusty teren albo usunięty zepsuty katalog, więc wszystko w nim to nasz niedokończony wynik
    return None


def brakujace(wyj, py, moduly):
    """Lista pakietów pip, których moduły py nie widzi; None, gdy nie udało się sprawdzić."""
    w = uruchom(wyj, "szukam brakujących bibliotek", [py, "-c", _TEST_BRAKUJACYCH, *moduly], 60)
    if not udalo_sie(w):
        return None
    for linia in w.stdout.splitlines():
        if linia.startswith("BRAK:"):
            return [moduly[m] for m in linia[len("BRAK:"):].split()]
    return None


def przegladarka_startuje(wyj, py):
    return udalo_sie(uruchom(wyj, "próba uruchomienia przeglądarki",
                             [py, "-c", _TEST_PRZEGLADARKI, KATALOG_BIN], 120))


def instaluj(wyj):
    """Tryb --instaluj: zakłada środowisko, instaluje brakujące, sprawdza wynik. Kod: 0 gotowe, 1 błąd."""
    wersja = ".".join(map(str, sys.version_info[:3]))
    if sys.version_info < (3, 9):
        return wyj.blad(f"Python {wersja} jest za stary, potrzebny 3.9 albo nowszy.")
    wyj.wypisz(f"Python {wersja}: OK")
    blad_bibliotek = "nie mogę zainstalować bibliotek."

    venv = sciezka_venv()
    py = zaloz_venv(wyj, venv)
    uzytkownika = py is None
    if uzytkownika:
        wyj.wypisz(f"Środowisko {venv}: nie da się założyć, próbuję instalacji do katalogu użytkownika (pip --user)")
        py = Path(sys.executable)

    moduly = {"playwright": "playwright", "PIL": "Pillow"}
    systemowy = narzedzia.ffmpeg_systemowy()
    if systemowy is None:
        moduly["imageio_ffmpeg"] = "imageio-ffmpeg"
    else:
        wyj.zapisz(f"ffmpeg z systemu: {systemowy}, imageio-ffmpeg niepotrzebny")

    brak = brakujace(wyj, py, moduly)
    if brak is None:
        return wyj.blad(blad_bibliotek)
    if brak:
        wyj.wypisz("Instaluję biblioteki: " + ", ".join(brak))
        polecenie = [py, "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]
        if uzytkownika:
            polecenie.append("--user")
        if not udalo_sie(uruchom(wyj, "instaluję biblioteki", polecenie + brak, 900)):
            return wyj.blad(blad_bibliotek)

    if not udalo_sie(uruchom(wyj, "sprawdzam importy", [py, "-c", "import playwright, PIL"], 60)):
        return wyj.blad("biblioteki nie działają po instalacji.")
    wyj.wypisz("Biblioteka playwright: OK")
    wyj.wypisz("Biblioteka Pillow: OK")

    if not przegladarka_startuje(wyj, py):
        wyj.wypisz("Przeglądarka: nie startuje, instaluję Chromium Playwrighta")
        if not udalo_sie(uruchom(wyj, "instaluję Chromium", [py, "-m", "playwright", "install", "chromium"], 1800)) \
                or not przegladarka_startuje(wyj, py):
            return wyj.blad("nie mogę zainstalować przeglądarki do filmu.")
    wyj.wypisz(f"Przeglądarka: {narzedzia.chrome() or 'Chromium Playwrighta'}: OK")

    w = uruchom(wyj, "szukam ffmpeg", [py, "-c", _TEST_FFMPEG, KATALOG_BIN], 60)
    ffmpeg = None
    if udalo_sie(w):
        for linia in w.stdout.splitlines():
            if linia.startswith("SCIEZKA:"):
                ffmpeg = linia[len("SCIEZKA:"):]
    if not ffmpeg or not udalo_sie(uruchom(wyj, "próba uruchomienia ffmpeg", [ffmpeg, "-version"], 30)):
        return wyj.blad("brakuje programu ffmpeg.")
    wyj.wypisz(f"ffmpeg: {ffmpeg}")
    # ffprobe nie jest tu wymagany: pakiet imageio-ffmpeg go nie zawiera, a film.py ma sobie z jego brakiem radzić sam.
    wyj.wypisz(f"ffprobe: {narzedzia.ffprobe_lub_none() or 'brak'}")

    wyj.wypisz(f"Python do skryptów: {py}")
    wyj.wypisz("\nWszystko jest. Można robić film i stronę.")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Sprawdza, czy komputer ma wszystko do AI Wrapped.", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instaluj", action="store_true",
                    help="zainstaluj brakujące biblioteki i przeglądarkę w środowisku ~/.cache/rok-z-agentem/venv")
    ap.add_argument("--cicho", action="store_true",
                    help="wypis idzie do dziennika ~/.cache/rok-z-agentem/log/sprawdz.log; na terminalu tylko błąd")
    args = ap.parse_args()

    wyj = Wyjscie(args.cicho)
    if args.instaluj or args.cicho:
        wyj.otworz("sprawdz.py" + " --instaluj" * args.instaluj + " --cicho" * args.cicho)

    if args.instaluj:
        try:
            return instaluj(wyj)
        except Exception:  # noqa: BLE001 — na terminal idzie jedna linia, reszta do dziennika
            wyj.zapisz(traceback.format_exc())
            return wyj.blad("coś poszło nie tak przy instalacji.")

    kod = sprawdz_domyslnie(wyj)
    if kod and args.cicho:
        wersja = ".".join(map(str, sys.version_info[:3]))
        wyj.blad(f"Python {wersja} jest za stary, potrzebny 3.9 albo nowszy." if kod == 2
                 else "brakuje części potrzebnych do filmu.")
    return kod


if __name__ == "__main__":
    sys.exit(main())
