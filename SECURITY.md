# Security policy

## Reporting a vulnerability

Please do not open a public issue. Report it privately on GitHub: **Security → Report a vulnerability** in this repository ([direct link](https://github.com/lukaszhodorowicz/Agent-Wrapped-2026/security/advisories/new)).

Describe what an attacker can do, how to reproduce it and which commit you tested. You will get an answer within 7 days. A fix lands on `main` as soon as it is ready, and the advisory is published after that.

## Supported versions

The skill is installed from `main`. Only the latest commit on `main` gets security fixes, so update before reporting.

## What to keep in mind

- The scripts read the local history of your agents (Claude Code, Codex, Antigravity) on your computer. They keep only numbers, dates and keys from fixed lists, and send nothing anywhere.
- The only network call is the comparison (`bin/porownaj.py`), and only after your consent. It sends exactly 3 fields: a random installation number, the year and the token count.
- The server of the results page (`serwer/porownanie.py`) listens only on 127.0.0.1; HTTPS comes from a reverse proxy in front of it.
