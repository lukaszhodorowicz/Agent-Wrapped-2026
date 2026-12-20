[Polski](README.md) · [English](README.en.md)

# Agent Wrapped 2026: your year with an AI agent

AI Wrapped, a Spotify Wrapped style year in review for your work with AI coding agents. This Claude Code skill (it also works with Codex) counts the numbers from your Claude Code, Codex and Antigravity history, on your own machine. It turns it into animated 9:16 cards with sarcastic texts, like achievement pop-ups in video games, and a video made of them.

> The card texts are in Polish only. The agent talks to you in your language.

![Results page: the video and the buttons to download it and the card images](docs/galeria.png)

## What you get

A local page where you watch your video. Two buttons download the video and the card images (a ZIP file with PNG images). The same files are in `~/AI-Wrapped-2026/`:

- **a video**, 9:16 (1080 × 1920, about a minute and a half), made of your cards with transitions between them and a music track, played 1.23 times faster,
- **an image of every card** (PNG), also packed in one ZIP file.

The cards, in order: Cover, Tokens, Agent share (only if you use at least two agents), Day streak (your year as a 3D calendar), Prompts per day, Catchphrases (which phrases from a fixed list you write to the agent most often; the card uses one of 20 layouts), Kind of work, Type (one of 27 animals, each with a pixel-art emblem), Comparison with others (only with your consent; with 100 or more participants, only when your result is in the better half) and Character sheet.

![Four cards with sample data](docs/karty.png)

## Your conversations stay with you

- Python scripts do the counting on your machine. The agent does not read your conversations: the scripts give it only numbers and category names, never the text of your prompts.
- The scripts send nothing anywhere. The one exception is the Comparison card: the agent asks for consent, and only after a "yes" a script sends three things to the skill author's server: a random install ID, the year and your token count. Without consent there is no card and nothing goes to the server.
- The agent itself talks to its provider's servers as always, so the numbers and your answers in this conversation go there like any other conversation with it.
- The scripts read Claude Code (`~/.claude/`), Codex (`~/.codex/`) and Antigravity (`~/.gemini/antigravity/`). A missing agent is fine.

## Install and run

Paste this into Claude Code (or Codex):

```
Clone https://github.com/lukaszhodorowicz/Agent-Wrapped-2026 into ~/.claude/skills/rok-z-agentem, read its SKILL.md and make my AI Wrapped.
```

That is all. The agent installs what the video needs by itself, all in the folder `~/.cache/rok-z-agentem/venv`: Python libraries (playwright, Pillow), a Chromium browser to record the video (only if you have no Chrome) and ffmpeg (only if your system has none). Then it collects the numbers, asks you how to sign your cards (for example @ania.pisze) and whether you want the comparison with others, and finally renders the video. It usually takes about half an hour. At the end you get the address of the local page with the results. You need Python 3.9 or newer.

Already installed? Type `make my AI Wrapped for this year`.

## For the curious

- `SKILL.md`: step-by-step instructions for the agent (in Polish).
- `references/dane-kart.md`: the data the scripts hand over to the cards.
- `dane/teksty.json`: every card text, with the rules for when each one fits.
- `dane/film.json`: card order, transitions and video speed.
- `serwer/`: the comparison server (one file, SQLite, stores only the install ID, the year and the token count).

## License and credits

Code: [MIT](LICENSE). Fonts Bricolage Grotesque and Figtree (embedded in `karty/fonts.css`): SIL Open Font License 1.1, license texts in `licencje/`. Agent icons: [Lobe Icons](https://github.com/lobehub/lobe-icons) (MIT). Music in the video: generated with Google Lyria 3 Pro, terms of use in `licencje/MUZYKA.md`. Claude Code, Codex and Antigravity names and logos belong to their owners; this is an independent project, not affiliated with Anthropic, OpenAI or Google.

Author: [Łukasz Hodorowicz](https://lukaszhodorowicz.pl).
