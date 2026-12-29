# ve

A terminal text editor in one file, `ve.py` (standard library only, Python 3.8+).
Moved here from `D:\claude\common-scripts` on 2026-12-29.

- `class Editor` has no terminal in it: keys in through `key()`, a screen out of `render()`. Test there.
- Tests: `python -m unittest discover -s tests`.
- A key or a `:` command added: also in `KEYS` / `EX_HELP`; a setting: also in `SETTINGS`, `SETTINGS_START` and README.md.
- The lesson (`TUTOR`) is tested step by step in `class Tutor`: change both.
- Language servers: `class Server` (one process, on threads of its own) and `class Code` (the files, `tick()` between two keys). Nothing in the editor waits for one. Tests go through `tests/fake_server.py`. A server is started from PATH only (`on_path`), and never changes a file.
- Vim's keys do as Neovim does.
- What is next: PLAN.md. The look and the keys of a terminal tool: `D:\claude\common-scripts\CLI.md`.
- A release: raise `VERSION` in ve.py, commit, tag `vVERSION`, push the tag. `python build.py` makes the downloads here.
