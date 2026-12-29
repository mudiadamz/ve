# ve

A text editor for the terminal, with Vim's keys and easier to read. One Python file, nothing to install beside it.

![ve with suggestions and errors in a Python file](https://raw.githubusercontent.com/mudiadamz/ve/main/docs/suggestions.png)

- **Vim's keys as you know them**: motions, operators, text objects, counts, `.`, visual mode, `:s`, search.
- **It tells you what it is doing**: the mode in colour, the keys worth knowing beside it. Stop after `d` or `c` and it shows what can follow.
- **Language servers**: errors in the text, what a name is, where it is defined, suggestions as you type.
- **Runs your code**: `:run` saves the file and runs it.
- **Easy on the eyes**: soft colours for Python, JavaScript, TypeScript, JSON, Markdown, shell, PowerShell, Java, Kotlin, C, C++, C#, Rust, Go, PHP, Ruby, Lua, HTML, CSS, YAML, TOML, SQL and diffs.
- **Careful with your files**: saved whole or not at all, line endings and encoding kept, a file changed by another program not saved over.

Never used Vim? `ve --tutor` teaches the keys in five minutes, and this shows when you stop after `d`:

![What can follow d, shown over the text](https://raw.githubusercontent.com/mudiadamz/ve/main/docs/waiting.png)

## Why not just Vim?

Vim and Neovim are great, and ve keeps their keys. But:

- **They are too complex.** To get colours, suggestions, errors and key hints the way you want them, you pick plugins, a plugin manager and a config to hold them together. In ve they are there from the start; a language server is one install.
- **ve is easier to make your own.** Settings are a short YAML file, not a language to learn:

  ```yaml
  wrap: true
  ts: 2
  run:
    dart: dart
  servers:
    dart: dart language-server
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
| `?` | every key; `/` there finds one by a word |

## Supported languages

| Language | Files | `:run` | Language server |
| --- | --- | --- | --- |
| Python | `.py` `.pyw` `.pyi` | yes | `npm install -g pyright` |
| JavaScript | `.js` `.mjs` `.cjs` `.jsx` | yes | `npm install -g typescript` (7 or newer) |
| TypeScript | `.ts` `.tsx` | yes | the same |
| Shell | `.sh` `.bash` `.zsh`, Makefile | scripts | `npm install -g bash-language-server` (not for `.zsh`, Makefile) |
| Dockerfile | Dockerfile | - | `npm install -g dockerfile-language-server-nodejs` |
| PowerShell | `.ps1` `.psm1` `.psd1` | `.ps1` | - |
| Go | `.go` | yes | `go install golang.org/x/tools/gopls@latest` |
| Rust | `.rs` | with cargo | `rustup component add rust-analyzer` |
| Java | `.java` | yes | [jdtls](https://github.com/eclipse-jdtls/eclipse.jdt.ls) |
| Kotlin | `.kt` `.kts` | with kotlinc | [kotlin-lsp](https://github.com/Kotlin/kotlin-lsp) |
| C, C++ | `.c` `.h` `.cpp` `.hpp` `.cc` `.cxx` | with cc, gcc or clang | [clangd](https://clangd.llvm.org/installation) |
| C# | `.cs` | a project; a file alone with .NET 10 | `dotnet tool install -g csharp-ls` |
| PHP | `.php` | yes | `npm install -g intelephense` |
| Ruby | `.rb` `.rake` `.gemspec`, Gemfile, Rakefile | yes | `gem install solargraph` |
| Lua | `.lua` | yes | [lua-language-server](https://github.com/LuaLS/lua-language-server) |
| HTML | `.html` `.htm` | - | `npm install -g vscode-langservers-extracted` |
| CSS, SCSS | `.css` `.scss` | - | the same |
| JSON | `.json` `.jsonc` | - | the same |
| XML, SVG | `.xml` `.svg` | - | [lemminx](https://github.com/eclipse-lemminx/lemminx) |
| Vue | `.vue` | - | - |
| YAML | `.yml` `.yaml` | - | `npm install -g yaml-language-server` |
| TOML | `.toml` | - | [taplo](https://taplo.tamasfe.dev/) |
| INI | `.ini` `.cfg` `.conf` | - | - |
| SQL | `.sql` | - | `go install github.com/sqls-server/sqls@latest` |
| Markdown | `.md` `.markdown` | - | [marksman](https://github.com/artempyanykh/marksman) |
| Diffs | `.diff` `.patch` | - | - |

All of them have colours. A language that is not here, or a `-`, takes [a line in the settings](#other-file-extensions).

## Run your code

- `:run` saves the file and runs it: Python, JavaScript, TypeScript, PowerShell, shell, Java, Kotlin, C, C++, C#, Go, PHP, Ruby, Lua, and Rust with cargo. `:run a b` gives it words.
- C, C++ and Kotlin are compiled first, one file alone, into ve's own cache folder. For more files: `:!make`.
- `:!git diff %` runs any command. `%` is the file you are in. On Windows the command is PowerShell's.
- Both run in the file's folder, with the whole terminal. `ctrl-c` stops the program, not ve. Any key brings the text back.

## Language servers

ve uses the same language servers as Neovim and VS Code. Install one, and it starts by itself with the next file you open. [The table above](#supported-languages) says which; `dart: dart language-server` under `servers:` in `:settings` names another. With a TypeScript older than 7, install typescript-language-server too.

| Key | What it does |
| --- | --- |
| `]d` `[d` | the next problem, the one before |
| `K` | the problems on this line, and what the name under the cursor is |
| `gd` | to where it is defined; `ctrl-o` goes back |
| `tab` | while writing: pick a suggestion; `enter` takes it, `ctrl-n` asks for them |
| `:lsp` | which server helps here, or why none |

- A server runs beside ve while the file is open and can take a few hundred MB of memory. `lsp: false` in `:settings` turns them off, `py: off` under `servers:` for one extension.
- ve only starts servers it finds on your PATH, never from the folder you are in. A server may run parts of the project it looks at (its `node_modules`, or the build files of Rust, Java, Kotlin, C# and Ruby), as it does in other editors. For projects you do not trust: `lsp: false`.
- Taking a suggestion writes the word only; it adds no imports.

## Formatting

`:format` puts the file in order with the formatter of its language. To have it at each save, take the `#` off `format: true` in `:settings`.

| For | Formatter, from your PATH |
| --- | --- |
| Python | ruff, or black (`pip install ruff`) |
| JavaScript, TypeScript, Vue, HTML, CSS, JSON, YAML, Markdown | prettier (`npm install -g prettier`) |
| Go, Rust | gofmt, rustfmt |
| C, C++ | clang-format |
| Java, Kotlin | google-java-format or clang-format, ktfmt |
| Shell, Lua, TOML | shfmt, stylua, taplo |

- Another one: `sql: sql-formatter -l postgresql` under `formatters:` in `:settings`. It gets the text and gives it back in order; a `%` in it is the file's name. `py: off` turns one off.
- One change: `u` takes it back.
- Text it cannot read (a bracket not closed, say) is saved as it is, and ve says why. A formatter has 5 seconds.
- A formatter reads the project's own settings, and prettier's can be a program: no `format: true` for projects you do not trust.

## Settings

`:settings` opens your settings, `settings.yml`: take the `#` off a line, then `:w`. They hold for every file.
`:set wrap` and the like change only the file you are in.

| In `settings.yml` | With `:set` | What it does |
| --- | --- | --- |
| `wrap: true` | `wrap` / `nowrap` | long lines wrapped at a word, or running off the side |
| `nu: true` | `nu` / `nonu` | line numbers |
| `rnu: true` | `rnu` / `nornu` | line numbers counted from the line you are on |
| `ts: 4` | `ts=4` | how wide a tab is |
| `sw: 4` | `sw=4` | spaces for one indentation; in the settings, for a file that has none yet |
| `list: true` | `list` / `nolist` | spaces at a line's end shown as dots |
| `lsp: true` | `lsp` / `nolsp` | language servers |
| `format: true` | `format` / `noformat` | the formatter at each save, or never |
| `mouse: true` | `mouse` / `nomouse` | the mouse for ve, or left to the terminal |

The settings were plain lines in `settings.txt` before. That file still counts until there is a `settings.yml`; `:settings`, then `:w` makes one from it.

### Other file extensions

In `:settings`, by extension:

```yaml
languages:
  dart: java                    # .dart files get the colours of Java
run:
  dart: dart                    # what :run does with them; the file goes on the end
  lua: lua % -v                 # or where a % stands
servers:
  dart: dart language-server    # their language server
formatters:
  sql: sql-formatter            # their formatter, at each save
```

Names for `languages:`: python, javascript, json, shell, powershell, java, kotlin, c, csharp, rust, go, php, ruby, lua, css, yaml, ini, sql, markdown, html, diff, text.
A line of yours goes before what ve does by itself, so `py: py -3.12` under `run:` works too.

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
