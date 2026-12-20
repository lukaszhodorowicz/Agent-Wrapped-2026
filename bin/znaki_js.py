#!/usr/bin/env python3
"""Zapisuje karty/znaki.js: znaki SVG z karty/znaki/ wbudowane w plik JS, żeby karty działały otwarte prosto z dysku (file://).

Czyta karty/znaki/*.svg i karty/znaki/atrybuty/*.svg. Karty Typ i końcowa biorą znaki przez window.znakSvg(nazwa)
zamiast fetch, który z file:// nie działa. Po zmianie albo dodaniu znaku uruchom to polecenie jeszcze raz.
"""
import argparse
import json
from pathlib import Path

KARTY = Path(__file__).resolve().parent.parent / "karty"

NAGLOWEK = """/* PLIK GENEROWANY, NIE EDYTOWAĆ. Źródło: karty/znaki/ (*.svg i atrybuty/*.svg). Odtworzenie: python3 bin/znaki_js.py */
"""

FUNKCJA = """
// Tekst SVG znaku: z window.ZNAKI, a gdy nazwy tam nie ma, z pliku (fetch; działa tylko przez http).
// Wbudowany znak rozwiązuje się dopiero po DOMContentLoaded, czyli po przeczytaniu całej strony (także base.js),
// tak samo jak odpowiedź fetch.
window.znakSvg = function (nazwa) {
  if (Object.prototype.hasOwnProperty.call(window.ZNAKI, nazwa)) {
    const tekst = window.ZNAKI[nazwa];
    return new Promise((ok) => {
      if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => ok(tekst), { once: true });
      else ok(tekst);
    });
  }
  return fetch("znaki/" + nazwa.split("/").map(encodeURIComponent).join("/") + ".svg").then((r) => (r.ok ? r.text() : Promise.reject()));
};
"""


def zbierz(kat: Path) -> dict:
    """Słownik {nazwa względem kat bez .svg: treść pliku}, posortowany po nazwie."""
    return {p.relative_to(kat).with_suffix("").as_posix(): p.read_text(encoding="utf-8") for p in sorted(kat.rglob("*.svg"))}


def main():
    ap = argparse.ArgumentParser(description="Zapisuje karty/znaki.js ze znaków SVG z karty/znaki/ (i karty/znaki/atrybuty/), "
                                             "żeby karty działały otwarte prosto z dysku.")
    ap.add_argument("--znaki", default=str(KARTY / "znaki"), help="katalog ze znakami SVG (domyślnie karty/znaki)")
    ap.add_argument("--wyjscie", default=str(KARTY / "znaki.js"), help="plik do zapisania (domyślnie karty/znaki.js)")
    a = ap.parse_args()
    kat = Path(a.znaki).expanduser().resolve()
    if not kat.is_dir():
        ap.error(f"nie ma katalogu: {kat}")
    znaki = zbierz(kat)
    if not znaki:
        ap.error(f"w {kat} nie ma plików .svg")
    tekst = NAGLOWEK + "window.ZNAKI = " + json.dumps(znaki, ensure_ascii=False, indent=1) + ";\n" + FUNKCJA
    wyj = Path(a.wyjscie).expanduser().resolve()
    wyj.write_text(tekst, encoding="utf-8")
    print(f"Zapisano {wyj}: {len(znaki)} znaków, {len(tekst)} znaków tekstu")


if __name__ == "__main__":
    main()
