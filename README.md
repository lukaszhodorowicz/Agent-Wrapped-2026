[Polski](README.md) · [English](README.en.md)

# Agent Wrapped 2026: Twój rok z agentem AI

AI Wrapped, czyli podsumowanie roku pracy z agentem AI w stylu Spotify Wrapped. Skill dla Claude Code (działa też z Codexem) zlicza na Twoim komputerze dane z historii Claude Code, Codexa i Antigravity. Robi z niej animowane karty 9:16 z sarkastycznymi tekstami, jak komunikaty o osiągnięciach w grach, i film z tych kart.

![Strona z wynikami: film i przyciski do pobrania filmu i obrazów kart](docs/galeria.png)

## Co dostajesz

Lokalną stronę, na której oglądasz swój film. Dwa przyciski pobierają film i obrazy kart (plik ZIP z obrazami PNG). Te same pliki leżą w folderze `~/AI-Wrapped-2026/`:

- **film** 9:16 (1080 × 1920, ok. półtorej minuty) z Twoich kart, z przejściami między nimi i podkładem muzycznym, przyspieszony 1,23 raza,
- **obraz każdej karty** (PNG), także spakowane w jeden plik ZIP.

Karty po kolei: Okładka, Tokeny, Udział agentów (gdy używasz co najmniej dwóch), Seria dni (kalendarz roku w 3D), Polecenia dziennie, Powiedzonka (które zwroty ze stałej listy najczęściej piszesz agentowi; karta ma jeden z 20 układów), Rodzaj pracy, Typ (jedno z 27 zwierząt, każde z pikselowym rysunkiem), Porównanie z innymi (tylko za zgodą; gdy uczestników jest co najmniej 100, tylko przy wyniku w lepszej połowie) i Karta postaci.

![Cztery karty z przykładowymi danymi](docs/karty.png)

Teksty kart są po polsku.

## Twoje rozmowy zostają u Ciebie

- Liczą skrypty w Pythonie, na Twoim komputerze. Agent nie czyta Twoich rozmów: skrypty podają mu tylko liczby i nazwy kategorii, bez treści poleceń.
- Skrypty niczego nie wysyłają. Wyjątek to porównanie z innymi: agent pyta o zgodę, a po „tak” skrypt wysyła na serwer autora skilla trzy rzeczy: losowy numer instalacji, rok i liczbę tokenów. Bez zgody karty nie ma i nic nie idzie na serwer.
- Sam agent rozmawia, jak zawsze, z serwerem swojego dostawcy, więc liczby i Twoje odpowiedzi w tej rozmowie trafiają tam tak samo jak każda inna rozmowa z nim.
- Skrypty czytają: Claude Code (`~/.claude/`), Codex (`~/.codex/`), Antigravity (`~/.gemini/antigravity/`). Brak któregoś agenta nie przeszkadza.

## Jak zainstalować i uruchomić

Wklej to w Claude Code (albo w Codexie):

```
Pobierz https://github.com/lukaszhodorowicz/Agent-Wrapped-2026 do ~/.claude/skills/rok-z-agentem, przeczytaj jego SKILL.md i zrób mój AI Wrapped.
```

To wszystko. Agent sam instaluje to, czego potrzeba do filmu, wszystko w osobnym folderze `~/.cache/rok-z-agentem/venv`: biblioteki Pythona (playwright, Pillow), przeglądarkę Chromium do nagrania filmu (tylko gdy nie masz Chrome) i ffmpeg (tylko gdy nie ma go w systemie). Potem zbiera liczby, pyta, jak podpisać karty (np. @ania.pisze) i czy chcesz porównania z innymi, a na koniec robi film. Całość trwa zwykle około pół godziny. Na końcu dostajesz adres lokalnej strony z wynikami. Potrzebny jest Python 3.9 albo nowszy.

Skill jest już zainstalowany? Napisz `zrób mój rok z agentem`.

## Dla dociekliwych

- `SKILL.md`: instrukcja dla agenta, krok po kroku.
- `references/dane-kart.md`: opis danych, które skrypty przekazują kartom.
- `dane/teksty.json`: wszystkie teksty kart z regułami, kiedy który pasuje.
- `dane/film.json`: kolejność kart, przejścia i tempo filmu.
- `serwer/`: serwer porównania (jeden plik, SQLite, zapisuje tylko numer instalacji, rok i liczbę tokenów).

## Licencja i podziękowania

Kod: [MIT](LICENSE). Czcionki Bricolage Grotesque i Figtree (wbudowane w `karty/fonts.css`): SIL Open Font License 1.1, teksty licencji w `licencje/`. Ikony agentów: [Lobe Icons](https://github.com/lobehub/lobe-icons) (MIT). Muzyka w filmie: wygenerowana modelem Google Lyria 3 Pro, warunki użycia w `licencje/MUZYKA.md`. Nazwy i znaki Claude Code, Codex i Antigravity należą do ich właścicieli; to niezależny projekt, bez związku z Anthropic, OpenAI ani Google.

Autor: [Łukasz Hodorowicz](https://lukaszhodorowicz.pl).
