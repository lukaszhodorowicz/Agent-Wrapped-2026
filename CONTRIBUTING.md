# Contributing to rok-z-agentem

Thanks for helping. Bug reports, ideas and pull requests are welcome.

## Reporting a bug

Open an issue and include:

- what you did, what you expected and what happened;
- your system (Linux distribution, macOS or Windows version) and the Python version;
- the output of `python3 bin/sprawdz.py`;
- which agent you used: Claude Code or Codex.

Do not paste the contents of your conversations or any personal data. Security problems go through [SECURITY.md](SECURITY.md), not public issues.

## Checking a change locally

These are the same steps as in `.github/workflows/ci.yml` (Python 3.9 and 3.12). Run them from the repository root:

```sh
for f in bin/*.py serwer/*.py; do python3 -m py_compile "$f"; done
python3 -m doctest bin/zloz_karty.py bin/zbierz_dane.py bin/porownaj.py bin/film_strona.py serwer/porownanie.py
mkdir -p /tmp/rok-ci/pusty
python3 bin/zbierz_dane.py --rok 2026 --dom /tmp/rok-ci/pusty --wyjscie /tmp/rok-ci/d.json
python3 bin/zloz_karty.py --dane przyklady/dane-przyklad.json --plec k --uzytkownik @ania.pisze \
  --wybor tokeny=7,udzial=4,naglowek=1,seria=1,okladka=1,polecenia=2,powiedzonka=1,rodzaj_naglowek=1,typ_naglowek=1 \
  --wyjscie /tmp/rok-ci/dane.js
python3 bin/znaki_js.py --wyjscie /tmp/rok-ci/znaki.js && cmp /tmp/rok-ci/znaki.js karty/znaki.js
```

The last CI step starts `serwer/porownanie.py` on a test port and sends one POST (see `serwer/README.md`, section "Uruchomienie na próbę"). CI has no Playwright and no ffmpeg, so the film and the export (`bin/film.py`, `bin/eksport.py`) are not run there; try them locally if you touch them.

## Cards and texts

The card texts (`dane/teksty.json`) and the look of the cards (`karty/`) are changed only by the author. If you have a proposal, open an issue and describe it; please do not send a pull request for it.

## Pull requests

1. Open an issue first for anything bigger than a small fix, so we can agree on the approach.
2. Keep one change per pull request and stay within its scope.
3. Make sure the steps above pass.
4. Describe what changes for the user and why.
5. No private data: no real names, IP addresses, home paths or e-mail addresses in code, docs or examples (the example user is the made-up `@ania.pisze`).
