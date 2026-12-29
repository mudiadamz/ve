# ve

A text editor for the terminal, with Vim's keys and easier to read. One Python file, nothing to install beside it.

![ve with suggestions and errors in a Python file](https://raw.githubusercontent.com/mudiadamz/ve/main/docs/suggestions.png)

- **Vim's keys as you know them**: motions, operators, text objects, counts, `.`, visual mode, `:s`, search.
- **It tells you what it is doing**: the mode in colour, the keys worth knowing beside it. Stop after `d` or `c` and it shows what can follow.
- **Language servers**: errors in the text, what a name is, where it is defined, suggestions as you type.
- **Runs your code**: `:run` saves the file and runs it.
- **Easy on the eyes**: soft colours for Python, JavaScript, TypeScript, JSON, Markdown, shell, PowerShell, Java, C, C++, Rust, Go, HTML, CSS, YAML, TOML, SQL and diffs.
- **Careful with your files**: saved whole or not at all, line endings and encoding kept, a file changed by another program not saved over.

Never used Vim? `ve --tutor` teaches the keys in five minutes, and this shows when you stop after `d`:

![What can follow d, shown over the text](https://raw.githubusercontent.com/mudiadamz/ve/main/docs/waiting.png)

## Why not just Vim?

Vim and Neovim are great, and ve keeps their keys. But:

- **They are too complex.** To get colours, suggestions, errors and key hints the way you want them, you pick plugins, a plugin manager and a config to hold them together. In ve they are there from the start; a language server is one install.
- **ve is easier to make your own.** Settings are plain lines, not a language to learn:

  ```
  wrap
  ts=2
  run php = php
  lsp php = intelephense --stdio
  ```

  Want more than that? The whole editor is one Python file, `ve.py`: change it, start ve again, done.

Stay with Vim or Neovim if you need splits, macros, several files at once or a plugin you cannot do without: ve has none of those.

## Install

Needs Python 3.8 or newer.

**Linux and macOS**

```
curl -fsSL https://raw.githubusercontent.com/mudiadamz/ve/main/install.sh | sh
```

**Windows** (PowerShell)

```
irm https://raw.githubusercontent.com/mudiadamz/ve/main/install.ps1 | iex
```

Then open a **new** terminal and type `ve --tutor`.

- **For you alone**: no administrator, no sudo. It goes in `~/.local`, or `%LOCALAPPDATA%\Programs\ve` on Windows.
- **Look before you run it**: [install.sh](install.sh), [install.ps1](install.ps1). Or `git clone` this repository and run the one in it.
- **Update**: the same line again.
- **Remove**: `curl -fsSL https://raw.githubusercontent.com/mudiadamz/ve/main/install.sh | sh -s -- --uninstall`, or on Windows `powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\ve\install.ps1" -Uninstall`. Your settings stay.
- **Without Python, on Windows**: `pip install pyinstaller` and `python build.py` make `dist/ve-VERSION-windows-x64.zip`, a `ve.exe` for PCs that have no Python. Unpack it there and run its `install.ps1`. It is not signed, so Windows may warn the first time.

## The first five minutes

```
ve --tutor          learn the keys by doing them
ve notes.md         open a file, or start a new one
ve script.py:120    open it at line 120
```

| Key | What it does |
| --- | --- |
| `i` | start writing |
| `esc` | done writing |
| `ctrl-s` | save |
| `u` | undo |
| `/` | search |
| `:q` | leave (`:q!` throws your changes away) |
| `?` | every key |

## Supported languages

| Language | Files | Colours | `:run` | Language server |
| --- | --- | --- | --- | --- |
| Python | `.py` `.pyw` `.pyi` | yes | yes | yes |
| JavaScript | `.js` `.mjs` `.cjs` `.jsx` | yes | yes | yes |
| TypeScript | `.ts` `.tsx` | yes | yes | yes |
| Shell | `.sh` `.bash` `.zsh`, Makefile, Dockerfile | yes | scripts only | your own |
| PowerShell | `.ps1` `.psm1` `.psd1` | yes | `.ps1` | your own |
| Go | `.go` | yes | yes | your own |
| Rust | `.rs` | yes | with cargo | your own |
| Java | `.java` | yes | yes | your own |
| Kotlin | `.kt` | as Java | your own | your own |
| C, C++ | `.c` `.h` `.cpp` `.hpp` `.cc` `.cxx` | yes | your own | your own |
| C# | `.cs` | as C | your own | your own |
| HTML, XML, SVG, Vue | `.html` `.htm` `.xml` `.svg` `.vue` | yes | your own | your own |
| CSS, SCSS | `.css` `.scss` | yes | your own | your own |
| JSON | `.json` `.jsonc` | yes | your own | your own |
| YAML | `.yml` `.yaml` | yes | your own | your own |
| TOML, INI | `.toml` `.ini` `.cfg` `.conf` | yes | your own | your own |
| SQL | `.sql` | yes | your own | your own |
| Markdown | `.md` `.markdown` | yes | your own | your own |
| Diffs | `.diff` `.patch` | yes | your own | your own |

"Your own" is one line in `:settings`: `run php = php`, `lsp php = intelephense --stdio`. A language that is not here can [borrow the colours of one that is](#other-file-extensions).

## Run your code

- `:run` saves the file and runs it: Python, JavaScript, TypeScript, PowerShell, shell, Java, Go, and Rust with cargo. `:run a b` gives it words.
- `:!git diff %` runs any command. `%` is the file you are in. On Windows the command is PowerShell's.
- Both run in the file's folder, with the whole terminal. `ctrl-c` stops the program, not ve. Any key brings the text back.

## Language servers

ve uses the same language servers as Neovim and VS Code. Install one, and it starts by itself with the next file you open:

| For | Install |
| --- | --- |
| Python | `npm install -g pyright` |
| JavaScript, TypeScript | `npm install -g typescript` (7 or newer), or typescript-language-server with an older one |
| Another language | `lsp php = intelephense --stdio` in `:settings` |

| Key | What it does |
| --- | --- |
| `]d` `[d` | the next problem, the one before |
| `K` | the problems on this line, and what the name under the cursor is |
| `gd` | to where it is defined; `ctrl-o` goes back |
| `tab` | while writing: pick a suggestion; `enter` takes it, `ctrl-n` asks for them |
| `:lsp` | which server helps here, or why none |

- A server runs beside ve while the file is open and can take a few hundred MB of memory. `nolsp` in `:settings` turns them off, `lsp py = off` for one extension.
- ve only starts servers it finds on your PATH, never from the folder you are in. A server may run parts of the project it looks at (TypeScript of the project's own `node_modules`, say), as it does in other editors.
- Taking a suggestion writes the word only; it adds no imports.

## Settings

`:settings` opens your settings: take the `#` off a line, then `:w`. They hold for every file.
`:set wrap` and the like change only the file you are in.

| Setting | What it does |
| --- | --- |
| `wrap` / `nowrap` | long lines wrapped at a word, or running off the side |
| `nu` / `rnu` | line numbers, or counted from the line you are on |
| `ts=4` | how wide a tab is |
| `sw=4` | spaces for one indentation, in a file that has none yet |
| `list` / `nolist` | spaces at a line's end shown as dots |
| `mouse` / `nomouse` | the mouse for ve, or left to the terminal |

### Other file extensions

In `:settings`, one a line:

```
ext php = c          .php files get the colours of C
run php = php        what :run does with them; the file goes on the end
run lua = lua % -v   or where a % stands
```

Languages for `ext`: python, javascript, json, shell, powershell, java, c, rust, go, css, yaml, ini, sql, markdown, html, diff, text.
A line of yours goes before what ve does by itself, so `run py = py -3.12` works too.

`NO_COLOR=1` turns the colours off.

## Good to know

- One file at a time: no splits, tabs or plugins.
- On Windows the mouse wheel scrolls; clicking and dragging work on Linux and macOS only, so far.
- Save before you close the terminal's window: ve cannot ask then, and unsaved text is lost.
- If ve stops on a bug, your unsaved text is kept beside the file as `NAME.ve-rescue`.

## Working on ve

- Everything is in `ve.py`, standard library only.
- Tests: `python -m unittest discover -s tests`
- What is done and what is next: [PLAN.md](PLAN.md)
