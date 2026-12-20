#!/usr/bin/env python3
"""Eksport AI Wrapped do jednego folderu: film, PNG kart, ZIP z obrazami i strona index.html.

Skrypt uruchamia bin/film.py (film i PNG kart), potem składa z wyniku to, co użytkownik pobiera:
  <wyjscie>/film/ai-wrapped-<rok>.mp4         film 1080 x 1920
  <wyjscie>/karty/NN-<id>.png                 każda karta jako obraz
  <wyjscie>/ai-wrapped-<rok>-obrazy.zip       PNG kart w jednym ZIP-ie (pliki NN-<id>.png w korzeniu)
  <wyjscie>/index.html + fonts.css            strona (szablony/galeria.html), działa bez internetu
Eksport powstaje najpierw w katalogu tymczasowym obok folderu wyjścia. Dopiero gdy wszystko się udało, skrypt usuwa
z folderu wyjścia pliki z listy poprzedniego eksportu (<wyjscie>/.ai-wrapped-pliki.json), przenosi tam nowe i zapisuje
nową listę. Inne pliki w folderze wyjścia zostają. Przy błędzie albo Ctrl+C stary eksport zostaje nietknięty.
Raport JSON z film.py i spis kart.json trafiają do katalogu roboczego, nie do folderu użytkownika.
Nagrania kart zostają w katalogu roboczym między uruchomieniami, więc drugi eksport tych samych danych jest szybki.

Dane kart: domyślnie ~/.cache/rok-z-agentem/dane.js (składa je bin/zloz_karty.py); gdy pliku nie ma, kod 2.

Z --pokaz skrypt serwuje folder na 127.0.0.1 i otwiera przeglądarkę; działa do Ctrl+C.

--cicho: na terminal nic przy powodzeniu (kod 0). Całe wyjście, także stdout i stderr procesu film.py, dopisuje się do
logu ~/.cache/rok-z-agentem/log/eksport.log (katalog zmienia zmienna ROK_Z_AGENTEM_LOGI, powstaje sam). Przy błędzie
jedna linia „Błąd: <treść>. Szczegóły: <ścieżka logu>.” na stderr, kod wyjścia jak bez --cicho. Postęp zapisuje się do
pliku JSON z --postep (domyślnie ~/.cache/rok-z-agentem/postep.json): {"gotowe": N, "wszystkie": M}, gdzie M to liczba
kart w filmie, a N rośnie, gdy film.py zaczyna kolejną kartę (N-1 przy starcie karty N, M po nagraniu wszystkich).
Z --pokaz --cicho na terminal idzie jedna linia z adresem strony (jak w strona.py --cicho).

Przykłady:
  eksport.py
  eksport.py --dane ~/moje/dane.js --wyjscie ~/AI-Wrapped
  eksport.py --dane karty/dane.js --wyjscie /tmp/ai-wrapped-przyklad --tylko 1   # przykład z repozytorium (@ania.pisze)
  eksport.py --wyjscie /tmp/proba --tylko 1-2
  eksport.py --pokaz
  eksport.py --pokaz --bez-przegladarki --port 9000
  eksport.py --wyjscie ~/AI-Wrapped-2026 --cicho    # nic na terminal, postęp w postep.json
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from film import BRAK_DANYCH, DANE_UZYTKOWNIKA, KARTY, SKILL, wczytaj_dane  # noqa: E402
from strona import serwuj  # noqa: E402
from zloz_karty import dopisz_do_logu, forma_liczby, liczba_dnia, plik_logu  # noqa: E402

REPO_URL = "https://github.com/lukaszhodorowicz/Agent-Wrapped-2026"
SZABLON = SKILL / "szablony" / "galeria.html"
TYTULY = {"okladka": "Okładka", "tokeny": "Tokeny", "agenci": "Udział agentów", "seria": "Seria",
          "polecenia": "Polecenia dziennie", "powiedzonka": "Powiedzonka", "rodzaj": "Rodzaj pracy", "typ": "Typ",
          "porownanie": "Porównanie", "koniec": "Karta postaci"}


_LOG = None   # plik logu, gdy działa --cicho; None = komunikaty idą na terminal jak zawsze
POSTEP = Path.home() / ".cache" / "rok-z-agentem" / "postep.json"
RE_KARTA = re.compile(r"^\[(\d+)/(\d+)\] \S+: (nagrywam|z pamięci)")


def blad(tekst, kod=1):
    """Błąd kończący skrypt. Bez --cicho „Błąd: <tekst>” na stderr. Z --cicho pełny tekst do logu, a na stderr jedna
    linia „Błąd: <tekst>. Szczegóły: <log>.”"""
    tekst = tekst.removeprefix("Błąd: ")
    if _LOG is None:
        print(f"Błąd: {tekst}", file=sys.stderr)
    else:
        dopisz_do_logu(_LOG, [f"Błąd: {tekst}"])
        print(f"Błąd: {' '.join(tekst.split()).rstrip('.')}. Szczegóły: {_LOG}.", file=sys.stderr)
    sys.exit(kod)


def pisz(tekst):
    """Linia dla człowieka: na stdout, a z --cicho do logu (na terminal nic)."""
    if _LOG is None:
        print(tekst, flush=True)
    else:
        dopisz_do_logu(_LOG, tekst.strip("\n").splitlines() or [""])


class Parser(argparse.ArgumentParser):
    """Z --cicho błąd argumentów to też jedna linia „Błąd: …” (zamiast użycia i komunikatu argparse), kod 2."""

    def error(self, message):
        global _LOG
        if "--cicho" in sys.argv[1:]:
            _LOG = _LOG or plik_logu("eksport")
            blad(message, 2)
        super().error(message)


class Postep:
    """Plik JSON {"gotowe": N, "wszystkie": M} z postępem kart; zapis atomowy (plik .tmp i replace), tylko gdy się zmienił.

    >>> import tempfile
    >>> p = Path(tempfile.mkdtemp()) / "postep.json"
    >>> pr = Postep(p)
    >>> json.loads(p.read_text())
    {'gotowe': 0, 'wszystkie': 0}
    >>> pr.linia("[3/10] tokeny.html: nagrywam na wirtualnym zegarze...")
    >>> json.loads(p.read_text())
    {'gotowe': 2, 'wszystkie': 10}
    >>> pr.linia("[4/10] agenci.html: z pamięci (240 klatek)")
    >>> json.loads(p.read_text())
    {'gotowe': 4, 'wszystkie': 10}
    >>> pr.linia("Czasy kart (sekundy animacji od startu karty do początku przejścia; w filmie ×1,23 szybciej):")
    >>> json.loads(p.read_text())
    {'gotowe': 10, 'wszystkie': 10}
    """

    def __init__(self, plik):
        self.plik, self.gotowe, self.wszystkie = Path(plik).expanduser(), 0, 0
        self.zapisz()

    def linia(self, tekst):
        """Wiersz wyjścia film.py: „[N/M] plik: nagrywam…” (gotowe N-1), „[N/M] plik: z pamięci…” (N) i „Czasy kart…” (M)."""
        m = RE_KARTA.match(tekst)
        if m:
            self.ustaw(int(m.group(1)) - (m.group(3) == "nagrywam"), int(m.group(2)))
        elif tekst.startswith("Czasy kart"):
            self.ustaw(self.wszystkie, self.wszystkie)

    def koniec(self):
        self.ustaw(self.wszystkie, self.wszystkie)

    def ustaw(self, gotowe, wszystkie):
        if (gotowe, wszystkie) != (self.gotowe, self.wszystkie):
            self.gotowe, self.wszystkie = gotowe, wszystkie
            self.zapisz()

    def zapisz(self):
        tmp = self.plik.with_name(self.plik.name + ".tmp")
        try:
            self.plik.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps({"gotowe": self.gotowe, "wszystkie": self.wszystkie}) + "\n", encoding="utf-8")
            os.replace(tmp, self.plik)
        except OSError as e:   # postęp nie jest ważniejszy od eksportu
            if _LOG is not None:
                dopisz_do_logu(_LOG, [f"Uwaga: nie zapisałem postępu do {self.plik}: {e}"])


def uruchom_film_cicho(cmd, postep):
    """film.py z całym wyjściem (stdout i stderr razem) do logu; z wierszy [N/M] liczy postęp. Zwraca (kod, ostatnia linia)."""
    pr = subprocess.Popen(cmd, env={**os.environ, "PYTHONUNBUFFERED": "1"}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
    ostatnia = ""
    try:
        for linia in pr.stdout:
            linia = linia.rstrip("\r\n")
            if linia.strip():
                ostatnia = linia
                dopisz_do_logu(_LOG, [linia])
            postep.linia(linia)
    finally:
        if pr.poll() is None:
            pr.kill()
        pr.wait()
    return pr.returncode, ostatnia


LISTA = ".ai-wrapped-pliki.json"


def wczytaj_liste(wy: Path):
    """Pliki poprzedniego eksportu (ścieżki względne) z listy w folderze wyjścia; brak albo zła lista = pusta."""
    try:
        wpisy = json.loads((wy / LISTA).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(wpisy, list):
        return []
    out = []
    for w in wpisy:
        if isinstance(w, str) and w and not Path(w).is_absolute() and ".." not in Path(w).parts and w != LISTA:
            out.append(w)
    return out


def podmien_eksport(tmp: Path, wy: Path):
    """Usuwa pliki poprzedniego eksportu (wg listy), przenosi nowe z tmp do wy, zapisuje nową listę."""
    nowe = sorted(p.relative_to(tmp).as_posix() for p in tmp.rglob("*") if p.is_file())
    wy.mkdir(parents=True, exist_ok=True)
    stare = wczytaj_liste(wy)
    for w in stare:
        p = wy / w
        if p.is_file() or p.is_symlink():
            p.unlink()
    for w in stare:  # puste podkatalogi po starym eksporcie
        for rodzic in (wy / w).parents:
            if rodzic == wy or wy not in rodzic.parents:
                break
            try:
                rodzic.rmdir()
            except OSError:
                break
    for w in nowe:
        cel = wy / w
        cel.parent.mkdir(parents=True, exist_ok=True)
        os.replace(tmp / w, cel)
    (wy / LISTA).write_text(json.dumps(nowe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rozmiar(p: Path):
    b = p.stat().st_size
    return f"{b / 1048576:.1f} MB" if b >= 1048576 else f"{max(1, b // 1024)} KB"


# ---------------------------------------------------------------- liczby galerii

def liczby_z_danych(d):
    """Cztery liczby na stronie (tokeny, dni z agentem, passa, polecenia dziennie); brak pola = brak liczby."""
    out = []
    tok = d.get("tokeny") or {}
    if tok.get("liczba"):
        wartosc = f"{tok['liczba']} {tok.get('jednostka') or ''}".strip()
        razem = tok.get("razem")
        etykieta = ("tokenów" if tok.get("jednostka") or razem is None
                    else forma_liczby(int(razem), ("token", "tokeny", "tokeny", "tokenów")))
        out.append({"etykieta": etykieta, "wartosc": wartosc})
    kal = d.get("kalendarz") or {}
    if kal.get("dni_z_agentem") is not None:
        n = int(kal["dni_z_agentem"])
        out.append({"etykieta": forma_liczby(n, ("dzień", "dni", "dni", "dni")) + " z agentem", "wartosc": liczba_dnia(n)})
    passa = (kal.get("passa") or {}).get("dni")
    if passa is not None:
        n = int(passa)
        out.append({"etykieta": forma_liczby(n, ("dzień", "dni", "dni", "dni")) + " z rzędu", "wartosc": liczba_dnia(n)})
    pol = d.get("polecenia_dziennie") or {}
    if pol.get("liczba") is not None:
        n = int(pol["liczba"])
        out.append({"etykieta": forma_liczby(n, ("polecenie", "polecenia", "polecenia", "poleceń")) + " dziennie",
                    "wartosc": liczba_dnia(n)})
    return out


# ---------------------------------------------------------------- ZIP, strona

def zrob_zip(pngi, zip_p: Path):
    """ZIP z samymi PNG kart: pliki NN-<id>.png w korzeniu archiwum, bez kompresji (PNG jest już skompresowany)."""
    tmp = zip_p.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp, "w") as z:
        for p in pngi:
            z.write(p, p.name, compress_type=zipfile.ZIP_STORED)
    tmp.replace(zip_p)


def zrob_galerie(wy: Path, dane_galerii):
    tekst = SZABLON.read_text(encoding="utf-8")
    json_txt = json.dumps(dane_galerii, ensure_ascii=False, indent=2).replace("</", "<\\/")
    blok = re.compile(r'(<script id="dane-galerii" type="application/json">).*?(</script>)', re.S)
    if len(blok.findall(tekst)) != 1:
        blad(f"w szablonie {SZABLON} nie ma dokładnie jednego bloku dane-galerii.")
    tekst = blok.sub(lambda m: m.group(1) + "\n" + json_txt + "\n    " + m.group(2), tekst)
    tag = re.compile(r'<a\b[^>]*\bdata-repo\b[^>]*>')
    if not tag.search(tekst):
        blad(f"w szablonie {SZABLON} nie ma elementu z atrybutem data-repo.")
    tekst = tag.sub(lambda m: m.group(0).replace('href="#repo"', f'href="{REPO_URL}"'), tekst)
    (wy / "index.html").write_text(tekst, encoding="utf-8")
    shutil.copyfile(KARTY / "fonts.css", wy / "fonts.css")


# ---------------------------------------------------------------- główny przebieg

def main():
    global _LOG
    ap = Parser(
        description="Eksport AI Wrapped: film, PNG kart, ZIP z obrazami i strona index.html w jednym folderze.",
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, add_help=False)
    ap.add_argument("-h", "--help", action="help", help="pokaż tę pomoc i wyjdź")
    ap.add_argument("--dane", default=None,
                    help="plik danych kart (domyślnie ~/.cache/rok-z-agentem/dane.js; karty/dane.js to przykład)")
    ap.add_argument("--wyjscie", help="folder wyników (domyślnie ~/AI-Wrapped-<rok z danych>)")
    ap.add_argument("--tempo", type=float, default=None,
                    help="ile razy szybciej gra film (przekazywane do film.py; domyślnie z dane/film.json)")
    ap.add_argument("--robocze", default=str(Path.home() / ".cache" / "rok-z-agentem" / "robocze"),
                    help="katalog roboczy; nagrania kart są tu pamiętane między uruchomieniami "
                         "(domyślnie ~/.cache/rok-z-agentem/robocze)")
    ap.add_argument("--tylko", metavar="KARTY",
                    help="próba na wybranych kartach: numery albo nazwy po przecinku, np. 1-2 (przekazywane do film.py)")
    ap.add_argument("--pokaz", action="store_true", help="po eksporcie serwuje folder na 127.0.0.1 i otwiera przeglądarkę")
    ap.add_argument("--port", type=int, default=8765, help="port serwera z --pokaz (domyślnie 8765; gdy zajęty, losowy wolny)")
    ap.add_argument("--bez-przegladarki", action="store_true", help="z --pokaz: tylko serwer i adres, bez otwierania przeglądarki")
    ap.add_argument("--cicho", action="store_true",
                    help="nic na terminal przy powodzeniu: całe wyjście do logu ~/.cache/rok-z-agentem/log/eksport.log "
                         "(katalog zmienia ROK_Z_AGENTEM_LOGI), postęp do pliku z --postep; błąd to jedna linia 'Błąd: ...'")
    ap.add_argument("--postep", default=str(POSTEP),
                    help="z --cicho: plik JSON z postępem {\"gotowe\": N, \"wszystkie\": M} "
                         "(domyślnie ~/.cache/rok-z-agentem/postep.json)")
    a = ap.parse_args()
    _LOG = plik_logu("eksport") if a.cicho else None
    try:
        przebieg(a, ap)
    except SystemExit as e:
        if _LOG is None or e.code is None or isinstance(e.code, int):
            raise
        blad(str(e.code))   # sys.exit("tekst") z kodu importowanego z film.py
    except Exception as e:
        if _LOG is None:
            raise   # bez --cicho wszystko jak dotąd: ślad stosu na terminalu
        dopisz_do_logu(_LOG, traceback.format_exc().rstrip().splitlines())
        blad(f"{type(e).__name__}: {e}")
    finally:
        _LOG = None


def przebieg(a, ap):
    if a.dane is None and not DANE_UZYTKOWNIKA.exists():
        if _LOG is None:
            print(BRAK_DANYCH, file=sys.stderr)
            sys.exit(2)
        blad(BRAK_DANYCH, 2)
    dane_p = Path(a.dane or DANE_UZYTKOWNIKA).expanduser().resolve()
    if not dane_p.exists():
        ap.error(f"nie ma pliku danych: {dane_p}")
    _, dane = wczytaj_dane(dane_p)
    rok = dane.get("rok")
    if not rok:
        blad(f"w {dane_p} nie ma pola rok.")
    wy = Path(a.wyjscie).expanduser().resolve() if a.wyjscie else Path.home() / f"AI-Wrapped-{rok}"
    robocze = Path(a.robocze).expanduser().resolve()
    robocze.mkdir(parents=True, exist_ok=True)
    wy.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=f"{wy.name}.nowy-{os.getpid()}-", dir=wy.parent))
    try:
        zbuduj(a, dane_p, dane, rok, wy, tmp, robocze)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    podsumuj(a, wy, robocze)


def zbuduj(a, dane_p, dane, rok, wy, tmp, robocze):
    """Składa cały eksport w katalogu tymczasowym tmp, a na koniec podmienia nim folder wyjścia wy."""
    kat_film, kat_karty = tmp / "film", tmp / "karty"
    mp4 = kat_film / f"ai-wrapped-{rok}.mp4"

    # a) film i PNG kart
    cmd = [sys.executable, str(Path(__file__).resolve().parent / "film.py"), "--wyjscie", str(mp4),
           "--karty-osobno", str(kat_karty), "--robocze", str(robocze), "--dane", str(dane_p)]
    if a.tempo is not None:
        cmd += ["--tempo", str(a.tempo)]
    if a.tylko:
        cmd += ["--tylko", a.tylko]
    pisz("Uruchamiam film.py: " + " ".join(cmd))
    if _LOG is None:
        kod = subprocess.run(cmd, env={**os.environ, "PYTHONUNBUFFERED": "1"}).returncode
        ostatnia = ""
    else:
        postep = Postep(a.postep)
        kod, ostatnia = uruchom_film_cicho(cmd, postep)
    if kod != 0:
        blad(f"film.py zakończył się kodem {kod}" + (f": {ostatnia[:300]}" if ostatnia else "") + ".")
    if _LOG is not None:
        postep.koniec()
    rap_p = mp4.with_suffix(".json")
    if not mp4.exists() or not rap_p.exists() or not (kat_karty / "karty.json").exists():
        blad("film.py nie zostawił filmu, raportu albo spisu kart.")
    spis = json.loads((kat_karty / "karty.json").read_text())
    shutil.move(str(rap_p), str(robocze / f"raport-{rap_p.name}"))
    shutil.move(str(kat_karty / "karty.json"), str(robocze / "karty.json"))
    if not spis:
        blad("spis kart jest pusty.")
    for k in spis:
        if not (kat_karty / k["png"]).exists():
            blad(f"brak pliku karty {kat_karty / k['png']}.")

    # b) ZIP z obrazami
    zip_p = tmp / f"ai-wrapped-{rok}-obrazy.zip"
    zrob_zip([kat_karty / k["png"] for k in spis], zip_p)

    # c) strona
    dane_galerii = {
        "rok": rok, "uzytkownik": dane.get("uzytkownik", ""),
        "film": {"mp4": f"film/{mp4.name}", "plakat": f"karty/{spis[0]['png']}"},
        "karty": [{"nr": k["nr"], "id": k["id"], "tytul": TYTULY.get(k["id"], k["id"].capitalize()), "kolor": k["kolor"],
                   "png": f"karty/{k['png']}"} for k in spis],
        "zip": zip_p.name, "liczby": liczby_z_danych(dane),
    }
    zrob_galerie(tmp, dane_galerii)

    # d) podmiana folderu wyjścia (dopiero gdy wszystko się udało)
    podmien_eksport(tmp, wy)


def podsumuj(a, wy, robocze):
    """Wypisuje zawartość folderu wyjścia; z --pokaz serwuje galerię."""
    pisz(f"\nEksport gotowy: {wy}")
    for p in sorted(wy.rglob("*")):
        if p.is_file():
            pisz(f"  {p.relative_to(wy).as_posix():40} {rozmiar(p)}")
    pisz(f"Raport film.py i spis kart: {robocze}")
    pisz(f"Galeria: {(wy / 'index.html').as_uri()}")
    if a.pokaz:
        serwuj(wy, a.port, not a.bez_przegladarki, _LOG is not None)


if __name__ == "__main__":
    main()
