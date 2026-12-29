# Plan: ve for other people

Someone who has never seen ve can install it, learn it and trust it with a file.

## 1.0 - ready to hand over

- [x] A project of its own
- [x] Windows download that needs no Python, with an installer and an uninstaller
- [x] Linux and macOS: `install.sh`
- [x] `ve --tutor`: the keys by doing them
- [x] `:settings`: settings that stay
- [x] `ve --version`, and a clear word for an option it does not have
- [x] README for users
- [x] Tests on Windows, Linux and macOS, and a release from a tag
- [x] On GitHub, public
- [ ] A licence
- [ ] Tag `v1.3.0`: the first downloads

## Next - what people will miss first

- [x] Running the file: `:run`, `:!command` (1.1.0)
- [x] Other extensions: their language and what runs them, in the settings (1.2.0)
- [x] Language servers: problems, `K`, `gd`, suggestions (1.3.0)
- [x] Kotlin, C#, PHP, Ruby and Lua; `:run` for C and C++ too; a language server for nearly every language
- [x] Formatters: `:format`, and `format: true` in the settings for each save
- [x] The settings in YAML, `settings.yml`; an old `settings.txt` is taken over
- [ ] Language servers: rename, every use of a name, quick fixes
- [ ] Mouse clicks and drags on Windows
- [ ] Paste from the system clipboard with `p` (copying to it works already)
- [ ] Unsaved text kept when the terminal is closed or the PC stops
- [ ] Several files: `ve a b`, `:n`, `:b`

## Later

- [ ] `winget install`, `brew install`
- [ ] A signed `ve.exe`, so Windows does not warn
- [ ] Colours for a light terminal
