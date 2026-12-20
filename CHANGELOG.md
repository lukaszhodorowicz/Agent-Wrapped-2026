# Changelog

## Unreleased

- A music track under the video (`dane/muzyka.mp3`, generated with Google Lyria 3 Pro; terms in `licencje/MUZYKA.md`). `--bez-muzyki` turns it off.
- The agent asks for the signature and the consent in choice dialogs; the consent text is fixed and lists exactly what is sent.
- README in Polish by default, English in `README.en.md`.

## 0.1.0 (2026-12-20)

First public version.

- Cards of the year with your agent: cover, tokens, share of agents, streak, commands per day, favorite phrases, kind of work, type, comparison and a closing character card.
- Film of all cards at 1080 x 1920, played 1.23 times faster by default (`dane/film.json`).
- Export to one folder: the film, an image of every card and a ZIP with the images.
- A local page with the film and the cards and two buttons: download the film, download the images.
- The agent installs what the film needs by itself and talks to the user only in short fixed messages.
- Comparison with other users, only after consent: it sends 3 fields (installation, year, tokens).
- Works with Claude Code, and with Codex through `AGENTS.md`.
