#!/usr/bin/env python3
"""
ve - a text editor for the terminal, with Vim's keys and easier to read.

    ve FILE               open FILE (a new one if it is not there yet)
    ve FILE:12            ... at line 12 (as grep and compilers print it)
    ve +12 FILE           ... the same
    ve                    an empty page; :w NAME gives it a name
    ve --tutor            the keys by doing them, in about five minutes
    ve --version          which ve this is

Vim's keys, as you know them: hjkl, w b e, 0 ^ $, gg G, f t ; ,, %, { },
counts (3j, d2w), operators with motions and text objects (dw, ci", da(,
yip, >j, gUiw), x dd yy p P, i a I A o O, J r ~, u ctrl-r, . to repeat,
v V to select, / n N * # to search, :w :q :wq :x :e :s :set and :NUMBER.

Easier to read than Vim as it comes:
    - the text in soft colours by its language (Python, JavaScript and
      TypeScript, JSON, Markdown, shell, PowerShell, Java, Kotlin, C and C++,
      C#, Rust, Go, PHP, Ruby, Lua, HTML and XML, CSS, YAML, TOML and INI,
      SQL, diffs);
    - the line you are on lit, its number bright; the others dim;
    - a faint guide down each level of indentation, spaces left at the
      end of a line shown as dim dots;
    - long lines wrapped at a word, the rest of a line under its own
      indentation (Markdown and text; :set wrap / nowrap for any file);
    - the bracket that matches the one under the cursor lit;
    - what you copy lit for a moment, every match of a search lit as you
      type it, with "3 of 12".

And it tells you what it is doing:
    - the mode in colour at the bottom left, the keys worth knowing for
      it beside it (? lists every key, / there finds one by a word);
    - stop after a key that waits for more (d, c, y, g, z, f, an i or a in
      d i ...) and what can follow it shows at the bottom;
    - type : and the commands that start so show over the line, with
      what each does; down goes into them, up and down choose one; tab
      completes a command or a file's name;
    - the mouse: a click puts the cursor there, a drag selects, the wheel
      scrolls (on Windows the wheel only, so far);
    - ctrl-s saves in any mode; ctrl-c leaves (asking first if there is
      something unsaved); quitting never throws away work silently.

Where you were in each file is kept and you come back to it (in the
cache folder: %LOCALAPPDATA%\\ve on Windows). A file is saved whole or not
at all (written beside it, then put in its place), with its line endings
(LF or CRLF), its encoding and whether it ended with a newline kept; one
changed on disk since it was opened is not saved over without :w!. If
ve itself trips over a bug, it says so and your text stays as it was.

:run saves the file and runs it (Python, JavaScript, TypeScript, PowerShell,
shell, Java, Kotlin, C, C++, C#, Go, PHP, Ruby, Lua, Rust with cargo): it has
the whole terminal, and any key after it brings the text back. :!command runs
any command so, % in it the file's name. Both run in the file's folder.

With a language server on PATH (pyright for Python, clangd for C, gopls for
Go ...: :lsp names the one a file wants) ve marks problems in the text, ]d and [d go from one to the next, K explains the name under
the cursor, gd goes to where it is defined and ctrl-o back, and suggestions
show as you type: tab picks one, enter takes it. "dart: COMMAND" under
servers: in the settings names another one; "lsp: false" there turns them off.

:format puts the file in order with its language's formatter, when that is on
PATH (ruff, prettier, gofmt, rustfmt, clang-format ...). "format: true" in the
settings does it at each save; "dart: dart format" under formatters: names
another one.

Settings you want every time go in a file, settings.yml (wrap: true, ts: 2
...): :settings opens it. There you also say what ve does with an extension it
does not know: "dart: java" under languages: colours .dart files as Java, and
"dart: dart" under run: is what :run does with them.

? in ve: every key. Needs Python 3.8+, nothing else; Windows, macOS, Linux.
"""
import difflib
import itertools
import json
import os
import queue
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import traceback
import unicodedata
import urllib.parse
import zlib

VERSION = "1.3.0"
WINDOWS = os.name == "nt"
MAC = sys.platform == "darwin"
E = "\033"
NO_COLOR = bool(os.environ.get("NO_COLOR"))

# ------------------------------------------------------------- colours ---
#
# Soft colours from the 256, for a dark terminal. With NO_COLOR, none:
# bold, underline and reverse still mark what must stand out.

FG = {
    "kw": "38;5;176", "str": "38;5;150", "com": "3;38;5;244", "num": "38;5;216",
    "const": "38;5;216", "type": "38;5;180", "fn": "38;5;111", "var": "38;5;116",
    "pre": "38;5;176", "head": "1;38;5;111", "bold": "1", "em": "3", "code": "38;5;180",
    "link": "4;38;5;111", "quote": "3;38;5;246", "add": "38;5;150", "del": "38;5;210",
    "tag": "38;5;176", "attr": "38;5;180",
    "error": "38;5;210", "warn": "38;5;222", "info": "38;5;110",
    "guide": "38;5;237", "trail": "38;5;131", "ctrl": "38;5;203", "more": "38;5;242",
}
BG = {"line": "48;5;235", "sel": "48;5;60", "match": "48;5;58", "cur": "48;5;136;38;5;234",
      "bracket": "48;5;240;1", "flash": "48;5;24"}
UI = {
    "num": "38;5;239", "num-here": "1;38;5;180", "tool": "1;38;5;111", "dim": "38;5;244",
    "name": "1", "dot": "38;5;216", "right": "38;5;242", "key": "38;5;117", "word": "38;5;244",
    "info": "38;5;150", "error": "1;38;5;210", "warn": "38;5;222", "pending": "1;38;5;222",
    "panel": "48;5;236", "panel-title": "38;5;244;48;5;236", "panel-key": "38;5;117;48;5;236",
    "panel-word": "38;5;250;48;5;236", "section": "1;38;5;176",
    "NORMAL": "1;38;5;234;48;5;111", "INSERT": "1;38;5;234;48;5;150",
    "VISUAL": "1;38;5;234;48;5;176", "V-LINE": "1;38;5;234;48;5;176",
    "COMMAND": "1;38;5;234;48;5;222", "SEARCH": "1;38;5;234;48;5;222",
    "LEAVE?": "1;38;5;234;48;5;210", "KEYS": "1;38;5;234;48;5;111",
    "PICKED": "1;38;5;255;48;5;60",
}
if NO_COLOR:
    _keep = {"bold": "1", "em": "3", "link": "4", "head": "1", "com": "3"}
    FG = {k: _keep.get(k, "") for k in FG}
    BG = {k: ("7" if k in ("sel", "cur") else "4" if k in ("match", "bracket") else "") for k in BG}
    UI = {k: ("7" if k.isupper() else "1" if k in ("name", "tool", "num-here", "section", "error") else "")
          for k in UI}


def sgr(*codes):
    codes = [c for c in codes if c]
    return E + "[0" + "".join(";" + c for c in codes) + "m"


OFF = E + "[0m"


def ui(name, text):
    return sgr(UI[name]) + text + OFF


# --------------------------------------------------------------- widths ---

def width_of(ch):
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def cells(text):
    return sum(width_of(ch) for ch in re.sub(r"\x1b\[[0-9;]*m", "", text))


def dcols(line, ts):
    """Where each character of line starts on the screen, and where the
    line ends: len(line) + 1 numbers. A tab reaches the next stop."""
    out, d = [], 0
    for ch in line:
        out.append(d)
        d += (ts - d % ts) if ch == "\t" else (2 if ord(ch) < 32 or ord(ch) == 127 else width_of(ch))
    out.append(d)
    return out


def col_at(line, d, ts):
    """The character covering screen column d (len(line) past the end)."""
    cols = dcols(line, ts)
    for i in range(len(line)):
        if cols[i + 1] > d:
            return i
    return len(line)


SGR_TOKEN = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|.", re.S)


def clip(row, width):
    """A screen row cut to width cells, its colour codes kept."""
    if cells(row) <= width:
        return row
    out, n = [], 0
    for tok in SGR_TOKEN.findall(row):
        if len(tok) > 1:
            out.append(tok)
            continue
        w = width_of(tok)
        if n + w > width:
            break
        out.append(tok)
        n += w
    return "".join(out) + OFF


def splice(row, col, piece, width):
    """piece (width cells) put over a drawn row at column col."""
    out, used, style, after = [], 0, "", False
    for tok in SGR_TOKEN.findall(row):
        if tok[0] == E:
            style = tok
            if used < col or after:
                out.append(tok)
            continue
        w = sum(width_of(ch) for ch in tok)
        if used + w <= col:
            out.append(tok)
        elif used >= col + width:
            if not after:
                out.append(" " * (col - min(col, used)) + OFF + piece + style)
                after = True
            out.append(tok)
        elif used < col:
            out.append(" " * (col - used))          # (a wide character cut in two)
        used += w
    if not after:
        out.append(OFF + " " * max(0, col - used) + piece)
    return "".join(out) + OFF


def fit_left(text, room):
    """The end of text that fits in room cells."""
    out, n = "", 0
    for ch in reversed(text):
        if n + width_of(ch) > room:
            break
        out, n = ch + out, n + width_of(ch)
    return out


def fit(text, room):
    """text cut to room cells (… at the cut)."""
    if cells(text) <= room:
        return text
    out, n = "", 0
    for ch in text:
        if n + width_of(ch) > room - 1:
            break
        out, n = out + ch, n + width_of(ch)
    return out + "…"


# ------------------------------------------------------------ languages ---

class Lang:
    """What colours a language's text: its words, comments and strings."""

    def __init__(self, name, keywords="", constants="", types="", line=(), block=None, strings="\"'",
                 multi=(), defs="", caps=False, vars=None, calls=True, nocase=False, markup=None,
                 json_keys=False, decorators=False, macros=False, pre=False, keys=None):
        self.name = name
        fold = (lambda s: s.lower()) if nocase else (lambda s: s)
        self.keywords = set(fold(keywords).split())
        self.constants = set(fold(constants).split())
        self.types = set(fold(types).split())
        self.defs = set(fold(defs).split())
        self.line, self.block, self.strings, self.multi = tuple(line), block, strings, tuple(multi)
        self.caps, self.calls, self.nocase, self.markup = caps, calls, nocase, markup
        self.vars = re.compile(vars) if vars else None
        self.json_keys, self.decorators, self.macros, self.pre = json_keys, decorators, macros, pre
        self.keys = re.compile(keys) if keys else None
        # what can start a comment or string that runs on to the next line
        self.delims = tuple(d for d in ((block[0],) if block else ()) + self.multi)


C_LIKE = dict(line=("//",), block=("/*", "*/"))
LANGS = {
    "python": Lang("python", "and as assert async await break class continue def del elif else except finally "
                   "for from global if import in is lambda nonlocal not or pass raise return try while with "
                   "yield match case", "True False None self cls", "int str float bool list dict set tuple "
                   "bytes object type", line=("#",), multi=('"""', "'''"), defs="def class", caps=True,
                   decorators=True),
    "javascript": Lang("javascript", "break case catch class const continue debugger default delete do else "
                       "export extends finally for from function if import in instanceof let new of return "
                       "static super switch this throw try typeof var void while with yield async await "
                       "interface type enum implements private public protected readonly as declare "
                       "namespace abstract get set", "true false null undefined NaN Infinity",
                       "string number boolean any unknown never void object", multi=("`",),
                       defs="function class interface type enum", caps=True, **C_LIKE),
    "json": Lang("json", "", "true false null", strings='"', json_keys=True, calls=False),
    "shell": Lang("shell", "if then else elif fi for while until do done case esac in function return "
                  "local export source set unset readonly declare exit shift trap eval exec cd echo "
                  "printf test", "true false", line=("#",), vars=r"\$(?:\{[^}]*\}|\w+|[@#?*!$-])",
                  calls=False),
    "powershell": Lang("powershell", "if else elseif switch foreach for while do until function param "
                       "return try catch finally throw begin process end in break continue exit filter "
                       "trap class enum using", "$true $false $null true false null", line=("#",),
                       block=("<#", "#>"), vars=r"\$[\w:]+", nocase=True, calls=False,
                       keys=r"\b[A-Z][a-z]+-[A-Z]\w*"),
    "java": Lang("java", "abstract assert break case catch class continue default do else enum extends final "
                 "finally for if implements import instanceof interface native new package private protected "
                 "public return static super switch synchronized this throw throws transient try void "
                 "volatile while var record yield sealed permits", "true false null",
                 "int long short byte char boolean float double", multi=('"""',), defs="class interface enum record",
                 caps=True, decorators=True, **C_LIKE),
    "c": Lang("c", "auto break case const continue default do else enum extern for goto if inline register "
              "restrict return signed sizeof static struct switch typedef union unsigned volatile while "
              "class namespace template typename public private protected virtual override new delete "
              "using try catch throw constexpr operator friend explicit mutable this",
              "true false NULL nullptr", "int long short char float double void bool size_t auto", caps=True,
              pre=True, defs="struct class enum union namespace", **C_LIKE),
    "csharp": Lang("csharp", "abstract as async await base break case catch checked class const continue default "
                   "delegate do else enum event explicit extern finally fixed for foreach get goto if implicit in "
                   "init interface internal is lock nameof namespace new not operator or and out override params "
                   "partial private protected public readonly record ref required return sealed set sizeof "
                   "stackalloc static struct switch this throw try typeof unchecked unsafe using value virtual "
                   "volatile when where while with yield", "true false null",
                   "bool byte sbyte char decimal double float int uint nint nuint long ulong short ushort object "
                   "string dynamic var void", multi=('"""',), defs="class struct interface enum namespace",
                   caps=True, pre=True, **C_LIKE),
    "kotlin": Lang("kotlin", "abstract actual annotation as break by catch class companion const constructor "
                   "continue crossinline data do else enum expect external final finally for fun get if import in "
                   "infix init inline inner interface internal is lateinit noinline object open operator out "
                   "override package private protected public reified return sealed set super suspend tailrec "
                   "this throw try typealias val value var vararg when where while", "true false null it",
                   multi=('"""',), defs="class interface object typealias", caps=True, decorators=True, **C_LIKE),
    "php": Lang("php", "abstract and as break callable case catch class clone const continue declare default do "
                "echo else elseif empty enddeclare endfor endforeach endif endswitch endwhile enum extends final "
                "finally fn for foreach function global goto if implements include include_once instanceof "
                "insteadof interface isset list match namespace new or print private protected public readonly "
                "require require_once return static switch throw trait try unset use var while xor yield",
                "true false null TRUE FALSE NULL self parent $this",
                "array bool float int iterable mixed never object string void", line=("//", "#"),
                block=("/*", "*/"), defs="class interface trait enum", caps=True, vars=r"\$\w+"),
    "ruby": Lang("ruby", "alias and begin break case class def defined? do else elsif end ensure for if in module "
                 "next not or redo rescue retry return super then undef unless until when while yield require "
                 "require_relative include extend attr_reader attr_writer attr_accessor private protected public "
                 "raise loop lambda proc puts", "true false nil self", line=("#",), defs="def class module",
                 caps=True, vars=r"\$\w+", keys=r"@{1,2}[^\W\d]\w*|(?<!:):[^\W\d]\w*[?!]?|[^\W\d]\w*:(?=\s)"),
    "lua": Lang("lua", "and break do else elseif end for function goto if in local not or repeat return then until "
                "while", "true false nil self", line=("--",), block=("--[[", "]]"), multi=("[[",)),
    "rust": Lang("rust", "fn let mut pub struct enum impl trait use mod match if else loop while for in return "
                 "break continue as where move ref crate super const static unsafe async await dyn type",
                 "true false None Some Ok Err self Self", "i8 i16 i32 i64 i128 isize u8 u16 u32 u64 u128 usize "
                 "f32 f64 bool char str String Vec Option Result Box", defs="fn struct enum trait mod type",
                 caps=True, macros=True, **C_LIKE),
    "go": Lang("go", "break case chan const continue default defer else fallthrough for func go goto if import "
               "interface map package range return select struct switch type var", "true false nil iota",
               "int int8 int16 int32 int64 uint uint8 uint16 uint32 uint64 float32 float64 string bool byte "
               "rune error any", multi=("`",), defs="func type", caps=False, **C_LIKE),
    "css": Lang("css", "important media import keyframes from to", "", "", block=("/*", "*/"), calls=False,
                keys=r"[\w-]+(?=\s*:(?!:))"),
    "yaml": Lang("yaml", "", "true false null yes no on off", line=("#",), calls=False,
                 keys=r"^\s*-?\s*[\w.\-\"' ]+?(?=\s*:(\s|$))"),
    "ini": Lang("ini", "", "true false", line=("#", ";"), calls=False, keys=r"^\s*[\w.\-]+(?=\s*=)"),
    "sql": Lang("sql", "select from where insert into values update set delete create table index view join "
                "left right inner outer full cross on group by order having limit offset as and or not is in "
                "like between primary key foreign references drop alter add column distinct union all case "
                "when then else end exists with returning default unique check begin commit rollback",
                "null true false", "int integer text varchar char real float double boolean date timestamp "
                "blob numeric", line=("--",), block=("/*", "*/"), strings="'", nocase=True),
    "markdown": Lang("markdown", markup="md"),
    "html": Lang("html", markup="html"),
    "diff": Lang("diff", markup="diff"),
    "text": Lang("text", calls=False, strings=""),
}
EXTS = {
    "py": "python", "pyw": "python", "pyi": "python", "js": "javascript", "jsx": "javascript",
    "ts": "javascript", "tsx": "javascript", "mjs": "javascript", "cjs": "javascript", "json": "json",
    "jsonc": "json", "md": "markdown", "markdown": "markdown", "sh": "shell", "bash": "shell", "zsh": "shell",
    "ps1": "powershell", "psm1": "powershell", "psd1": "powershell", "java": "java", "kt": "kotlin", "kts": "kotlin",
    "c": "c", "h": "c", "cpp": "c", "hpp": "c", "cc": "c", "cxx": "c", "cs": "csharp", "rs": "rust", "go": "go",
    "php": "php", "rb": "ruby", "rake": "ruby", "gemspec": "ruby", "lua": "lua",
    "html": "html", "htm": "html", "xml": "html", "svg": "html", "vue": "html", "css": "css", "scss": "css",
    "yml": "yaml", "yaml": "yaml", "toml": "ini", "ini": "ini", "cfg": "ini", "conf": "ini", "sql": "sql",
    "diff": "diff", "patch": "diff", "txt": "text",
}
NAMES = {"makefile": "shell", "dockerfile": "shell", ".bashrc": "shell", ".zshrc": "shell", ".profile": "shell",
         ".gitattributes": "ini", ".gitignore": "shell", "commit_editmsg": "diff", "gemfile": "ruby", "rakefile": "ruby"}
PROSE = ("markdown", "text")     # wrapped at a word from the start


def detect_lang(path, first_line=""):
    base = os.path.basename(path or "").lower()
    if base in NAMES:
        return NAMES[base]
    ext = base.rsplit(".", 1)[1] if "." in base else ""
    if ext in EXTS:
        return EXTS[ext]
    if first_line.startswith("#!"):
        for word, lang in (("python", "python"), ("node", "javascript"), ("php", "php"), ("ruby", "ruby"),
                           ("lua", "lua"), ("pwsh", "powershell"), ("sh", "shell")):
            if word in first_line:
                return lang
    return "text"


IDENT = re.compile(r"[^\W\d]\w*")
NUMBER = re.compile(r"(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)[a-zA-Z]*")


def close_of(line, start, delim, escapes=True):
    i = start
    while i < len(line):
        if escapes and line[i] == "\\":
            i += 2
            continue
        if line.startswith(delim, i):
            return i
        i += 1
    return -1


def highlight(lang, line, state=None):
    """The colours of one line: [(start, end, style)], and the state the next
    line starts in (inside a comment or a string that runs on), or None."""
    if lang.markup == "md":
        return highlight_md(line, state)
    if lang.markup == "html":
        return highlight_html(line, state)
    if lang.markup == "diff":
        return highlight_diff(line), None
    spans, i, n = [], 0, len(line)
    if state:
        kind, end = state
        j = close_of(line, 0, end, kind == "str")
        style = "com" if kind == "block" else "str"
        if j < 0:
            return [(0, n, style)], state
        spans.append((0, j + len(end), style))
        i = j + len(end)
    if lang.pre and line.lstrip().startswith("#"):
        return [(0, n, "pre")], None
    named = False                                   # the word after def, class, fn ...
    while i < n:
        ch = line[i]
        if lang.block and line.startswith(lang.block[0], i):
            j = line.find(lang.block[1], i + len(lang.block[0]))
            if j < 0:
                spans.append((i, n, "com"))
                return spans, ("block", lang.block[1])
            spans.append((i, j + len(lang.block[1]), "com"))
            i = j + len(lang.block[1])
            continue
        if lang.line and any(line.startswith(t, i) for t in lang.line):     # (after the block: Lua's --[[ is no --)
            spans.append((i, n, "com"))
            break
        delim = next((d for d in lang.multi if line.startswith(d, i)), None)
        if delim:
            end = "]]" if delim == "[[" else delim
            j = close_of(line, i + len(delim), end)
            if j < 0:
                spans.append((i, n, "str"))
                return spans, ("str", end)
            spans.append((i, j + len(end), "str"))
            i = j + len(end)
            continue
        if ch in lang.strings and lang.strings:
            j = close_of(line, i + 1, ch)
            end = n if j < 0 else j + 1
            style = "str"
            if lang.json_keys and line[end:].lstrip().startswith(":"):
                style = "fn"
            spans.append((i, end, style))
            i = end
            continue
        if lang.vars and ch == "$":
            m = lang.vars.match(line, i)
            if m:
                key = m.group().lower() if lang.nocase else m.group()
                spans.append((i, m.end(), "const" if key in lang.constants else "var"))
                i = m.end()
                continue
        if lang.keys and (i == 0 or not (line[i - 1].isalnum() or line[i - 1] in "_-")):
            m = lang.keys.match(line, i)
            if m and m.end() > i:
                spans.append((i, m.end(), "fn"))
                i = m.end()
                continue
        if ch in "0123456789" and (i == 0 or not (line[i - 1].isalnum() or line[i - 1] == "_")):
            m = NUMBER.match(line, i)
            spans.append((i, m.end(), "num"))
            i = m.end()
            continue
        if ch.isalpha() or ch == "_":
            m = IDENT.match(line, i) or re.compile(r".").match(line, i)
            word, end = m.group(), m.end()
            key = word.lower() if lang.nocase else word
            style = None
            if named:
                style, named = "fn", False
            elif key in lang.keywords:
                style = "kw"
                named = key in lang.defs
            elif key in lang.constants:
                style = "const"
            elif key in lang.types or (lang.caps and word[0].isupper() and any(c.islower() for c in word)):
                style = "type"
            elif lang.macros and line.startswith("!", end):
                style = "fn"
            elif lang.calls and line[end:].lstrip().startswith("("):
                style = "fn"
            if style:
                spans.append((i, end, style))
            i = end
            continue
        if ch == "@" and lang.decorators:
            m = re.match(r"@[\w.]+", line[i:])
            if m:
                spans.append((i, i + m.end(), "fn"))
                i += m.end()
                continue
        i += 1
    return spans, None


MD_INLINE = re.compile(r"`[^`]+`|\*\*[^*]+\*\*|__[^_]+__|(?<![\w*])\*[^*\s][^*]*\*(?![\w*])|"
                       r"(?<![\w_])_[^_\s][^_]*_(?![\w_])|\[[^\]]+\]\([^)\s]+\)|<https?://[^>]+>")


def highlight_md(line, state):
    n, s = len(line), line.lstrip()
    fence = s.startswith(("```", "~~~"))
    if state == "fence":
        return [(0, n, "code")], (None if fence else "fence")
    if fence:
        return [(0, n, "code")], "fence"
    if re.match(r"#{1,6}(\s|$)", s):
        return [(0, n, "head")], None
    if s.startswith(">"):
        return [(0, n, "quote")], None
    if re.fullmatch(r"\s*([-*_])(\s*\1){2,}\s*", line):
        return [(0, n, "more")], None
    spans = []
    m = re.match(r"\s*([-*+]|\d+[.)])\s", line)
    if m:
        spans.append((m.start(1), m.end(1), "kw"))
    for m in MD_INLINE.finditer(line):
        t = m.group()
        if t.startswith("`"):
            spans.append((m.start(), m.end(), "code"))
        elif t.startswith(("**", "__")):
            spans.append((m.start(), m.end(), "bold"))
        elif t.startswith("["):
            cut = t.index("](") + 1
            spans += [(m.start(), m.start() + cut, "link"), (m.start() + cut, m.end(), "more")]
        elif t.startswith("<"):
            spans.append((m.start(), m.end(), "link"))
        else:
            spans.append((m.start(), m.end(), "em"))
    return spans, None


def highlight_html(line, state):
    spans, i, n = [], 0, len(line)
    in_tag = state == "tag"
    if state == "comment":
        j = line.find("-->")
        if j < 0:
            return [(0, n, "com")], "comment"
        spans.append((0, j + 3, "com"))
        i = j + 3
    while i < n:
        if not in_tag:
            if line.startswith("<!--", i):
                j = line.find("-->", i + 4)
                if j < 0:
                    spans.append((i, n, "com"))
                    return spans, "comment"
                spans.append((i, j + 3, "com"))
                i = j + 3
                continue
            m = re.compile(r"</?[A-Za-z!?][\w:.-]*").match(line, i)
            if m:
                spans.append((i, m.end(), "tag"))
                i, in_tag = m.end(), True
                continue
            m = re.compile(r"&#?\w+;").match(line, i)
            if m:
                spans.append((i, m.end(), "const"))
                i = m.end()
                continue
            i += 1
            continue
        ch = line[i]
        if ch in "\"'":
            j = line.find(ch, i + 1)
            end = n if j < 0 else j + 1
            spans.append((i, end, "str"))
            i = end
            continue
        if line.startswith("/>", i) or ch == ">" or (ch == "?" and line.startswith("?>", i)):
            k = 2 if line.startswith(("/>", "?>"), i) else 1
            spans.append((i, i + k, "tag"))
            i, in_tag = i + k, False
            continue
        m = re.compile(r"[\w:.-]+").match(line, i)
        if m:
            spans.append((i, m.end(), "attr"))
            i = m.end()
            continue
        i += 1
    return spans, ("tag" if in_tag else None)


def highlight_diff(line):
    n = len(line)
    if line.startswith(("+++", "---", "diff ", "index ")):
        return [(0, n, "bold")]
    if line.startswith("@@"):
        return [(0, n, "kw")]
    if line.startswith("+"):
        return [(0, n, "add")]
    if line.startswith("-"):
        return [(0, n, "del")]
    if line.startswith("#"):
        return [(0, n, "com")]
    return []


# ------------------------------------------------------------------ keys ---
#
# A key is a string: a character ("a", "$"), or a name ("esc", "enter",
# "ctrl-d", "up", "shift-tab", "alt-x"). A paste is ("paste", text) and the
# mouse ("mouse", "press" | "drag" | "release" | "wheel-up" | "wheel-down",
# row, column), both counted from 1.

CSI_RE = re.compile(rb"\x1b\[([0-9;:<=>?]*)([ -/]*)([@-~])")
CSI_PART = re.compile(rb"\x1b\[[0-9;:<=>?]*[ -/]*")
SS3 = {b"A": "up", b"B": "down", b"C": "right", b"D": "left", b"H": "home", b"F": "end",
       b"P": "f1", b"Q": "f2", b"R": "f3", b"S": "f4"}
TILDE = {1: "home", 2: "insert", 3: "delete", 4: "end", 5: "pgup", 6: "pgdn", 7: "home", 8: "end",
         11: "f1", 12: "f2", 13: "f3", 14: "f4", 15: "f5", 17: "f6", 18: "f7", 19: "f8", 20: "f9",
         21: "f10", 23: "f11", 24: "f12"}
LETTER = {"A": "up", "B": "down", "C": "right", "D": "left", "H": "home", "F": "end",
          "P": "f1", "Q": "f2", "R": "f3", "S": "f4", "Z": "shift-tab"}
CONTROL = {0x0d: "enter", 0x0a: "enter", 0x09: "tab", 0x7f: "backspace", 0x08: "backspace",
           0x00: "ctrl-space", 0x1b: "esc", 0x1c: "ctrl-\\", 0x1d: "ctrl-]", 0x1e: "ctrl-^", 0x1f: "ctrl-_"}
PASTE_END = b"\x1b[201~"


def modifiers(n):
    n -= 1
    return ("ctrl-" if n & 4 else "") + ("alt-" if n & 2 else "") + ("shift-" if n & 1 else "")


class Decoder:
    """The bytes a terminal sends, as keys. Bytes that may be the start of
    more (an esc, half a character) wait for the rest, unless final: then a
    lone esc is the esc key. A paste (bracketed: the terminal marks it) is
    one ("paste", text), whatever is in it."""

    def __init__(self):
        self.buf, self.paste = b"", None

    def feed(self, data, final=False):
        self.buf += data
        out = []
        while self.buf or (self.paste is not None and final):
            if self.paste is not None:
                end = self.buf.find(PASTE_END)
                if end < 0:
                    if final:                       # (the end never came: what came is the paste)
                        self.paste += self.buf
                        self.buf = b""
                        out.append(self.pasted())
                        continue
                    cut = max(0, len(self.buf) - len(PASTE_END))
                    self.paste += self.buf[:cut]
                    self.buf = self.buf[cut:]
                    break
                self.paste += self.buf[:end]
                self.buf = self.buf[end + len(PASTE_END):]
                out.append(self.pasted())
                continue
            key, used = self.one(self.buf, final)
            if not used:
                break
            self.buf = self.buf[used:]
            if key == "paste-start":
                self.paste = bytearray()
            elif key is not None:
                out.append(key)
        return out

    def pasted(self):
        text = bytes(self.paste).decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
        self.paste = None
        return ("paste", text)

    def one(self, buf, final):
        """(the key at the start of buf, bytes it took); (None, 0) to wait."""
        b = buf[0]
        if b == 0x1b:
            if len(buf) == 1:
                return ("esc", 1) if final else (None, 0)
            nxt = buf[1]
            if nxt == ord("["):
                m = CSI_RE.match(buf)
                if not m:
                    if not final and len(buf) < 64 and CSI_PART.fullmatch(buf):
                        return None, 0
                    return "alt-[", 2
                return self.csi(m.group(1).decode("ascii", "replace"), chr(m.group(3)[0])), m.end()
            if nxt == ord("O"):
                if len(buf) < 3:
                    return (None, 0) if not final else ("alt-O", 2)
                name = SS3.get(buf[2:3])
                return (name, 3) if name else ("alt-O", 2)
            if nxt == 0x1b:
                return "esc", 1
            key, used = self.one(buf[1:], final)
            if not used:
                return None, 0
            return ("alt-" + key if isinstance(key, str) else key), 1 + used
        if b < 0x20 or b == 0x7f:
            if b in CONTROL:
                return CONTROL[b], 1
            return "ctrl-" + chr(96 + b), 1
        need = 1 if b < 0x80 else 2 if b >> 5 == 0b110 else 3 if b >> 4 == 0b1110 else 4 if b >> 3 == 0b11110 else 1
        if len(buf) < need:
            return (None, 0) if not final else (None, len(buf))
        return buf[:need].decode("utf-8", "replace"), need

    @staticmethod
    def csi(params, final):
        if params.startswith("<") and final in "Mm":
            try:
                b, x, y = (int(p) for p in params[1:].split(";")[:3])
            except ValueError:
                return None
            if b & 64:
                return ("mouse", "wheel-down" if b & 1 else "wheel-up", y, x)
            if b & 3:
                return None                     # (only the left button)
            kind = "drag" if b & 32 else "press" if final == "M" else "release"
            return ("mouse", kind, y, x)
        parts = params.split(";")
        mod = modifiers(int(parts[1])) if len(parts) > 1 and parts[1].isdigit() else ""
        if final == "~":
            code = int(parts[0]) if parts[0].isdigit() else 0
            if code == 200:
                return "paste-start"
            name = TILDE.get(code)
            return mod + name if name else None
        if final in LETTER:
            return mod + LETTER[final]
        if final == "u" and parts[0].isdigit():          # (kitty's keys)
            code = int(parts[0])
            name = {13: "enter", 27: "esc", 9: "tab", 127: "backspace"}.get(code) or chr(code)
            return mod + name
        return None


# --------------------------------------------------------------- tables ---

OPERATORS = {"d", "c", "y", ">", "<", "gu", "gU", "g~"}
CHANGES = {"d", "c", ">", "<", "gu", "gU", "g~"}
MOTIONS = {"h", "j", "k", "l", "left", "right", "up", "down", "w", "b", "e", "W", "B", "E", "0", "^", "$",
           "home", "end", "G", "{", "}", "%", ";", ",", "H", "M", "L", "n", "N", "enter", "+", "-", "_",
           "backspace", "space", "ctrl-left", "ctrl-right", "gg", "ge", "gE", "g_", "ctrl-n", "ctrl-p"}
CHAR_MOTIONS = {"f", "F", "t", "T"}
COMMANDS = {"x", "X", "s", "S", "D", "C", "Y", "p", "P", "u", "ctrl-r", "i", "a", "I", "A", "o", "O", "J",
            "~", ".", "v", "V", "*", "#", ":", "/", "?", "ctrl-d", "ctrl-u", "ctrl-f", "ctrl-b", "pgup",
            "K", "gd", "]d", "[d", "ctrl-o",
            "pgdn", "ctrl-e", "ctrl-y", "ctrl-s", "esc", "delete", "insert", "ctrl-c", "ctrl-g", "ctrl-l",
            "f1", "zz", "zt", "zb", "z.", "ZZ", "ZQ", "gv", "gJ", "ctrl-q"}
CHAR_COMMANDS = {"r"}
VISUAL = {"d", "x", "delete", "y", "c", "s", ">", "<", "~", "u", "U", "J", "p", "P", "o", "v", "V", "esc",
          "ctrl-c", ":", "D", "X", "Y", "C", "S", "R", "ctrl-s", "gu", "gU", "g~", "*", "?", "ctrl-d",
          "ctrl-u", "ctrl-f", "ctrl-b", "pgup", "pgdn", "ctrl-e", "ctrl-y", "ctrl-q"}
INSERT_CMDS = {"i", "a", "I", "A", "o", "O", "s", "S", "C"}
DOT_CMDS = {"x", "X", "s", "S", "D", "C", "p", "P", "J", "r", "~", "o", "O", "i", "a", "I", "A", "delete",
            "gJ"}
OPENERS, CLOSERS = "([{", ")]}"
PAIRS = {"(": ")", "[": "]", "{": "}", "<": ">", ")": "(", "]": "[", "}": "{", ">": "<"}
BAD = "bad"


def is_char(k):
    return isinstance(k, str) and len(k) == 1


def parse(keys, visual=False):
    """keys typed in normal (or visual) mode as one command: a dict - count,
    op, motion (name, char), obj (i or a, char), line (dd yy ...), cmd, arg -
    or None while more is needed, or BAD."""
    n = len(keys)

    def count_at(i):
        s = ""
        while i < n and is_char(keys[i]) and keys[i].isdigit() and (s or keys[i] != "0"):
            s += keys[i]
            i += 1
        return (int(s) if s else None), i

    def char_after(i):
        if i >= n:
            return None
        return keys[i] if is_char(keys[i]) else BAD

    def word_at(i):
        """The key at i, with the g, z, Z, ] or [ before it: (key, next i), None to wait."""
        if i >= n:
            return None
        k = keys[i]
        if k in ("g", "z", "Z", "]", "["):
            if i + 1 >= n:
                return None
            nxt = keys[i + 1]
            return (k + nxt if is_char(nxt) else BAD), i + 2
        return k, i + 1

    c1, i = count_at(0)
    got = word_at(i)
    if got is None:
        return None
    k, i = got
    if k == BAD:
        return BAD
    if visual:
        if k in ("i", "a"):
            ch = char_after(i)
            return None if ch is None else BAD if ch == BAD else {"obj": (k, ch), "count": c1}
        if k == "r":
            ch = char_after(i)
            return None if ch is None else BAD if ch == BAD else {"cmd": "r", "arg": ch, "count": c1}
        if k in VISUAL:
            return {"cmd": k, "count": c1}
    elif k in OPERATORS:
        c2, i = count_at(i)
        count = (c1 or 1) * (c2 or 1) if (c1 or c2) else None
        got = word_at(i)
        if got is None:
            return None
        m, i = got
        if m == BAD:
            return BAD
        if m == k[-1] or (k in ("gu", "gU", "g~") and m == k):        # dd yy >> guu gUU g~~
            return {"op": k, "line": True, "count": count}
        if m in ("i", "a"):
            ch = char_after(i)
            return None if ch is None else BAD if ch == BAD else {"op": k, "obj": (m, ch), "count": count}
        if m in CHAR_MOTIONS:
            ch = char_after(i)
            return None if ch is None else BAD if ch == BAD else {"op": k, "motion": (m, ch), "count": count}
        if m in MOTIONS:
            return {"op": k, "motion": (m, None), "count": count}
        return BAD
    if k in CHAR_MOTIONS:
        ch = char_after(i)
        return None if ch is None else BAD if ch == BAD else {"motion": (k, ch), "count": c1}
    if k in MOTIONS:
        return {"motion": (k, None), "count": c1}
    if visual:
        return BAD
    if k in CHAR_COMMANDS:
        ch = "\n" if i < n and keys[i] == "enter" else char_after(i)
        return None if ch is None else BAD if ch == BAD else {"cmd": k, "arg": ch, "count": c1}
    if k in COMMANDS:
        return {"cmd": k, "count": c1}
    return BAD


# What can follow a key that waits for more, shown when you stop there.
NEXT = {
    "op": [("w", "to the next word"), ("e", "to the end of the word"), ("b", "back a word"),
           ("$", "to the end of the line"), ("0 ^", "to the start of the line"), ("iw", "the word"),
           ("aw", "the word and a space after"), ('i" a"', "inside quotes, or with them"),
           ("i( a(", "inside brackets, or with them"), ("i{ i[ i<", "the same for { } [ ] < >"),
           ("ip", "the paragraph"), ("j k", "this line and the next, or above"),
           ("gg G", "to the top, to the bottom"), ("f· t·", "to a character, or up to it"),
           ("}", "to the end of the paragraph")],
    "g": [("gg", "the top"), ("ge", "back to the end of a word"), ("gu", "lowercase …"),
          ("gU", "uppercase …"), ("g~", "swap the case …"), ("gv", "select the last selection again"),
          ("gJ", "join lines without a space"), ("gd", "where this is defined (ctrl-o: back)")],
    "]": [("]d", "the next problem")], "[": [("[d", "the problem before")],
    "z": [("zz", "this line to the middle"), ("zt", "this line to the top"), ("zb", "this line to the bottom")],
    "Z": [("ZZ", "save and leave"), ("ZQ", "leave without saving")],
    "obj": [("w", "a word"), ("W", "a WORD (up to spaces)"), ("\" ' `", "quotes"), ("( ) b", "round brackets"),
            ("[ ]", "square brackets"), ("{ } B", "curly brackets"), ("< >", "angle brackets"),
            ("p", "a paragraph")],
}
CHAR_WAIT = {"f": "type a character: the cursor goes to the next one",
             "F": "type a character: the cursor goes back to it",
             "t": "type a character: the cursor goes up to the next one",
             "T": "type a character: the cursor goes back to just after it",
             "r": "type the character to put in its place"}
OP_NAMES = {"d": "delete", "c": "change", "y": "copy", ">": "indent", "<": "unindent", "gu": "lowercase",
            "gU": "uppercase", "g~": "swap case"}

# The : commands, for the hints over the command line and for tab.
EX_HELP = [
    ("w", "w [file]", "save (as file)"), ("q", "q", "leave"), ("q!", "q!", "leave, throwing away changes"),
    ("wq", "wq", "save and leave"), ("x", "x", "save if changed, and leave"),
    ("run", "run [words]", "save, and run this file (the words go to it)"),
    ("!", "!command", "run a command (% is this file)"),
    ("e", "e file", "open another file"), ("e!", "e!", "load this file again, throwing away changes"),
    ("s", "s/this/that/g", "replace (% before s: in the whole file; i: any case)"),
    ("%s", "%s/this/that/g", "replace in the whole file"), ("set", "set wrap · nowrap · nu · rnu · ts=4 · mouse",
                                                             "a setting"),
    ("settings", "settings", "the settings kept for every file"),
    ("lsp", "lsp", "the language server of this file, and how it is"),
    ("format", "format", "put the file in order with its formatter (:set format: at each save)"),
    ("noh", "noh", "stop lighting what was searched"), ("sort", "sort", "sort the lines (or the selected ones)"),
    ("d", "d", "delete the line (or the selected ones)"), ("help", "help [word]", "every key, or those about a word"),
    ("NUMBER", "12", "go to line 12 ($ the last)"),
]
FILE_COMMAND = re.compile(r"^(\s*)(e!?|w!?|saveas|wq)\s+(.*)$")        # those a file's name follows
SETTINGS = ("wrap", "nowrap", "number", "nonumber", "nu", "nonu", "relativenumber", "norelativenumber", "rnu",
            "nornu", "mouse", "nomouse", "list", "nolist", "ts=", "tabstop=", "sw=", "shiftwidth=",
            "lsp", "nolsp", "format", "noformat")

# Every key, for ? (grouped; a key's group name once, over its keys).
# The ? list. Short, so that it stands in columns: a key up to 15 wide, what
# it does up to 36, in words a person would look for with / there.
KEYS = [
    ("Moving", "h j k l  arrows", "left, down, up, right (5j: five)"),
    ("Moving", "w b e", "next word, back, word's end (W B E)"),
    ("Moving", "0 ^ $", "line's start, first character, end"),
    ("Moving", "gg G", "top, bottom of the file (12G: line)"),
    ("Moving", "{ }", "a paragraph back, on"),
    ("Moving", "f t F T", "to a character, up to it; back"),
    ("Moving", "; ,", "that again, the other way"),
    ("Moving", "%", "the bracket that matches"),
    ("Moving", "H M L", "top, middle, bottom of the screen"),
    ("Scrolling", "ctrl-d ctrl-u", "half a screen down, up"),
    ("Scrolling", "ctrl-f ctrl-b", "a screen down, up (pgdn pgup)"),
    ("Scrolling", "ctrl-e ctrl-y", "one line down, up"),
    ("Scrolling", "zz zt zb", "this line to middle, top, bottom"),
    ("Writing", "i a", "write before the cursor, after it"),
    ("Writing", "I A", "write at the line's start, its end"),
    ("Writing", "o O", "a new line below, above"),
    ("Writing", "esc", "done writing (ctrl-c too)"),
    ("Writing", "tab shift-tab", "indent, unindent"),
    ("Writing", "ctrl-w ctrl-u", "rub out a word, all before the cursor"),
    ("Changing", "x X", "delete the character here, before"),
    ("Changing", "dd cc yy", "delete, change, copy the line"),
    ("Changing", "d c y + motion", "delete, change, copy: dw c$ y} d3w"),
    ("Changing", "d c y + i or a", "inside, or around: diw ci\" da( dip"),
    ("Changing", "D C Y", "delete, change, copy to line's end"),
    ("Changing", "s S", "change the character, the line"),
    ("Changing", "r", "replace the character with the next"),
    ("Changing", "J", "join the next line to this one"),
    ("Changing", "~ g~", "swap case here, with a motion"),
    ("Changing", "gu gU", "lowercase, uppercase + motion: gUiw"),
    ("Changing", "> <  >> <<", "indent, unindent + motion; the line"),
    ("Changing", "p P", "paste after the cursor, before it"),
    ("Changing", "u ctrl-r", "undo, redo"),
    ("Changing", ".", "repeat the last change"),
    ("Selecting", "v V", "select characters, whole lines"),
    ("Selecting", "d y c", "delete, copy, change the selection"),
    ("Selecting", "> < ~ u U J", "indent, unindent, case, join it"),
    ("Selecting", "o", "to the selection's other end"),
    ("Selecting", "iw i\" i( ...", "a word, inside quotes, brackets"),
    ("Selecting", "gv", "the last selection again"),
    ("Selecting", "mouse", "the wheel scrolls" if WINDOWS else "click, drag to select, wheel scrolls"),
    ("Searching", "/", "search (a capital: that case only)"),
    ("Searching", "n N", "next match, the one before"),
    ("Searching", "* #", "the word here, onward or back"),
    ("Searching", "esc", "stop lighting the matches"),
    ("Code", "]d [d", "next problem or error, the one before"),
    ("Code", "K", "explain the name, this line's problems"),
    ("Code", "gd  ctrl-o", "go to definition, and back"),
    ("Code", "tab  enter", "pick a suggestion, take it"),
    ("Code", "ctrl-n", "while writing: ask for suggestions"),
    ("Code", ":lsp", "the language server here, or why none"),
    ("Files", "ctrl-s  :w", "save (:w name: save as)"),
    ("Files", ":q  ctrl-c", "leave, quit (not with work unsaved)"),
    ("Files", ":wq  :x  ZZ", "save and leave"),
    ("Files", ":q!  ZQ", "leave, throwing away changes"),
    ("Files", ":e file  :e!", "open a file; load this one again"),
    ("Files", "ctrl-g", "the file's name, size, where you are"),
    ("Commands", ":", "a command (tab completes, ↑ ↓ choose)"),
    ("Commands", ":run a b", "save and run the file, with a and b"),
    ("Commands", ":!command", "any shell command (% is the file)"),
    ("Commands", ":12  :$", "go to line 12, the last line"),
    ("Commands", ":s/a/b/g", "replace a with b on the line"),
    ("Commands", ":%s/a/b/g", "replace a with b in the file"),
    ("Commands", ":format", "put the file in order (its formatter)"),
    ("Commands", ":sort  :d", "sort the lines, delete them"),
    ("Commands", ":noh", "stop lighting the matches"),
    ("Settings", ":set wrap", "wrap long lines (nowrap: do not)"),
    ("Settings", ":set nu  rnu", "line numbers, counted from here"),
    ("Settings", ":set ts=4", "tab width"),
    ("Settings", ":set format", "the formatter runs at each save"),
    ("Settings", ":settings", "settings kept for every file"),
    ("Settings", "wrap: true", "there: one a line (it is YAML)"),
    ("Settings", "languages:", "there, dart: java  colours .dart so"),
    ("Settings", "run:", "there, dart: dart  is what :run does"),
    ("Help", "?  f1  :help", "this list (/ or :help word: search)"),
]

# -------------------------------------------------------------- storage ---


def cache_dir():
    if WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    elif MAC:
        base = os.path.expanduser("~/Library/Caches")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    path = os.path.join(base, "ve")
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        pass
    return path


PLACES_KEEP = 500


def places_file():
    return os.environ.get("VE_PLACES") or os.path.join(cache_dir(), "places.json")


def read_places():
    try:
        with open(places_file(), encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def keep_place(path, row, col):
    if not path:
        return
    places = read_places()
    places.pop(path, None)
    places[path] = [row, col]
    while len(places) > PLACES_KEEP:
        places.pop(next(iter(places)))
    try:
        with open(places_file(), "w", encoding="utf-8") as f:
            json.dump(places, f)
    except OSError:
        pass


SETTINGS_START = """\
# ve's settings, in YAML. Take the # off a line to use it, then :w
#wrap: true       # long lines wrapped at a word
#rnu: true        # line numbers counted from the line you are on
#nu: false        # line numbers
#list: false      # spaces at a line's end shown as dots
#mouse: false     # the mouse for ve, not for the terminal
#lsp: false       # language servers (problems, K, gd, suggestions)
#format: true     # the file put in order by its formatter at each save
#ts: 8            # how wide a tab is (4 when not set)
#sw: 2            # spaces for one indentation, in a file that has none yet

# By a file's extension. The language whose colours it gets:
languages:
#  dart: java

# What :run does with it (the file goes on the end, or where a % stands):
run:
#  dart: dart

# Its language server, from PATH (off: none):
servers:
#  dart: dart language-server

# Its formatter: the text goes in, the text in order comes out (off: none).
# Named here, it runs at each save without format: true.
formatters:
#  sql: sql-formatter -l postgresql
"""


def settings_file():
    if os.environ.get("VE_SETTINGS"):
        return os.environ["VE_SETTINGS"]
    if WINDOWS:
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "ve", "settings.yml")
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "ve", "settings.yml")


def old_settings_file():
    """Where they were before settings.yml: plain lines, "wrap", "run dart = dart"."""
    return os.path.splitext(settings_file())[0] + ".txt"


def settings_text():
    """The settings file; until there is one, what an old settings.txt says; or ""."""
    for path, read in ((settings_file(), str), (old_settings_file(), from_old_settings)):
        try:
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                return read(f.read())
        except OSError:
            continue
    return ""


SETTING_NAMES = {"wrap": "wrap", "nu": "nu", "number": "nu", "rnu": "rnu", "relativenumber": "rnu", "list": "list",
                 "mouse": "mouse", "lsp": "lsp", "format": "format", "ts": "ts", "tabstop": "ts", "sw": "sw",
                 "shiftwidth": "sw"}
BY_EXTENSION = ("languages", "run", "servers", "formatters")
YES, NO = ("true", "yes", "on"), ("false", "no", "off")
YML_LINE = re.compile(r"""(\s*)("[^"]*"|'[^']*'|[^\s:#"'][^:]*?)\s*:(?:\s+(.*))?$""")


def yml_value(text):
    """A YAML value without its quotes and the remark after it. What a quote
    only starts ("C:\\My Tools\\x.exe" -f) is taken as it is written."""
    m = re.match(r"""(?:'((?:[^']|'')*)'|"((?:[^"\\]|\\.)*)")\s*(?:\s#.*)?$""", text)
    if m:
        return m.group(1).replace("''", "'") if m.group(1) is not None else re.sub(r'\\(["\\])', r"\1", m.group(2))
    return "" if text.startswith("#") else re.split(r"\s+#", text)[0].strip()


def yml_written(value):
    """A value as YAML takes it: in quotes when it has to be."""
    if re.match(r"""[\s"'{}\[\]&*!|>%@`#,?:-]""", value) or re.search(r":(\s|$)|\s#|\s$", value):
        return "'" + value.replace("'", "''") + "'"
    return value


def parse_settings(text):
    """What the settings say: (["wrap", "ts=2"] as :set takes them, {"run":
    {"dart": "dart"} ...} a dict for each of BY_EXTENSION, the first line that
    is wrong and why, or ""). The part of YAML they need: names and values, a
    name with lines under it, remarks, quotes."""
    options, by_ext, wrong, under = [], {name: {} for name in BY_EXTENSION}, [], None
    for n, raw in enumerate(text.split("\n"), 1):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#") or line in ("---", "..."):
            continue

        def bad(why):
            wrong.append("line %d, %s: %s" % (n, line.strip(), why))
        m = YML_LINE.match(line)
        if not m:
            bad("write it as  wrap: true  (a space after the colon)")
            continue
        name, value = m.group(2).strip("\"'"), yml_value(m.group(3) or "")
        if m.group(1) and under:
            ext = name.lstrip(".").lower()
            if not value:
                bad("nothing after the colon")
            elif under == "languages" and value.lower() not in LANGS:
                bad("no language %s (there are %s)" % (value, " ".join(sorted(LANGS))))
            elif under == "languages":
                by_ext[under][ext] = value.lower()
            else:
                by_ext[under][ext] = "off" if under != "run" and value.lower() in NO else value
            continue
        under = None
        if name in BY_EXTENSION:
            if value and value != "{}":
                bad("the extensions go on lines of their own under it:  dart: ...")
            under = name
        elif name not in SETTING_NAMES:
            if name.startswith("no") and name[2:] in SETTING_NAMES:
                bad("write it as  %s: false" % name[2:])
            elif m.group(1):
                bad("take the # off the line it belongs under")
            else:
                bad("not a setting (there are %s)" % " ".join(dict.fromkeys(list(SETTING_NAMES.values()) + list(BY_EXTENSION))))
        elif SETTING_NAMES[name] in ("ts", "sw"):
            if value.isdigit():
                options.append("%s=%s" % (SETTING_NAMES[name], value))
            else:
                bad("a number goes there")
        elif value.lower() in YES + NO:
            options.append(("" if value.lower() in YES else "no") + SETTING_NAMES[name])
        else:
            bad("true or false goes there")
    return options, by_ext, wrong[0] if wrong else ""


OLD_LINE = re.compile(r"(ext|run|lsp|fmt)\b(?!-)\s+\.?([\w+-]+)\s*=\s*(\S.*)$")


def from_old_settings(text):
    """An old settings.txt as settings.yml says it: SETTINGS_START with what
    was set there set."""
    lines = SETTINGS_START.split("\n")
    for line in (x.split("#")[0].strip() for x in text.split("\n")):
        m = OLD_LINE.match(line)
        if m:
            kind, ext, value = m.groups()
            at = lines.index(dict(ext="languages", run="run", lsp="servers", fmt="formatters")[kind] + ":")
            lines.insert(at + 1, "  %s: %s" % (ext.lower(), yml_written(value)))
            continue
        # "wrap      long lines wrapped at a word": what stood after a gap was
        # a remark, unless it was all settings (ve's own file was written so)
        first, *rest = re.split(r"\s{2,}|\t", line, maxsplit=1)
        words = first.split()
        if rest and all(re.match(r"(no)?(%s)(=\d+)?$" % "|".join(SETTING_NAMES), w) for w in rest[0].split()):
            words += rest[0].split()
        for word in words:
            if word == "set":
                continue
            name, _, value = word.partition("=")
            if name not in SETTING_NAMES and name[:2] == "no" and name[2:] in SETTING_NAMES:
                name, value = name[2:], "false"
            new = "%s: %s" % (SETTING_NAMES.get(name, name), value or "true")
            at = next((i for i, x in enumerate(lines) if re.match("#?%s:" % re.escape(new.split(":")[0]), x)), None)
            if at is None:
                lines.insert(lines.index(""), new)
            else:                                   # (its remark stays, where it stood)
                lines[at] = new.ljust(17) + " " + lines[at][lines[at].index("  #"):].strip()
    return "\n".join(lines)


def read_settings():
    """The settings kept for every file, as :set takes them: ["wrap", "ts=2"]."""
    return parse_settings(settings_text())[0]


def read_extensions():
    """What the settings say of extensions: ({"dart": "java"} their language,
    {"dart": "dart run"} what runs them, what is wrong with a line or "",
    {"dart": "dart language-server"} their server, {"sql": "sql-formatter"}
    their formatter)."""
    _, by, wrong = parse_settings(settings_text())
    return by["languages"], by["run"], wrong, by["servers"], by["formatters"]


def own_words(command):
    """A command of the settings as words; one that is a file's whole name
    is that file, spaces and all. ValueError: a quote is not closed."""
    return [command] if os.path.isfile(command) else unquoted(shlex.split(command, posix=not WINDOWS))


def ext_of(path):
    return os.path.splitext(path or "")[1][1:].lower()


def lang_of(path, first_line=""):
    """A file's language: what the settings say of its extension, else ve's own guess."""
    return read_extensions()[0].get(ext_of(path)) or detect_lang(path, first_line)


def load_text(path):
    """A file's lines and how it was written: (lines, eol, ends with a
    newline, a BOM). Bytes that are not UTF-8 come back as they were."""
    with open(path, "rb") as f:
        data = f.read()
    if b"\x00" in data[:8192]:
        raise ValueError("%s is not text (a binary file)" % os.path.basename(path))
    bom = data.startswith(b"\xef\xbb\xbf")
    text = data[3:].decode("utf-8", "surrogateescape") if bom else data.decode("utf-8", "surrogateescape")
    eol = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    final = text.endswith("\n")
    if final:
        text = text[:-1]
    return text.split("\n"), eol, final, bom


def save_text(path, lines, eol="\n", final=True, bom=False):
    """lines written to path whole or not at all: beside it first, then put
    in its place (its permissions kept; a link followed to its file)."""
    target = os.path.realpath(path)
    data = (eol.join(lines) + (eol if final else "")).encode("utf-8", "surrogateescape")
    if bom:
        data = b"\xef\xbb\xbf" + data
    folder = os.path.dirname(target) or "."
    fd, tmp = tempfile.mkstemp(prefix="." + os.path.basename(target) + ".", suffix=".ve", dir=folder)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(target):
            try:
                shutil.copymode(target, tmp)
            except OSError:
                pass
        try:
            os.replace(tmp, target)
        except PermissionError:
            if not WINDOWS:
                raise
            with open(target, "wb") as f:          # (Windows: open elsewhere, so in place)
                f.write(data)
            os.remove(tmp)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return len(data)


def copy_to_clipboard(text):
    """In the background: a copy never waits on the clipboard tool."""
    def run():
        for cmd, enc in ((["pbcopy"], "utf-8"), (["clip"], "utf-16"), (["wl-copy"], "utf-8"),
                         (["xclip", "-selection", "clipboard"], "utf-8")):
            if shutil.which(cmd[0]):
                try:
                    subprocess.run(cmd, input=text.encode(enc), timeout=5, check=False,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except (OSError, subprocess.SubprocessError):
                    pass
                return
    threading.Thread(target=run, daemon=True).start()


# ----------------------------------------------------- running things ---

FILE_WORD = r"(?<![^\s\"'=])%(?![^\s\"'])"         # % on its own: not %PATH%, not 50%


def git_bash():
    """Git's sh for Windows. The bash in System32 is another thing: it
    starts Linux, which does not know this file's name."""
    git = shutil.which("git")
    folder = os.path.dirname(git) if git else ""
    for _ in range(3):
        for name in ("bash.exe", "sh.exe"):
            path = os.path.join(folder, "bin", name)
            if folder and os.path.isfile(path):
                return path
        folder = os.path.dirname(folder)
    return None


def unquoted(words):
    """Words split the Windows way still have their quotes: off with them."""
    if not WINDOWS:
        return words
    return [w[1:-1] if len(w) > 1 and w[0] == w[-1] and w[0] in "\"'" else w for w in words]


THEN = "\n"             # between two commands, the second run if the first did well (no typed word is this)


def built(path, ending_):
    """Where a program made from this file goes: ve's own folder, not the project's."""
    folder = os.path.join(cache_dir(), "built", "%08x" % zlib.crc32(os.fsencode(path)))
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, os.path.splitext(os.path.basename(path))[0] + ending_)


def compiled(path, ext):
    """As runner(), for a language that is made into a program first."""
    if ext == ".kt":
        needs = ("kotlinc",), ("java",)
    else:
        needs = (("cc", "gcc", "clang") if ext == ".c" else ("c++", "g++", "clang++"),)
    tools = [next(filter(None, map(shutil.which, names)), None) for names in needs]
    if None in tools:
        return None, "it needs %s, which is not here" % " or ".join(needs[tools.index(None)])
    try:
        out = built(path, ".jar" if ext == ".kt" else ".exe" if WINDOWS else "")
    except OSError as exc:
        return None, "no place for the program: %s" % (exc.strerror or exc)
    if ext == ".kt":
        return [tools[0], path, "-include-runtime", "-d", out, THEN, tools[1], "-jar", out], ""
    return [tools[0], path, "-o", out] + ([] if WINDOWS else ["-lm"]) + [THEN, out], ""


def csharp_project(path):
    """The .csproj this file belongs to, or None."""
    folder = os.path.dirname(path)
    while True:
        try:
            found = sorted(x for x in os.listdir(folder) if x.lower().endswith(".csproj"))
        except OSError:
            found = []
        if found:
            return os.path.join(folder, found[0])
        if os.path.dirname(folder) == folder:
            return None
        folder = os.path.dirname(folder)


def runner(path, first_line=""):
    """(the command that runs this file, "") or (None, why not)."""
    own = read_extensions()[1].get(ext_of(path))
    if own:
        try:
            words = own_words(own)
        except ValueError:
            return None, "your settings: a quote is not closed: %s" % own
        found = shutil.which(words[0])
        if not found:
            return None, "your settings run it with %s, which is not here" % words[0]
        rest = [path if w == "%" else w for w in words[1:]]
        return [found] + rest + ([] if "%" in words[1:] else [path]), ""
    lang, ext = lang_of(path, first_line), os.path.splitext(path)[1].lower()
    if ext in (".ts", ".tsx", ".jsx"):
        ways = (["tsx"], ["bun"], ["deno", "run"]) + ((["node"],) if ext == ".ts" else ())
    elif lang == "rust":
        folder = os.path.dirname(path)
        while not os.path.isfile(os.path.join(folder, "Cargo.toml")):
            if os.path.dirname(folder) == folder:
                return None, "no Cargo.toml in the folders over it: :!command runs it your way"
            folder = os.path.dirname(folder)
        found = shutil.which("cargo")
        return ([found, "run"], "") if found else (None, "it needs cargo, which is not here")
    elif lang == "shell" and os.path.basename(path).lower() not in NAMES:
        if WINDOWS:
            found = git_bash()
            return ([found, path], "") if found else (None, "it needs Git for Windows (its bash), which is not here")
        ways = (["zsh"],) if ext == ".zsh" or "zsh" in first_line[:40] else (["bash"], ["sh"])
        if first_line.startswith("#!") and "bash" not in first_line and "zsh" not in first_line:
            ways = (["sh"],)
    elif lang == "powershell" and ext in (".ps1", ""):
        policy = ["-ExecutionPolicy", "Bypass"] if WINDOWS else []
        ways = (["pwsh", "-NoProfile"] + policy + ["-File"], ["powershell", "-NoProfile"] + policy + ["-File"])
    elif lang == "python":
        ways = (["python"], ["py", "-3"], ["python3"]) if WINDOWS else (["python3"], ["python"])
    elif lang == "javascript":
        ways = (["node"], ["bun"], ["deno", "run"])
    elif lang == "go":
        ways = (["go", "run"],)
    elif ext == ".java":
        ways = (["java"],)
    elif ext in (".c", ".cpp", ".cc", ".cxx", ".kt"):
        return compiled(path, ext)
    elif ext == ".kts":
        ways = (["kotlinc", "-script"],)
    elif ext == ".cs":
        found, project = shutil.which("dotnet"), csharp_project(path)
        if not found:
            return None, "it needs dotnet, which is not here"
        return [found, "run"] + (["--project", project] if project else [path]) + ["--"], ""
    elif lang == "php":
        ways = (["php"],)
    elif lang == "ruby":
        ways = (["ruby"],)
    elif lang == "lua":
        ways = (["lua"], ["luajit"])
    else:
        if ext:
            return None, "no way known to run it: put  %s: COMMAND  under run: in :settings, or use :!command" % ext[1:]
        return None, "no way known to run this file: :!command runs it your way"
    for way in ways:
        found = shutil.which(way[0])
        if found:
            return [found] + way[1:] + [path], ""
    return None, "it needs %s, which is not here" % " or ".join(way[0] for way in ways)


def tool_name(path):
    name = os.path.basename(path)
    return os.path.splitext(name)[0] if WINDOWS else name


def quoted(path):
    """A path as one word of the shell's."""
    if WINDOWS:
        return path if re.fullmatch(r"[\w:\\/.-]+", path) else "'" + path.replace("'", "''") + "'"
    return shlex.quote(path)


def shell_command(words):
    """A command line as a person types it, for the shell of this computer."""
    if WINDOWS:
        found = shutil.which("pwsh") or shutil.which("powershell") or "powershell"
        return [found, "-NoProfile", "-Command", words + "\nif ($LASTEXITCODE) { exit $LASTEXITCODE }"]
    return [os.environ.get("SHELL") or "/bin/sh", "-c", words]


# ---------------------------------------------------- language servers ---
#
# The programs that know a language (pyright, clangd, gopls ...):
# the ones Neovim and VS Code use, spoken to in the same protocol (LSP) over
# their stdin and stdout. All of the talking is on threads of its own; the
# editor looks at what came in between two keys, and never waits for it.

SERVERS = {
    "python": (["pyright-langserver", "--stdio"], ["basedpyright-langserver", "--stdio"], ["pylsp"]),
    "javascript": (["typescript-language-server", "--stdio"], ["tsc", "--lsp", "--stdio"]),
    "shell": (["bash-language-server", "start"],),
    "dockerfile": (["docker-langserver", "--stdio"],),
    "go": (["gopls"],),
    "rust": (["rust-analyzer"],),
    "java": (["jdtls"],),
    "kotlin": (["kotlin-lsp", "--stdio"], ["kotlin-language-server"]),
    "c": (["clangd"],),
    "csharp": (["csharp-ls"],),
    "php": (["intelephense", "--stdio"], ["phpactor", "language-server"]),
    "ruby": (["solargraph", "stdio"], ["ruby-lsp"]),
    "lua": (["lua-language-server"],),
    "html": (["vscode-html-language-server", "--stdio"],),
    "css": (["vscode-css-language-server", "--stdio"],),
    "json": (["vscode-json-language-server", "--stdio"],),
    "xml": (["lemminx"],),
    "yaml": (["yaml-language-server", "--stdio"],),
    "toml": (["taplo", "lsp", "stdio"],),
    "sql": (["sqls"],),
    "markdown": (["marksman", "server"],),
}
WEB_SERVERS = "npm install -g vscode-langservers-extracted"
SERVER_INSTALL = {
    "python": "npm install -g pyright", "javascript": "npm install -g typescript",
    "shell": "npm install -g bash-language-server", "dockerfile": "npm install -g dockerfile-language-server-nodejs",
    "go": "go install golang.org/x/tools/gopls@latest", "rust": "rustup component add rust-analyzer",
    "java": "jdtls, from Eclipse", "kotlin": "kotlin-lsp, from JetBrains", "c": "clangd, from LLVM",
    "csharp": "dotnet tool install -g csharp-ls", "php": "npm install -g intelephense",
    "ruby": "gem install solargraph", "lua": "lua-language-server, from LuaLS",
    "html": WEB_SERVERS, "css": WEB_SERVERS, "json": WEB_SERVERS, "xml": "lemminx, from Eclipse",
    "yaml": "npm install -g yaml-language-server", "toml": "cargo install taplo-cli --features lsp",
    "sql": "go install github.com/sqls-server/sqls@latest", "markdown": "marksman",
}
# Files whose server is not the one of the language that colours them ("": none).
SERVED_AS = {"dockerfile": "dockerfile", ".bashrc": "shell", ".profile": "shell", "gemfile": "ruby", "rakefile": "ruby",
             "zsh": "", "vue": "", "xml": "xml", "svg": "xml", "toml": "toml", "ini": "", "cfg": "", "conf": ""}
# What a server asks of its settings. No imports added by a suggestion:
# taking one here writes its word and nothing else.
SERVER_SETTINGS = {"python": {"analysis": {"autoImportCompletions": False, "diagnosticMode": "openFilesOnly"}},
                   "json": {"validate": {"enable": True}}, "css": {"validate": True}, "scss": {"validate": True},
                   "html": {"validate": {"styles": True, "scripts": True}}}
LANGUAGE_IDS = {"py": "python", "pyi": "python", "pyw": "python", "js": "javascript", "mjs": "javascript", "cjs": "javascript",
                "jsx": "javascriptreact", "ts": "typescript", "tsx": "typescriptreact", "sh": "shellscript",
                "bash": "shellscript", "rs": "rust", "rb": "ruby", "cs": "csharp", "kt": "kotlin", "h": "c", "cc": "cpp",
                "cxx": "cpp", "hpp": "cpp", "yml": "yaml", "md": "markdown", "ps1": "powershell",
                "kts": "kotlin", "zsh": "shellscript", "svg": "xml", "htm": "html", "rake": "ruby", "gemspec": "ruby"}
ROOT_MARKS = (".git", "pyproject.toml", "pyrightconfig.json", "setup.py", "setup.cfg", "requirements.txt", "package.json",
              "tsconfig.json", "jsconfig.json", "Cargo.toml", "go.mod", "composer.json", "pom.xml", "build.gradle")
SERVER_LINES = 20000                # a longer file is not given to a server
ITEM_KINDS = {2: "method", 3: "function", 4: "method", 5: "field", 6: "variable", 7: "class", 8: "interface", 9: "module",
              10: "property", 12: "value", 13: "enum", 14: "keyword", 20: "value", 21: "constant", 22: "struct", 25: "type"}


def on_path(name):
    """A program from the folders of PATH, or None. Not shutil.which: on
    Windows that looks in the folder you are in first, and a server starts
    by itself when a file is opened - it must not come from a download."""
    if os.path.isabs(name):
        return name if os.path.isfile(name) else None
    if os.path.dirname(name):
        return None
    exts = [""] if not WINDOWS or os.path.splitext(name)[1].lower() in (".exe", ".cmd", ".bat") else [".exe", ".cmd", ".bat"]
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        folder = folder.strip('"')
        if not os.path.isabs(folder):
            continue
        for ext in exts:
            path = os.path.join(folder, name + ext)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return None


def server_command(words):
    """The words made runnable, or None when it is not here. npm's .cmd files
    only start node on a script: that is started itself, as cmd in between
    would rename the terminal and outlive a server that is stopped."""
    found = on_path(words[0])
    if not found:
        return None
    if found.lower().endswith((".cmd", ".bat")):
        try:
            with open(found, encoding="utf-8", errors="replace") as f:
                m = re.search(r'"%_prog%"\s+"%dp0%\\([^"%]+)"', f.read(8192))
        except OSError:
            m = None
        node = on_path("node")
        script = os.path.normpath(os.path.join(os.path.dirname(found), m.group(1))) if m else ""
        if node and os.path.isfile(script):
            return [node, script] + words[1:]
    return [found] + words[1:]


def rust_analyzer_here():
    """rustup puts a rust-analyzer on PATH that only says it is not installed,
    till the real one is: that is not one to start."""
    found = on_path("rust-analyzer")
    if not found or not any(os.path.isfile(os.path.join(os.path.dirname(found), x)) for x in ("rustup", "rustup.exe")):
        return bool(found)
    chains = os.path.join(os.environ.get("RUSTUP_HOME") or os.path.expanduser("~/.rustup"), "toolchains")
    try:
        return any(os.path.isfile(os.path.join(chains, x, "bin", os.path.basename(found))) for x in os.listdir(chains))
    except OSError:
        return True                                 # (rustup keeps them elsewhere: let it try)


def served_as(path, lang):
    """The name in SERVERS for this file, or "" when none fits."""
    base, ext = os.path.basename(path).lower(), ext_of(path)
    if base in NAMES:
        return SERVED_AS.get(base, "")
    if ext in EXTS:
        return SERVED_AS.get(ext, EXTS[ext])
    if ext in read_extensions()[0] and lang not in ("python", "javascript"):
        return ""                                   # (.dart in the colours of Java is not Java)
    return lang


def language_id(path, lang):
    """What servers call this file's language."""
    base, ext = os.path.basename(path).lower(), ext_of(path)
    if base == "jsconfig.json" or re.fullmatch(r"tsconfig(\..+)?\.json", base):
        return "jsonc"                              # (remarks are fine in these)
    if base in NAMES or not ext:
        kind = served_as(path, lang) or lang
        return "shellscript" if kind == "shell" else kind
    return LANGUAGE_IDS.get(ext, ext)


# What puts a language's text in order: the text goes in, what comes out is
# the text (% is the file's name, for the settings it finds beside it).
PRETTIER = (["prettier", "--stdin-filepath", "%"],)
FORMATTERS = {
    "python": (["ruff", "format", "--stdin-filename", "%", "-"], ["black", "-q", "--stdin-filename", "%", "-"]),
    "javascript": PRETTIER, "html": PRETTIER, "css": PRETTIER, "json": PRETTIER, "yaml": PRETTIER, "markdown": PRETTIER,
    "vue": PRETTIER,
    "go": (["gofmt"],),
    "rust": (["rustfmt", "--edition", "2021", "--emit", "stdout"],),
    "c": (["clang-format", "--assume-filename", "%"],),
    "java": (["google-java-format", "-"], ["clang-format", "--assume-filename", "%"]),
    "kotlin": (["ktfmt", "-"],),
    "shell": (["shfmt", "--filename", "%"],),
    "lua": (["stylua", "--stdin-filepath", "%", "-"],),
    "toml": (["taplo", "fmt", "-"],),
}
FORMATTER_INSTALL = {"ruff": "pip install ruff", "prettier": "npm install -g prettier"}
FORMAT_SECONDS = 5                  # ve stands still for it: not longer


def formatter(path, lang):
    """(the command that puts this file in order, its name) or (None, why not)."""
    ext = ext_of(path)
    own = read_extensions()[4].get(ext)
    if own == "off":
        return None, "your settings turn it off for .%s files" % ext
    kind = served_as(path, lang) or ext
    if own:
        try:
            ways = (own_words(own),)
        except ValueError:
            return None, "your settings: a quote is not closed: %s" % own
    else:
        ways = FORMATTERS.get(kind, ())
    for words in ways:
        cmd = server_command(words)
        if cmd:
            return [path if w == "%" else w for w in cmd], tool_name(words[0])
    if ways:
        how = "" if own else FORMATTER_INSTALL.get(ways[0][0], "")
        return None, "%s is not on PATH" % " or ".join(w[0] for w in ways) + (how and ": " + how)
    return None, "no formatter for .%s files: put  %s: COMMAND  under formatters: in :settings" % (ext, ext) if ext else "no formatter for this file"


def formatted(cmd, lines, folder):
    """(the lines in order, whether a newline ends them, "") or (None, None, what went wrong)."""
    text = "\n".join(lines) + "\n"
    try:
        got = subprocess.run(cmd, input=text.encode("utf-8"), cwd=folder if os.path.isdir(folder) else None,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=FORMAT_SECONDS, check=False,
                             **({"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}))
        out = got.stdout.decode("utf-8").replace("\r\n", "\n")
    except subprocess.TimeoutExpired:
        return None, None, "it took over %d seconds" % FORMAT_SECONDS
    except UnicodeError:
        return None, None, "the text is not UTF-8"
    except OSError as exc:
        return None, None, exc.strerror or str(exc)
    if got.returncode or (not out.strip() and text.strip()):
        said = re.sub(r"\x1b\[[0-9;]*m", "", got.stderr.decode("utf-8", "replace")).split("\n")
        said = ["".join(ch for ch in x.replace(folder + os.sep, "") if ch.isprintable()).strip() for x in said]
        return None, None, next((x for x in said if x), "it gave nothing back" if not got.returncode else ending(got.returncode))
    ends = out.endswith("\n")
    return (out[:-1] if ends else out).split("\n"), ends, ""


def moved_to(old, new, r, c):
    """Where the cursor at (r, c) of the old lines is in the new ones."""
    a = 0
    while a < min(len(old), len(new)) and old[a] == new[a]:
        a += 1
    if r < a:
        return r, c
    b = 0
    while b < min(len(old), len(new)) - a and old[-1 - b] == new[-1 - b]:
        b += 1
    if r >= len(old) - b:
        return r + len(new) - len(old), c
    strip = lambda lines: ["".join(x.split()) for x in lines]       # noqa: E731
    row = min(r, len(new) - 1)
    for tag, i, i2, j, j2 in difflib.SequenceMatcher(None, strip(old[a:len(old) - b]), strip(new[a:len(new) - b])).get_opcodes():
        if i <= r - a < i2:
            row = min(a + j + (r - a - i if tag == "equal" else min(r - a - i, max(0, j2 - j - 1))), len(new) - 1)
            break
    # in the line: behind as many characters, spaces not counted
    before, col, line = len("".join(old[r][:c].split())), 0, new[row]
    while col < len(line) and (before or line[col].isspace()):
        before -= not line[col].isspace()
        col += 1
    return row, col


def find_tsserver(path):
    """TypeScript's tsserver.js, which typescript-language-server runs: the
    project's, the one installed for everything, or Neovim's (Mason's).
    TypeScript 7 has none: it is a server itself (tsc --lsp)."""
    inside = os.path.join("node_modules", "typescript", "lib", "tsserver.js")
    places, folder = [], os.path.dirname(path)
    while folder not in places:
        places.append(folder)
        folder = os.path.dirname(folder)
    tool = on_path("typescript-language-server")
    if tool:
        tool = os.path.realpath(tool)
        places += [os.path.dirname(tool), os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(tool))))]
    data = os.environ.get("LOCALAPPDATA") if WINDOWS else os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    if data:
        places.append(os.path.join(data, "nvim-data" if WINDOWS else "nvim", "mason", "packages", "typescript-language-server"))
    return next((p for p in (os.path.join(x, inside) for x in places) if os.path.isfile(p)), None)


def path_uri(path):
    path = path.replace("\\", "/") if WINDOWS else path
    quoted_ = urllib.parse.quote(path, safe="/:" if WINDOWS else "/", errors="surrogateescape")
    if path.startswith("//"):
        return "file:" + quoted_
    return "file://" + ("" if quoted_.startswith("/") else "/") + quoted_


def uri_path(uri):
    """The file a server means, or None when it is not one."""
    if not isinstance(uri, str) or not uri.startswith("file://"):
        return None
    host, _, rest = uri[7:].partition("/")
    path = "/" + urllib.parse.unquote(rest, errors="surrogateescape")
    if WINDOWS:
        path = "//" + host + path if host and host != "localhost" else path[1:] if re.match(r"/[A-Za-z]:", path) else path
        path = path[:1].upper() + path[1:] if path[1:2] == ":" else path        # (some write d: small)
    return os.path.normpath(path)


def same_name(path):
    return os.path.normcase(os.path.abspath(path)) if path else None


def to16(line, c):
    """Column c as servers count: a character outside the first 65536 is two."""
    return c + sum(1 for ch in line[:c] if ord(ch) > 0xFFFF)


def from16(line, n):
    for c, ch in enumerate(line):
        if n <= 0:
            return c
        n -= 2 if ord(ch) > 0xFFFF else 1
    return len(line)


def root_of(path):
    """The project a file is in: the nearest folder over it that looks like
    one, or None (then the server is told of this file alone)."""
    folder = os.path.dirname(path)
    while True:
        if any(os.path.exists(os.path.join(folder, mark)) for mark in ROOT_MARKS):
            return folder
        up = os.path.dirname(folder)
        if up == folder:
            return None
        folder = up


def plain_words(contents):
    """A server's explanation as lines of text, its Markdown marks gone."""
    parts = contents if isinstance(contents, list) else [contents]
    text = "\n\n".join(p if isinstance(p, str) else str(p.get("value") or "") for p in parts if isinstance(p, (str, dict)))
    out, code = [], False
    for line in text.replace("\r", "").split("\n"):
        if line.strip().startswith("```"):
            code = not code
            continue
        if not code:
            if re.fullmatch(r"\s*([-*_])\1{2,}\s*", line):
                line = ""
            line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)
            line = re.sub(r"\*\*([^*]+)\*\*|`([^`]+)`", lambda m: m.group(1) or m.group(2), line)
            line = re.sub(r"\\([\\`*_{}\[\]()#+.!<>-])", r"\1", line).replace("&nbsp;", " ")
        line = "".join(ch for ch in line.expandtabs(4) if ch.isprintable()).rstrip()
        if line or (out and out[-1]):
            out.append(line)
    while out and not out[-1]:
        out.pop()
    return out


class Server:
    """One server running, for one project."""

    def __init__(self, cmd, root, name, options=None):
        self.cmd, self.root, self.name = cmd, root, name
        self.proc, self.gone, self.ready, self.can = None, "", False, {}
        self.inbox, self.outbox = queue.Queue(), queue.Queue()
        self.ids, self.waiting, self.held = itertools.count(1), {}, []
        threading.Thread(target=self.work, daemon=True).start()
        uri = path_uri(root) if root else None
        self.send_request("initialize", {
            "processId": os.getpid(), "rootUri": uri, "rootPath": root, "clientInfo": {"name": "ve", "version": VERSION},
            "workspaceFolders": [{"uri": uri, "name": os.path.basename(root) or root}] if root else None,
            "initializationOptions": options or {},
            "capabilities": {
                "general": {"positionEncodings": ["utf-16"]},
                "workspace": {"configuration": True, "workspaceFolders": True},
                "textDocument": {
                    "synchronization": {"didSave": True}, "publishDiagnostics": {"relatedInformation": False},
                    "hover": {"contentFormat": ["plaintext", "markdown"]}, "definition": {"linkSupport": True},
                    "completion": {"contextSupport": True, "completionItem": {"snippetSupport": False}}}}}, self.started)

    # on its own threads: starting it, writing to it, reading from it

    def work(self):
        try:
            how = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {"start_new_session": True}
            self.proc = subprocess.Popen(self.cmd, cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, **how)
        except (OSError, ValueError) as exc:
            self.inbox.put({"ve": "could not start: %s" % (getattr(exc, "strerror", None) or exc)})
            return
        threading.Thread(target=self.read, daemon=True).start()
        while True:
            message = self.outbox.get()
            try:
                if message is None:
                    self.proc.stdin.close()
                    return
                data = json.dumps(message).encode("ascii")
                self.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
                self.proc.stdin.flush()
            except (OSError, ValueError):
                return                              # (it stopped: read() says so)

    def read(self):
        out = self.proc.stdout
        try:
            while True:
                size = None
                while True:
                    line = out.readline()
                    if not line:
                        raise EOFError
                    if not line.strip():
                        if size is None:
                            continue
                        break
                    name, _, value = line.partition(b":")
                    if name.strip().lower() == b"content-length":
                        size = int(value)
                data = out.read(size)
                if len(data) < size:
                    raise EOFError
                self.inbox.put(json.loads(data.decode("utf-8", "replace")))
        except (OSError, ValueError, EOFError):
            self.inbox.put({"ve": "stopped"})
        finally:
            out.close()

    # on the editor's

    def send_request(self, method, params, then):
        """then(result, what is wrong or "") when the answer comes."""
        n = next(self.ids)
        self.waiting[n] = then
        self.outbox.put({"jsonrpc": "2.0", "id": n, "method": method, "params": params})

    def request(self, method, params, then):
        if self.ready:
            self.send_request(method, params, then)
        else:
            self.held.append(lambda: self.send_request(method, params, then))

    def notify(self, method, params):
        send = lambda: self.outbox.put({"jsonrpc": "2.0", "method": method, "params": params})     # noqa: E731
        if self.ready:
            send()
        else:
            self.held.append(send)

    def started(self, result, wrong):
        if wrong:
            self.gone = wrong
            return
        self.can = (result or {}).get("capabilities") or {}
        self.outbox.put({"jsonrpc": "2.0", "method": "initialized", "params": {}})
        self.outbox.put({"jsonrpc": "2.0", "method": "workspace/didChangeConfiguration", "params": {"settings": SERVER_SETTINGS}})
        self.ready = True
        held, self.held = self.held, []
        for send in held:
            send()

    def poll(self, notified):
        """What came in since the last look; notified(method, params) gets
        what the server says by itself."""
        while True:
            try:
                m = self.inbox.get_nowait()
            except queue.Empty:
                return
            if not isinstance(m, dict):
                continue
            if "ve" in m:
                self.gone = self.gone or m["ve"]
                waiting, self.waiting = self.waiting, {}
                for then in waiting.values():
                    then(None, self.gone)
            elif "method" in m and "id" in m:
                self.asked(m)
            elif "method" in m:
                notified(m["method"], m.get("params") or {})
            else:
                then = self.waiting.pop(m.get("id"), None)
                if then:
                    wrong = m.get("error")
                    then(m.get("result"), str(wrong.get("message") or "it failed").split("\n")[0] if isinstance(wrong, dict) else "")

    def asked(self, m):
        """A question of the server's. It never changes a file: what would is refused."""
        method, params = m["method"], m.get("params") or {}
        answer = {"jsonrpc": "2.0", "id": m["id"]}
        if method == "workspace/configuration":
            answer["result"] = [self.setting(item.get("section")) for item in params.get("items") or []]
        elif method == "workspace/workspaceFolders":
            answer["result"] = [{"uri": path_uri(self.root), "name": os.path.basename(self.root)}] if self.root else None
        elif method in ("client/registerCapability", "client/unregisterCapability", "window/workDoneProgress/create",
                        "window/showMessageRequest"):
            answer["result"] = None
        else:
            answer["error"] = {"code": -32601, "message": "ve does not do " + method}
        self.outbox.put(answer)

    @staticmethod
    def setting(section):
        got = SERVER_SETTINGS
        for part in (section or "").split(".") if section else ():
            got = got.get(part) if isinstance(got, dict) else None
        return got

    def stop(self):
        if not self.gone:
            self.send_request("shutdown", None, lambda *_: None)
            self.outbox.put({"jsonrpc": "2.0", "method": "exit"})
        self.outbox.put(None)

    def wait(self, seconds):
        """Ended by itself in this time, or made to."""
        if self.proc:
            try:
                self.proc.wait(max(0.01, seconds))
            except subprocess.TimeoutExpired:
                self.proc.kill()


class Code:
    """The servers of the files open in this ve, and what they said."""

    def __init__(self):
        self.servers = {}               # (command, project) -> Server
        self.problems = {}              # file -> [(row, col, row, col, how bad 1-3, what)]
        self.at = None                  # what the file open now was like when last looked at
        self.server, self.why = None, ""
        self.uri, self.sent, self.version, self.saved = "", None, 0, None
        self.told, self.pulled = set(), None
        self.stay = None                # (command, project) for the next file: the one gd left from

    def choose(self, ed):
        """(the command of this file's server, its name) or (None, why there is none)."""
        if not ed.use_lsp:
            return None, "language servers are off here: :set lsp"
        if not ed.path:
            return None, "no name yet: :w NAME, then its language server starts"
        if len(ed.lines) > SERVER_LINES:
            return None, "over %d lines: too long for a language server" % SERVER_LINES
        ext = ext_of(ed.path)
        own = read_extensions()[3].get(ext)
        if own == "off":
            return None, "your settings turn it off for .%s files" % ext
        if own:
            try:
                words = own_words(own)
            except ValueError:
                return None, "your settings: a quote is not closed: %s" % own
            cmd = server_command(words)
            return (cmd, tool_name(words[0])) if cmd else (None, "your settings name %s, which is not on PATH" % words[0])
        kind = served_as(ed.path, ed.lang.name)
        for words in SERVERS.get(kind, ()):
            if words[0] == "typescript-language-server" and not find_tsserver(ed.path):
                continue
            if words[0] == "rust-analyzer" and not rust_analyzer_here():
                continue
            cmd = server_command(words)
            if cmd:
                return cmd, words[0].replace("-langserver", "")
        if kind in SERVERS:
            return None, "no language server for it here: " + SERVER_INSTALL[kind]
        return None, "no language server for .%s files: put  %s: COMMAND  under servers: in :settings" % (ext, ext) if ext else \
            "no language server for this file"

    def attach(self, ed):
        """The file open now given to its server; the one before taken back."""
        if self.server and not self.server.gone:
            self.server.notify("textDocument/didClose", {"textDocument": {"uri": self.uri}})
        self.server, self.sent = None, None
        cmd, self.why = self.choose(ed)
        if not cmd:
            return
        # A file gd went to (a library's, say) is asked about where it was
        # found: no second server for the library's own folder.
        root = self.stay[1] if self.stay and self.stay[0] == cmd else root_of(ed.path)
        self.stay = None
        key = (tuple(cmd), root)
        if key not in self.servers or self.servers[key].gone:
            options = {}
            if self.why == "typescript-language-server":
                options = {"preferences": {"includeCompletionsForModuleExports": False},
                           "tsserver": {"fallbackPath": find_tsserver(ed.path)}}
            self.servers[key] = Server(cmd, root, self.why, options)
        self.server = self.servers[key]
        self.uri, self.version, self.sent, self.saved = path_uri(ed.path), 1, ed.version, ed.saved_version
        self.server.notify("textDocument/didOpen", {"textDocument": {
            "uri": self.uri, "languageId": language_id(ed.path, ed.lang.name),
            "version": 1, "text": self.text(ed)}})

    @staticmethod
    def text(ed):
        text = "\n".join(ed.lines) + ("\n" if ed.final else "")
        return text.encode("utf-8", "replace").decode("utf-8")      # (bytes that were not UTF-8: a ? each)

    def sync(self, ed):
        """The server's copy made the same as the text here."""
        if self.server and self.sent != ed.version:
            self.sent, self.version = ed.version, self.version + 1
            self.server.notify("textDocument/didChange", {
                "textDocument": {"uri": self.uri, "version": self.version}, "contentChanges": [{"text": self.text(ed)}]})

    def tick(self, ed, now=None):
        """A look between two keys: the file, its changes, what came in."""
        at = (ed.path, ed.lang.name, ed.use_lsp)
        if at != self.at:
            self.at = at
            self.attach(ed)
        if self.server and (time.monotonic() if now is None else now) - ed.last_key_at > 0.15:
            self.sync(ed)
            if self.saved != ed.saved_version:
                self.saved = ed.saved_version
                self.server.notify("textDocument/didSave", {"textDocument": {"uri": self.uri}})
        server = self.server
        if server and server.ready and server.can.get("diagnosticProvider") and self.pulled != (self.uri, self.sent):
            self.pulled, uri = (self.uri, self.sent), self.uri      # (one that says its problems only when asked)
            server.request("textDocument/diagnostic", {"textDocument": {"uri": uri}}, lambda got, wrong: self.notified(
                "textDocument/publishDiagnostics", {"uri": uri, "diagnostics": got.get("items")})
                if isinstance(got, dict) and got.get("kind") == "full" else None)
        for server in list(self.servers.values()):
            server.poll(self.notified)
            if server.gone and server is self.server:
                self.server, self.why = None, "%s: %s" % (server.name, server.gone)
                self.problems.pop(same_name(ed.path), None)
                if server not in self.told:
                    self.told.add(server)
                    ed.say(self.why, "warn")

    def notified(self, method, params):
        if method != "textDocument/publishDiagnostics":
            return
        found = []
        for d in params.get("diagnostics") or []:
            try:
                a, b, bad = d["range"]["start"], d["range"]["end"], d.get("severity") or 1
                if bad <= 3:                        # (4: hints - unused names and the like)
                    found.append((a["line"], a["character"], b["line"], b["character"], bad, str(d.get("message") or "")))
            except (KeyError, TypeError):
                continue
        self.problems[same_name(uri_path(params.get("uri")))] = sorted(found)

    @property
    def busy(self):
        return bool(self.server and self.server.waiting)

    def ask(self, ed, method, more, then):
        """A question about the place the cursor is at."""
        self.sync(ed)
        params = {"textDocument": {"uri": self.uri}, "position": {"line": ed.r, "character": to16(ed.lines[ed.r], ed.c)}}
        params.update(more)
        self.server.request(method, params, then)

    def stop(self):
        for server in self.servers.values():
            server.stop()
        end = time.monotonic() + 0.4
        for server in self.servers.values():
            server.wait(end - time.monotonic())
        self.servers, self.server = {}, None


def menu_item(item, line, start):
    """A server's suggestion as (what it writes, its kind, its order, what
    typing is held against), or None for one that cannot be used here."""
    if not isinstance(item, dict) or not isinstance(item.get("label"), str):
        return None
    word, change = item.get("insertText") or item["label"], item.get("textEdit")
    if isinstance(change, dict):
        begin = (change.get("range") or change.get("insert") or {}).get("start") or {}
        if from16(line, begin.get("character", -1)) == start and begin:
            word = change.get("newText") or word
    word = word.strip()
    if not word or not word.isprintable() or item.get("insertTextFormat") == 2 or item.get("additionalTextEdits"):
        return None                                 # (several lines, a form to fill in, a change elsewhere too)
    return word, ITEM_KINDS.get(item.get("kind"), ""), str(item.get("sortText") or item["label"]), word


def detect_indent(lines):
    """The file's indentation: a tab, or so many spaces (4 when it cannot tell)."""
    tabs = spaces = 0
    steps = {}
    last = 0
    for line in lines[:5000]:
        if not line.strip():
            continue
        if line.startswith("\t"):
            tabs += 1
            continue
        width = len(line) - len(line.lstrip(" "))
        if width:
            spaces += 1
        step = abs(width - last)
        if step in (2, 3, 4, 8):
            steps[step] = steps.get(step, 0) + 1
        last = width
    if tabs > spaces:
        return "\t"
    if not steps:
        return "    "
    return " " * max(steps, key=lambda s: (steps[s], s == 4))


VERSIONS = itertools.count(1)
PROBLEM = {1: "error", 2: "warn", 3: "info"}


# --------------------------------------------------------------- editor ---

class Editor:
    """The editor without the terminal: keys in (key()), a screen out
    (render()). Everything it does is here, so the tests drive it as a
    person would."""

    def __init__(self, path=None, lines=None, rows=24, cols=80):
        self.path = os.path.abspath(path) if path else None
        self.eol, self.final, self.bom = "\n", True, False
        self.readonly, self.mtime = False, None
        self.lines = [""]
        message = None
        if lines is not None:
            self.lines = list(lines) or [""]
        elif self.path and os.path.exists(self.path):
            self.lines, self.eol, self.final, self.bom = load_text(self.path)
            self.mtime = os.path.getmtime(self.path)
            self.readonly = not os.access(self.path, os.W_OK)
        elif self.path:
            message = ("a new file: ctrl-s or :w makes it", "info")
        self.rows, self.cols = rows, cols
        self.r = self.c = self.want = 0
        self.top = self.left = 0
        self.mode = "normal"
        self.pending = []
        self.msg = message or ("", "")
        self.reg = ([""], False)
        self.undo_stack, self.redo_stack, self.in_change = [], [], False
        self.version = self.saved_version = 0
        self.search, self.hl_search = None, False
        self.line_text, self.line_at, self.line_kind = "", 0, ":"
        self.history = {":": [], "/": []}
        self.hist_at = None
        self.choosing = None                    # up and down on a : line (choose)
        self.completing = None
        self.anchor, self.last_visual = None, None
        self.last_find = None
        self.dot, self.recording, self.replaying = [], False, False
        self.search_origin = None
        self.lang = LANGS[lang_of(self.path, self.lines[0] if self.lines else "")]
        self.wrap = self.lang.name in PROSE
        self.number, self.relative, self.ts, self.list = True, False, 4, True
        self.mouse = True
        self.use_lsp = True
        self.format = None              # at each save: True, False, or None: where the settings name one (fmt)
        self.code = None                # the language servers (Code), when run() gives them
        self.jumps = []                 # where gd left from
        self.menu, self.menu_asked = None, None         # what can be written here
        self.popup = None               # what K said, till the next key
        self.indent = detect_indent(self.lines)
        self.hl_states, self.hl_valid = [None], 0
        self.quit = False
        self.to_run = None              # (command, how it is shown, its folder): for run() to do
        self.last_key_at = 0.0
        self.flash = None               # (range, until): what was copied, lit a moment
        self.help_top = None            # the ? screen's place, when it is open
        self.help_find, self.help_typing = "", False    # the words looked for there
        self.confirm = None             # the question waiting for y / n
        self.confirm_at = 0.0
        self.screen_map = []            # each text row: (line, first screen column of it, room left of it)
        self.gutter = 0
        self.dragged = False
        self.press_at = None
        self.auto_indented = None       # the line an enter or o indented, till something is typed on it
        self.adjusted = False           # an operator's range made whole lines by Vim's rules

    def load_settings(self):
        """The settings kept for every file, put to work on this one."""
        msg = self.msg
        for opt in read_settings():
            if opt.startswith(("sw=", "shiftwidth=")) and any(x[:1] in (" ", "\t") and x.strip() for x in self.lines[:5000]):
                continue                            # (the file has its own indentation)
            self.set_option(opt)
        wrong = read_extensions()[2]
        if wrong:
            msg = ("your settings: " + wrong, "error")
        self.msg = msg

    # ------------------------------------------- the language server's ---

    def problems(self):
        return self.code.problems.get(same_name(self.path), []) if self.code and self.path else []

    def problems_by_row(self):
        """{row: the worst problem that starts there}, and all of them."""
        rows = {}
        for p in self.problems():
            if p[0] not in rows or p[4] < rows[p[0]][4]:
                rows[p[0]] = p
        return rows

    def problem_text(self, p):
        first = p[5].strip().split("\n")[0]            # (K shows it all)
        return " ".join("".join(ch if ch.isprintable() else " " for ch in first).split())

    def next_problem(self, way, count=1):
        found = [p for p in self.problems() if p[0] < len(self.lines)]
        if not found:
            why = self.server_missing()
            self.say(why or "no problems found", "warn" if why else "info")
            return
        spots = [(p[0], from16(self.lines[p[0]], p[1])) for p in found]
        here = (self.r, self.c)
        if way > 0:
            i = next((i for i, s in enumerate(spots) if s > here), 0)
        else:
            i = next((i for i in range(len(spots) - 1, -1, -1) if spots[i] < here), len(spots) - 1)
        i = (i + way * (count - 1)) % len(spots)
        self.r, self.c = spots[i]
        self.clamp()
        self.set_want()
        self.say("%d of %d · %s" % (i + 1, len(found), self.problem_text(found[i])), PROBLEM[found[i][4]])

    def server_missing(self):
        """Why no server helps with this file, or ""."""
        if not self.code:
            return "no language server here"
        return "" if self.code.server else self.code.why or "no language server for this file"

    def ask_server(self, method, able, then, more=None):
        """A question about the cursor's place; then(answer), unless you went
        on to something else before it came."""
        why = self.server_missing()
        if why:
            self.say(why, "warn")
            return
        server = self.code.server
        if server.ready and not server.can.get(able):
            self.say("%s cannot do that" % server.name, "warn")
            return
        where = (self.path, self.r, self.c, self.version, self.mode)

        def answer(got, wrong):
            if where != (self.path, self.r, self.c, self.version, self.mode):
                return
            self.msg = ("", "")
            if wrong:
                self.say("%s: %s" % (server.name, wrong), "error")
            else:
                then(got)
        self.say("asking %s ..." % server.name if server.ready else "%s is starting ..." % server.name)
        self.code.ask(self, method, more or {}, answer)

    def explain(self):
        """K: the problems on this line and what the name under the cursor is."""
        lines = []
        for p in self.problems():
            if p[0] == self.r:
                lines += [(PROBLEM[p[4]], x) for x in plain_words(p[5].replace("`", "'")) if x]

        def show(got):
            words = plain_words(got.get("contents")) if isinstance(got, dict) else []
            both = lines + ([("", "")] if lines and words else []) + [("", x) for x in words]
            if both:
                self.popup = both
            else:
                self.say("nothing known about this", "warn")
        if lines and self.server_missing():
            self.popup = lines
            return
        self.ask_server("textDocument/hover", "hoverProvider", show)

    def go_definition(self):
        def found(got):
            got = [x for x in (got if isinstance(got, list) else [got]) if isinstance(x, dict)]
            for place in got:
                path = uri_path(place.get("targetUri") or place.get("uri"))
                start = ((place.get("targetSelectionRange") or place.get("range")) or {}).get("start")
                if path and isinstance(start, dict):
                    break
            else:
                self.say("not found where this is defined", "warn")
                return
            back = (self.path, self.r, self.c)
            if self.go_to(path, start.get("line", 0), start.get("character", 0), True):
                if (self.path, self.r, self.c) == back:
                    self.say("it is defined here")
                    return
                self.jumps.append(back)
                self.say(("%s · " % self.display_name() if self.path != back[0] else "") + "ctrl-o goes back")
        self.ask_server("textDocument/definition", "definitionProvider", found)

    def go_to(self, path, r, c, counted16=False):
        """The cursor to a place, in this file or another; False when it cannot."""
        if same_name(path) != same_name(self.path):
            if not os.path.isfile(path):
                self.say("it is in %s, which is not a file here" % path, "warn")
                return False
            if self.code and self.code.server:
                self.code.stay = (self.code.server.cmd, self.code.server.root)
            self.edit(path, False)
            if same_name(path) != same_name(self.path):
                return False                        # (edit said why)
        self.r = max(0, min(r, len(self.lines) - 1))
        self.c = from16(self.lines[self.r], c) if counted16 else c
        self.clamp()
        self.set_want()
        if not self.top <= self.r < self.top + self.text_rows() - 1:
            self.top = max(0, self.r - self.text_rows() // 2)
        self.keep_in_view()
        return True

    def go_back(self):
        if not self.jumps:
            self.say("nowhere to go back to: gd goes, ctrl-o comes back", "warn")
            return
        if self.go_to(*self.jumps[-1]):
            self.jumps.pop()

    # what can be written here, as you type

    def word_start(self):
        line, c = self.lines[self.r], self.c
        while c > 0 and (line[c - 1].isalnum() or line[c - 1] in "_$"):
            c -= 1
        return c

    def after_typing(self, k):
        """A key was typed: the suggestions asked for, narrowed or put away."""
        if self.mode != "insert" or not self.code or not self.code.server or self.replaying:
            self.menu = None
            return
        server, start = self.code.server, self.word_start()
        typed = self.lines[self.r][start:self.c]
        calls = (server.can.get("completionProvider") or {}).get("triggerCharacters") or []
        if k == "ctrl-n":
            self.ask_menu(start, None)
        elif is_char(k) and (k.isalnum() or k in "_$"):
            m = self.menu
            if m and (m["row"], m["start"]) == (self.r, start) and not m["part"]:
                self.narrow_menu(typed)
            elif len(typed) >= 2 and not typed[0].isdigit():
                self.ask_menu(start, None)
        elif is_char(k) and k in calls and k not in " \t":
            self.menu = None
            self.ask_menu(start, k)
        elif k == "backspace" and self.menu and typed and self.menu["start"] == start and self.menu["row"] == self.r:
            self.narrow_menu(typed)
        else:
            self.menu = None

    def ask_menu(self, start, call):
        if self.code.server.ready and not self.code.server.can.get("completionProvider"):
            return
        self.menu_asked = mine = object()
        where = (self.path, self.r, start)

        def answer(got, wrong):
            if wrong or self.menu_asked is not mine or self.mode != "insert" or \
                    where != (self.path, self.r, self.word_start()) or (self.menu and self.menu["pick"] >= 0):
                return
            part = isinstance(got, dict) and bool(got.get("isIncomplete"))
            items = got.get("items") if isinstance(got, dict) else got
            self.menu = {"row": self.r, "start": start, "part": part, "pick": -1, "typed": "", "shown": [],
                         "items": [x for x in (menu_item(i, self.lines[self.r], start) for i in items or []) if x]}
            self.narrow_menu(self.lines[self.r][start:self.c])
        self.code.ask(self, "textDocument/completion",
                      {"context": {"triggerKind": 2, "triggerCharacter": call} if call else {"triggerKind": 1}}, answer)

    def narrow_menu(self, typed):
        m, low = self.menu, typed.lower()
        shown = [i for i in m["items"] if i[3].lower().startswith(low)]
        shown.sort(key=lambda i: (not i[3].startswith(typed), i[2]))
        if not shown or (len(shown) == 1 and shown[0][0] == typed):
            self.menu = None
            return
        m["shown"], m["typed"], m["pick"] = shown, typed, -1

    def menu_key(self, k):
        """A key for the suggestions; False when it is not one of theirs."""
        m = self.menu
        step = {"tab": 1, "down": 1, "ctrl-n": 1, "shift-tab": -1, "up": -1, "ctrl-p": -1}.get(k) if not isinstance(k, tuple) else None
        if step:
            m["pick"] = (m["pick"] + 1 + step) % (len(m["shown"]) + 1) - 1
            new = m["shown"][m["pick"]][0] if m["pick"] >= 0 else m["typed"]
            line = self.lines[self.r]
            old = line[m["start"]:self.c]
            self.lines[self.r] = line[:m["start"]] + new + line[self.c:]
            self.c = m["start"] + len(new)
            self.changed(self.r)
            self.auto_indented = None
            if self.recording:                      # (for . : what it wrote, not the keys of the list)
                self.dot[-1:] = ["backspace"] * len(old) + list(new)
            return True
        if k == "enter" and m["pick"] >= 0:
            self.menu = None
            if self.recording:
                self.dot.pop()
            return True
        return False

    def menu_box(self, width, room):
        """The suggestions as rows of one width, the picked one lit."""
        m = self.menu
        top = max(0, min(m["pick"] - room + 1, len(m["shown"]) - room)) if m["pick"] >= room else 0
        rows = m["shown"][top:top + room]
        ww = min(max(cells(i[0]) for i in rows), max(10, width - 16))
        kw = max(cells(i[1]) for i in rows)
        out = []
        for n, (word, kind, _, _) in enumerate(rows):
            word = fit(word, ww)
            style = UI["PICKED"] if top + n == m["pick"] else UI["panel-word"]
            out.append(sgr(style) + " " + word + " " * (ww - cells(word) + 2) +
                       ("" if top + n == m["pick"] else sgr(UI["panel-title"])) + kind.rjust(kw) + " " + OFF)
        return out, ww + kw + 4

    def popup_rows(self, width, room):
        rows = []
        for kind, text in self.popup:
            ind = len(text) - len(text.lstrip(" "))
            for x in textwrap.wrap(text, width - 4, subsequent_indent=" " * min(ind + 2, 20), drop_whitespace=True) or [""]:
                rows.append((kind, x))
        if len(rows) > room:
            rows = rows[:room - 1] + [("", "...")]
        bg = UI["panel"]
        return [sgr(bg) + "  " + sgr(UI[kind], bg) + x + sgr(bg) + " " * max(0, width - 2 - cells(x)) + OFF if kind else
                sgr(UI["panel-word"]) + "  " + x + " " * max(0, width - 2 - cells(x)) + OFF for kind, x in rows]

    # ------------------------------------------------------- the text ---

    def changed(self, row=0):
        self.version = next(VERSIONS)
        self.hl_valid = min(self.hl_valid, max(0, row))
        self.hl_states = self.hl_states[:self.hl_valid + 1]

    def begin(self):
        """Start of a change: the text as it was, for u."""
        if not self.in_change:
            self.undo_stack.append((list(self.lines), (self.r, self.c), self.version))
            del self.undo_stack[:-1000]
            self.redo_stack.clear()
            self.in_change = True

    def end(self):
        if self.in_change:
            self.in_change = False
            if self.undo_stack and self.undo_stack[-1][0] == self.lines:
                self.version = self.undo_stack.pop()[2]       # (nothing changed after all)

    @property
    def modified(self):
        return self.version != self.saved_version

    def undo(self, redo=False):
        self.end()
        src, dst = (self.redo_stack, self.undo_stack) if redo else (self.undo_stack, self.redo_stack)
        if not src:
            self.say("nothing to redo" if redo else "nothing to undo", "warn")
            return
        lines, pos, version = src.pop()
        dst.append((self.lines, (self.r, self.c), self.version))
        first = next((i for i, (a, b) in enumerate(zip(lines, self.lines)) if a != b), min(len(lines), len(self.lines)))
        self.lines, self.version = lines, version
        self.hl_valid = min(self.hl_valid, first)
        self.hl_states = self.hl_states[:self.hl_valid + 1]
        self.r, self.c = min(pos[0], len(lines) - 1), pos[1]
        if first < len(lines) and not redo:
            self.r = min(first, len(lines) - 1) if abs(first - self.r) > self.text_rows() else self.r
        self.clamp()
        self.say(("redone" if redo else "undone") + (" · back as saved" if not self.modified else ""), "info")

    def clamp(self, insert=False):
        self.r = max(0, min(self.r, len(self.lines) - 1))
        top = len(self.lines[self.r]) - (0 if insert or self.mode == "insert" else 1)
        self.c = max(0, min(self.c, max(0, top)))

    def first_nb(self, r):
        line = self.lines[r]
        return len(line) - len(line.lstrip(" \t")) if line.strip() else max(0, len(line) - 1) if line else 0

    def indent_of(self, r):
        line = self.lines[r]
        return line[:len(line) - len(line.lstrip(" \t"))]

    def set_want(self):
        self.want = dcols(self.lines[self.r], self.ts)[self.c]

    def col_for_want(self, r):
        c = col_at(self.lines[r], self.want, self.ts)
        return min(c, max(0, len(self.lines[r]) - (0 if self.mode == "insert" else 1)))

    def insert_text(self, r, c, text):
        """text put in at (r, c); where its end is."""
        parts = text.split("\n")
        line = self.lines[r]
        if len(parts) == 1:
            self.lines[r] = line[:c] + text + line[c:]
            end = (r, c + len(text))
        else:
            self.lines[r:r + 1] = [line[:c] + parts[0]] + parts[1:-1] + [parts[-1] + line[c:]]
            end = (r + len(parts) - 1, len(parts[-1]))
        self.changed(r)
        return end

    def text_of(self, r1, c1, r2, c2):
        """The text from (r1, c1) up to (r2, c2), lines in a list."""
        if r1 == r2:
            return [self.lines[r1][c1:c2]]
        return [self.lines[r1][c1:]] + self.lines[r1 + 1:r2] + [self.lines[r2][:c2]]

    def delete(self, r1, c1, r2, c2):
        self.lines[r1:r2 + 1] = [self.lines[r1][:c1] + self.lines[r2][c2:]]
        self.changed(r1)

    def say(self, text, kind="info"):
        self.msg = (text, kind)

    def keep(self, text, linewise, flash=None):
        """What was copied or deleted: for p, and the system clipboard."""
        self.reg = (list(text), linewise)
        copy_to_clipboard("\n".join(text) + ("\n" if linewise else ""))
        if flash:
            self.flash = (flash, time.monotonic() + 0.25)

    # ------------------------------------------------------- moving ---

    def char(self, r, c):
        line = self.lines[r]
        return line[c] if c < len(line) else "\n"

    def nxt(self, r, c):
        """The next place, going over line ends (a line's end is a place,
        but for the last line's); None at the end."""
        n = len(self.lines[r])
        if c < n:
            if c + 1 < n or r < len(self.lines) - 1:
                return r, c + 1
            return None
        return (r + 1, 0) if r < len(self.lines) - 1 else None

    def prv(self, r, c):
        if c > 0:
            return r, c - 1
        return (r - 1, len(self.lines[r - 1])) if r > 0 else None

    def kind(self, r, c, big):
        ch = self.char(r, c)
        if ch == "\n" or ch.isspace():
            return 0
        return 1 if big or ch.isalnum() or ch == "_" else 2

    def inc(self, r, c):
        """One place on, as Vim's inc(): onto a line's end (2), the next
        line (1), within the line (0); -1 at the end of the text."""
        n = len(self.lines[r])
        if c < n:
            return (r, c + 1), (2 if c + 1 == n else 0)
        if r + 1 < len(self.lines):
            return (r + 1, 0), 1
        return (r, c), -1

    def fwd_word(self, r, c, big, eol=False, last=True):
        """One word on, as Vim's fwd_word (eol: an operator's last word
        stops at its line's end); None when it started at the end."""
        sclass = self.kind(r, c, big)
        on_last = r == len(self.lines) - 1
        (r, c), i = self.inc(r, c)
        if i == -1 or (i >= 1 and on_last):
            return None
        if i >= 1 and eol and last:
            return r, c
        if sclass:
            while self.kind(r, c, big) == sclass:
                (r, c), i = self.inc(r, c)
                if i == -1 or (i >= 1 and eol and last):
                    return r, c
        while self.kind(r, c, big) == 0:
            if c == 0 and not self.lines[r]:
                break                                   # (an empty line is a word)
            (r, c), i = self.inc(r, c)
            if i == -1 or (i >= 1 and eol and last):
                return r, c
        return r, c

    def next_word(self, r, c, big):
        got = self.fwd_word(r, c, big)
        return got if got else (r, c)

    def end_word(self, r, c, big, stop=False):
        """To the end of the word, as Vim's end_word (stop: one already at
        a word's end stays, for cw)."""
        sclass = self.kind(r, c, big)
        p, i = self.inc(r, c)
        if i == -1:
            return r, c
        if self.kind(*p, big) == sclass and sclass:
            pass
        elif stop and sclass:
            return r, c
        else:
            while self.kind(*p, big) == 0:
                p, i = self.inc(*p)
                if i == -1:
                    return self.prv(*p) or p
        k = self.kind(*p, big)
        while True:
            q, i = self.inc(*p)
            if i == -1 or self.kind(*q, big) != k:
                return p
            p = q

    def back_word(self, r, c, big):
        p = self.prv(r, c)
        if p is None:
            return r, c
        while self.kind(*p, big) == 0:
            if not self.lines[p[0]] and p[0] != r:
                return p
            q = self.prv(*p)
            if q is None:
                return p
            p = q
        k = self.kind(*p, big)
        while True:
            q = self.prv(*p)
            if q is None or self.kind(*q, big) != k:
                return p
            p = q

    def back_end(self, r, c, big):
        """Back to the end of a word, as Vim's bckend_word: an empty line is one."""
        sclass = self.kind(r, c, big)
        p = self.prv(r, c)
        if p is None:
            return r, c
        if sclass:
            while self.kind(*p, big) == sclass:
                q = self.prv(*p)
                if q is None:
                    return p
                p = q
        while self.kind(*p, big) == 0:
            if p[1] == 0 and not self.lines[p[0]]:
                break
            q = self.prv(*p)
            if q is None:
                return p
            p = q
        return p

    def blank(self, r):
        return not self.lines[r].strip()

    def para(self, r, step):
        """The next empty line (Vim's paragraph edge: a line of only spaces
        is not one), or the first or last line; None when there is no more."""
        last = len(self.lines) - 1
        did_skip, first = False, True
        while True:
            if self.lines[r]:
                did_skip = True
            if not first and did_skip and not self.lines[r]:
                return r
            first = False
            if not 0 <= r + step <= last:
                return r
            r += step

    def match_bracket(self, r, c, limit=5000):
        """The bracket matching the one at (r, c), or None."""
        line = self.lines[r]
        if c >= len(line) or line[c] not in "()[]{}":
            return None
        ch = line[c]
        other, step = PAIRS[ch], (1 if ch in OPENERS else -1)
        depth, rr, cc = 0, r, c
        for _ in range(limit):
            text = self.lines[rr]
            while 0 <= cc < len(text):
                x = text[cc]
                if x == ch:
                    depth += 1
                elif x == other:
                    depth -= 1
                    if depth == 0:
                        return rr, cc
                cc += step
            rr += step
            if not 0 <= rr < len(self.lines):
                return None
            cc = 0 if step > 0 else len(self.lines[rr]) - 1
        return None

    def find_char(self, name, ch, count, again=False):
        line, pos = self.lines[self.r], self.c
        for _ in range(count):
            if name in ("f", "t"):
                j = line.find(ch, pos + (2 if name == "t" and again else 1))
                if j < 0:
                    return None
                pos = j - 1 if name == "t" else j
            else:
                j = line.rfind(ch, 0, max(0, pos - (1 if name == "T" and again else 0)))
                if j < 0:
                    return None
                pos = j + 1 if name == "T" else j
        return pos

    def motion(self, name, arg, count, op=None):
        """Where a motion goes from the cursor: (row, column, kind) - kind
        "excl", "incl" or "line" - or None when it cannot."""
        r, c, last = self.r, self.c, len(self.lines) - 1
        n = count or 1
        if name in ("h", "left", "backspace"):
            return (r, c - n, "excl") if c > 0 or name == "backspace" and r == 0 else \
                (self.prv(r, c)[0], max(0, len(self.lines[r - 1]) - 1), "excl") if name == "backspace" and r else None
        if name in ("l", "right", "space"):
            top = len(self.lines[r]) if op else max(0, len(self.lines[r]) - 1)
            return (r, min(top, c + n), "excl") if c < top else None
        if name in ("j", "down", "ctrl-n", "k", "up", "ctrl-p"):
            step = n if name in ("j", "down", "ctrl-n") else -n
            nr = max(0, min(last, r + step))
            if nr == r:
                return None
            return nr, self.col_for_want(nr), "line"
        if name in ("enter", "+", "-"):
            nr = max(0, min(last, r + (n if name != "-" else -n)))
            return (nr, self.first_nb(nr), "line") if nr != r else None
        if name == "_":
            nr = min(last, r + n - 1)
            return nr, self.first_nb(nr), "line"
        if name in ("0", "home"):
            return r, 0, "excl"
        if name == "^":
            return r, self.first_nb(r), "excl"
        if name in ("$", "end"):
            nr = min(last, r + n - 1)
            return nr, max(0, len(self.lines[nr]) - 1), "incl"
        if name == "g_":
            nr = min(last, r + n - 1)
            return nr, max(0, len(self.lines[nr].rstrip()) - 1), "incl"
        if name == "G":
            nr = min(last, (count - 1) if count else last)
            return nr, self.col_for_want(nr), "line"           # (the column kept, as Neovim does)
        if name == "gg":
            nr = min(last, (count - 1) if count else 0)
            return nr, self.col_for_want(nr), "line"
        if name in ("w", "W", "ctrl-right"):
            p = (r, c)
            for k in range(n):
                got = self.fwd_word(p[0], p[1], name == "W", eol=bool(op), last=k == n - 1)
                if got is None:
                    p = (last, len(self.lines[last])) if op else p
                    break
                p = got
            if not op and (p[0], min(p[1], max(0, len(self.lines[p[0]]) - 1))) == (r, c):
                return None
            return p[0], p[1], "excl"
        if name in ("e", "E", "ce", "cE"):
            p = (r, c)
            for k in range(n):
                p = self.end_word(p[0], p[1], name[-1] == "E", stop=name[0] == "c" and k == 0)
            return p[0], p[1], "incl"
        if name in ("b", "B", "ctrl-left"):
            p = (r, c)
            for _ in range(n):
                p = self.back_word(p[0], p[1], name == "B")
            return (p[0], p[1], "excl") if p != (r, c) else None
        if name in ("ge", "gE"):
            p = (r, c)
            for _ in range(n):
                p = self.back_end(p[0], p[1], name == "gE")
            return (p[0], min(p[1], max(0, len(self.lines[p[0]]) - 1)), "incl")
        if name in ("}", "{"):
            step, i = (1 if name == "}" else -1), r
            for _ in range(n):
                i = self.para(i, step)
            if i == r:
                return None
            if name == "}" and i == last and self.lines[last]:
                return last, len(self.lines[last]) - 1, "incl"   # (the end of the text: its last character)
            return i, 0, "excl"
        if name == "%":
            if count:
                nr = min(last, (count * len(self.lines) + 99) // 100 - 1)
                return nr, self.first_nb(nr), "line"
            line = self.lines[r]
            j = next((j for j in range(c, len(line)) if line[j] in "()[]{}"), None)
            if j is None:
                return None
            got = self.match_bracket(r, j)
            return (got[0], got[1], "incl") if got else None
        if name in CHAR_MOTIONS or name in (";", ","):
            if name in (";", ","):
                if not self.last_find:
                    return None
                f, ch = self.last_find
                if name == ",":
                    f = {"f": "F", "F": "f", "t": "T", "T": "t"}[f]
                again = True
            else:
                f, ch, again = name, arg, False
                self.last_find = (name, arg)
            pos = self.find_char(f, ch, n, again)
            if pos is None:
                return None
            return r, pos, ("incl" if f in ("f", "t") else "excl")
        if name in ("H", "M", "L"):
            shown = sorted({row for row, _, _ in self.screen_map if row is not None}) or [r]
            nr = shown[0] if name == "H" else shown[-1] if name == "L" else shown[len(shown) // 2]
            if name == "H" and count:
                nr = shown[min(len(shown) - 1, count - 1)]
            return nr, self.col_for_want(nr), "line"
        if name in ("n", "N"):
            got = self.find_next(back=(name == "N"), count=n)
            return (got[0], got[1], "excl") if got else None
        return None

    def text_object(self, which, ch, count=1):
        """A text object around the cursor: (r1, c1, r2, c2, linewise), the
        end not in it; None when there is none here."""
        r, c, line = self.r, self.c, self.lines[self.r]
        inner = which == "i"
        if ch in ("w", "W"):
            if not line:
                return r, 0, r, 0, False
            big = ch == "W"
            k = self.kind(r, min(c, len(line) - 1), big)
            s = e = min(c, len(line) - 1)
            while s > 0 and self.kind(r, s - 1, big) == k:
                s -= 1
            while e < len(line) and self.kind(r, e, big) == k:
                e += 1
            if not inner and k == 0 and e < len(line):
                k2 = self.kind(r, e, big)
                while e < len(line) and self.kind(r, e, big) == k2:
                    e += 1
            elif not inner:
                if e < len(line) and line[e].isspace():
                    while e < len(line) and line[e].isspace():
                        e += 1
                else:
                    while s > 0 and line[s - 1].isspace():
                        s -= 1
            return r, s, r, e, False
        if ch in "\"'`":
            spots = [i for i, x in enumerate(line) if x == ch and (i == 0 or line[i - 1] != "\\")]
            pairs = list(zip(spots[::2], spots[1::2]))
            pair = next((p for p in pairs if p[0] <= c <= p[1]), None) or next((p for p in pairs if p[0] > c), None)
            if not pair:
                return None
            s, e = pair
            if inner:
                return r, s + 1, r, e, False
            e += 1
            if e < len(line) and line[e] in " \t":
                while e < len(line) and line[e] in " \t":
                    e += 1
            else:
                while s > 0 and line[s - 1] in " \t":
                    s -= 1
            return r, s, r, e, False
        if ch in "()b[]{}B<>":
            opener = {"(": "(", ")": "(", "b": "(", "[": "[", "]": "[", "{": "{", "}": "{", "B": "{",
                      "<": "<", ">": "<"}[ch]
            closer = PAIRS[opener]
            # back to the opener this is inside (or on)
            depth, rr, cc, start = 0, r, c, None
            if c < len(line) and line[c] == closer:
                cc -= 1
                depth = 0
            for _ in range(20000):
                text = self.lines[rr]
                if cc >= len(text):
                    cc = len(text) - 1
                while cc >= 0:
                    x = text[cc]
                    if x == closer and (rr, cc) != (r, c):
                        depth += 1
                    elif x == opener:
                        if depth == 0:
                            start = (rr, cc)
                            break
                        depth -= 1
                    cc -= 1
                if start or rr == 0:
                    break
                rr -= 1
                cc = len(self.lines[rr]) - 1
            if not start:
                j = line.find(opener, c)
                if j < 0:
                    return None
                start = (r, j)
            # on to its closer
            depth, rr, cc, end = 0, start[0], start[1] + 1, None
            for _ in range(20000):
                text = self.lines[rr]
                while cc < len(text):
                    x = text[cc]
                    if x == opener:
                        depth += 1
                    elif x == closer:
                        if depth == 0:
                            end = (rr, cc)
                            break
                        depth -= 1
                    cc += 1
                if end or rr == len(self.lines) - 1:
                    break
                rr += 1
                cc = 0
            if not end:
                return None
            (sr, sc), (er, ec) = start, end
            if not inner:
                return sr, sc, er, ec + 1, False
            if sc == len(self.lines[sr]) - 1 and not self.lines[er][:ec].strip() and er > sr + 1:
                return sr + 1, 0, er - 1, 0, True          # (the block on lines of its own: those lines)
            if sc == len(self.lines[sr]) - 1 and er > sr:
                return sr + 1, 0, er, ec, False
            return sr, sc + 1, er, ec, False
        if ch == "p":
            blank = self.blank(r)
            s = e = r
            while s > 0 and self.blank(s - 1) == blank:
                s -= 1
            while e < len(self.lines) - 1 and self.blank(e + 1) == blank:
                e += 1
            if not inner:
                while e < len(self.lines) - 1 and self.blank(e + 1):
                    e += 1
            return s, 0, e, 0, True
        return None

    # ---------------------------------------------------- operators ---

    def range_of(self, act):
        """The range an operator works on: (r1, c1, r2, c2, linewise), the end not in it."""
        op, count = act["op"], act.get("count")
        if act.get("line"):
            n = count or 1
            r2 = min(len(self.lines) - 1, self.r + n - 1)
            return self.r, 0, r2, 0, True
        if "obj" in act:
            return self.text_object(act["obj"][0], act["obj"][1], count or 1)
        name, arg = act["motion"]
        if op == "c" and name in ("w", "W") and self.kind(self.r, self.c, name == "W"):
            name = "c" + ("e" if name == "w" else "E")         # cw on a word is ce, as in Vim
        got = self.motion(name, arg, count, op=op)
        if got is None:
            return None
        r2, c2, kind = got
        r1, c1 = self.r, self.c
        if kind == "line":
            return min(r1, r2), 0, max(r1, r2), 0, True
        if (r2, c2) < (r1, c1):
            r1, c1, r2, c2 = r2, c2, r1, c1
            if kind == "incl":
                c2 += 1
        elif kind == "incl":
            c2 += 1
        if kind == "excl" and c2 == 0 and r2 > r1:
            # Vim's rule: an exclusive motion ending at a line's start ends at the line before
            # instead - and takes whole lines when it began in the indentation
            if not self.lines[r1][:c1].strip():
                self.adjusted = True
                return r1, 0, r2 - 1, 0, True
            r2, c2 = r2 - 1, len(self.lines[r2 - 1])
        return r1, c1, r2, min(c2, len(self.lines[r2])), False

    def apply(self, op, rng, count=None, visual=False):
        r1, c1, r2, c2, linewise = rng
        here = (self.r, self.c)
        if op == "d" and not linewise and not visual and r2 > r1 and not self.lines[r1][:c1].strip() \
                and not self.lines[r2][c2:].strip():
            linewise = True                         # (Vim: a delete over lines with only blanks left: the lines)
            self.adjusted = True
        adjusted, self.adjusted = self.adjusted, False
        if op == "y":
            text = self.lines[r1:r2 + 1] if linewise else self.text_of(r1, c1, r2, c2)
            self.keep(text, linewise, flash=rng)
            n = len(text)
            if n > 2:
                self.say("%d lines copied" % n)
            self.r, self.c = (r1, here[1] if here[0] == r1 and not visual else c1) if linewise else (r1, c1)
            self.clamp()
            return
        self.begin()
        if op in (">", "<"):
            for _ in range(count if visual and count else 1):
                self.shift(r1, r2 if linewise or c2 > 0 or r2 == r1 else r2 - 1, 1 if op == ">" else -1)
            self.r = r1
            self.c = self.col_for_want(r1)
            if r2 > r1 + 1:
                self.say("%d lines %s" % (r2 - r1 + 1, "indented" if op == ">" else "unindented"))
            self.end()
            return
        if op in ("gu", "gU", "g~", "~", "u", "U"):
            fn = {"gu": str.lower, "u": str.lower, "gU": str.upper, "U": str.upper,
                  "g~": str.swapcase, "~": str.swapcase}[op]
            if linewise:
                self.lines[r1:r2 + 1] = [fn(x) for x in self.lines[r1:r2 + 1]]
            else:
                text = fn("\n".join(self.text_of(r1, c1, r2, c2)))
                self.delete(r1, c1, r2, c2)
                self.insert_text(r1, c1, text)
            self.changed(r1)
            self.r, self.c = r1, (c1 if not linewise else here[1] if here[0] == r1 else 0)
            self.clamp()
            self.end()
            return
        if linewise:
            text = self.lines[r1:r2 + 1]
            self.keep(text, True)
            if op == "c":
                indent = self.indent_of(r1)
                self.lines[r1:r2 + 1] = [indent]
                self.changed(r1)
                self.r, self.c = r1, len(indent)
                self.start_insert()
                return
            del self.lines[r1:r2 + 1]
            if not self.lines:
                self.lines = [""]
            self.changed(r1)
            self.r = min(r1, len(self.lines) - 1)
            self.c = self.first_nb(self.r) if adjusted else self.col_for_want(self.r)   # (as Vim does)
            if len(text) > 2:
                self.say("%d lines deleted" % len(text))
            self.end()
            return
        text = self.text_of(r1, c1, r2, c2)
        self.keep(text, False)
        self.delete(r1, c1, r2, c2)
        self.r, self.c = r1, c1
        if op == "c":
            self.start_insert()
            return
        self.clamp()
        if len(text) > 2:
            self.say("%d lines deleted" % len(text))
        self.end()

    def shift(self, r1, r2, way):
        unit = self.indent
        for r in range(r1, r2 + 1):
            line = self.lines[r]
            if way > 0:
                if line.strip():
                    self.lines[r] = unit + line
            else:
                if line.startswith("\t"):
                    self.lines[r] = line[1:]
                else:
                    n = len(line) - len(line.lstrip(" "))
                    self.lines[r] = line[min(n, len(unit) if unit != "\t" else self.ts):]
        self.changed(r1)

    def paste(self, after, count=1):
        text, linewise = self.reg
        self.begin()
        if linewise:
            at = self.r + 1 if after else self.r
            self.lines[at:at] = list(text) * count
            self.changed(at)
            self.r, self.c = at, self.first_nb(at)
            if len(text) * count > 2:
                self.say("%d lines put in" % (len(text) * count))
        else:
            s = "\n".join(text) * count
            line = self.lines[self.r]
            col = self.c + 1 if after and line else self.c
            end = self.insert_text(self.r, col, s)
            if "\n" in s:
                self.c = col
            else:
                self.r, self.c = end[0], max(0, end[1] - 1)
        self.clamp()
        self.end()

    def join(self, count, spaces=True):
        n = max(2, count or 2)
        r2 = min(len(self.lines) - 1, self.r + n - 1)
        if r2 == self.r:
            return
        self.begin()
        line = self.lines[self.r]
        for r in range(self.r + 1, r2 + 1):
            nxt = self.lines[r].lstrip() if spaces else self.lines[r]
            col = len(line)
            if spaces and nxt and line and not line.endswith(" ") and not nxt.startswith(")"):
                line += " "
            line += nxt
        self.lines[self.r:r2 + 1] = [line]
        self.changed(self.r)
        self.c = max(0, col - (0 if spaces else 1))
        self.clamp()
        self.end()

    # ------------------------------------------------------- insert ---

    def start_insert(self):
        self.begin()
        self.mode = "insert"

    def open_line(self, below):
        self.begin()
        indent = self.indent_of(self.r)
        if below and self.opens(self.lines[self.r]):
            indent += self.indent
        at = self.r + 1 if below else self.r
        self.lines.insert(at, indent)
        self.changed(at)
        self.r, self.c = at, len(indent)
        self.auto_indented = at if indent else None
        self.start_insert()

    def opens(self, text):
        t = text.rstrip()
        return bool(t) and (t[-1] in "([{" or (t.endswith(":") and self.lang.name in ("python", "yaml")))

    def leave_insert(self):
        if self.auto_indented == self.r and not self.lines[self.r].strip() and self.lines[self.r]:
            self.lines[self.r] = ""
            self.changed(self.r)
        self.auto_indented = None
        self.mode = "normal"
        self.c = max(0, self.c - 1)
        self.clamp()
        self.end()

    def insert_key(self, k):
        if isinstance(k, tuple):
            if k[0] == "paste":
                self.r, self.c = self.insert_text(self.r, self.c, k[1].replace("\t", "\t"))
            elif k[0] == "mouse":
                self.mouse_key(k)
            return
        r, c, line = self.r, self.c, self.lines[self.r]
        if k in ("esc", "ctrl-c", "ctrl-["):
            self.leave_insert()
            return
        if k == "enter":
            before, after = line[:c], line[c:]
            own = self.auto_indented == r and not line.strip()      # (an indent ve put there, unused)
            indent = before if not before.strip() else self.indent_of(r)
            extra = self.indent if self.opens(before) else ""
            closing = bool(extra) and after.lstrip()[:1] in CLOSERS and before.rstrip()[-1:] in OPENERS
            after = after.lstrip(" \t")
            new = ["" if own else before, indent + extra + ("" if closing else after)]
            if closing:
                new.append(indent + after)
            self.lines[r:r + 1] = new
            self.changed(r)
            self.r, self.c = r + 1, len(indent + extra)
            self.auto_indented = self.r if (indent + extra) else None
            return
        if k == "backspace":
            if c == 0:
                if r == 0:
                    return
                self.c = len(self.lines[r - 1])
                self.lines[r - 1:r + 1] = [self.lines[r - 1] + line]
                self.r = r - 1
                self.changed(self.r)
                return
            before = line[:c]
            if before.strip() == "" and before.endswith(" ") and self.indent != "\t":
                unit = len(self.indent)
                drop = (len(before) % unit) or unit
                drop = min(drop, len(before) - len(before.rstrip(" ")))
            else:
                drop = 1
            self.lines[r] = line[:c - drop] + line[c:]
            self.c = c - drop
            self.changed(r)
            return
        if k == "delete":
            if c < len(line):
                self.lines[r] = line[:c] + line[c + 1:]
            elif r < len(self.lines) - 1:
                self.lines[r:r + 2] = [line + self.lines[r + 1]]
            self.changed(r)
            return
        if k == "tab":
            if self.indent == "\t":
                self.insert_char("\t")
            else:
                unit = len(self.indent)
                d = dcols(line, self.ts)[c]
                self.insert_char(" " * (unit - d % unit))
            return
        if k == "shift-tab":
            old = len(line)
            self.shift(r, r, -1)
            self.c = max(0, c - (old - len(self.lines[r])))
            return
        if k == "ctrl-w" and c == 0:
            self.insert_key("backspace")
            return
        if k == "ctrl-w":
            before = line[:c]
            j = len(before.rstrip())
            while j > 0 and (before[j - 1].isalnum() or before[j - 1] == "_"):
                j -= 1
            if j == len(before.rstrip()) and j > 0:
                j -= 1
            if c > 0:
                self.lines[r] = line[:j] + line[c:]
                self.c = j
                self.changed(r)
            return
        if k == "ctrl-u":
            start = len(self.indent_of(r))
            start = 0 if c <= start else start
            self.lines[r] = line[:start] + line[c:]
            self.c = start
            self.changed(r)
            return
        if k == "ctrl-s":
            self.write()
            return
        if k in ("up", "down", "left", "right", "home", "end", "pgup", "pgdn", "ctrl-left", "ctrl-right",
                 "ctrl-home", "ctrl-end"):
            self.insert_move(k)
            return
        if is_char(k):
            self.insert_char(k)

    def insert_char(self, ch):
        r, c, line = self.r, self.c, self.lines[self.r]
        if ch in CLOSERS and not line[:c].strip() and line[:c]:
            # a closer as the first thing on its line goes back to its opener's indentation
            self.lines[r] = line[:c] + ch + line[c:]
            got = self.match_bracket(r, c)
            if got:
                indent = self.indent_of(got[0])
                self.lines[r] = indent + ch + line[c:]
                self.c = len(indent) + 1
                self.changed(r)
                self.auto_indented = None
                return
            self.lines[r] = line
        self.lines[r] = line[:c] + ch + line[c:]
        self.c = c + len(ch)
        self.auto_indented = None
        self.changed(r)

    def insert_move(self, k):
        last = len(self.lines) - 1
        if k in ("up", "down"):
            nr = self.r + (1 if k == "down" else -1)
            if 0 <= nr <= last:
                self.r, self.c = nr, self.col_for_want(nr)
            return
        if k in ("pgup", "pgdn"):
            nr = max(0, min(last, self.r + (self.text_rows() if k == "pgdn" else -self.text_rows())))
            self.r, self.c = nr, self.col_for_want(nr)
            return
        if k == "left":
            self.c = max(0, self.c - 1)
        elif k == "right":
            self.c = min(len(self.lines[self.r]), self.c + 1)
        elif k == "home":
            self.c = 0 if self.c == self.first_nb(self.r) else self.first_nb(self.r)
        elif k == "end":
            self.c = len(self.lines[self.r])
        elif k == "ctrl-left":
            self.r, self.c = self.back_word(self.r, self.c, False)
        elif k == "ctrl-right":
            self.r, self.c = self.next_word(self.r, self.c, False)
        elif k == "ctrl-home":
            self.r, self.c = 0, 0
        elif k == "ctrl-end":
            self.r, self.c = last, len(self.lines[last])
        self.set_want()

    # ------------------------------------------------------ searching ---

    def compile(self, pattern):
        if not pattern:
            return None
        flags = 0 if any(ch.isupper() for ch in pattern) else re.I
        try:
            return re.compile(pattern, flags)
        except re.error:
            return re.compile(re.escape(pattern), flags)

    def find_from(self, rx, r, c, back=False):
        """The next match of rx after (r, c) (before it, back), going round
        the end; (row, col, went round) or None."""
        n = len(self.lines)
        if not back:
            m = rx.search(self.lines[r], c + 1) if c + 1 <= len(self.lines[r]) else None
            if m and m.start() > c:
                return r, m.start(), False
            for k in range(1, n + 1):
                rr = (r + k) % n
                m = rx.search(self.lines[rr])
                if m:
                    return rr, m.start(), rr <= r
            return None
        hits = [m.start() for m in rx.finditer(self.lines[r]) if m.start() < c]
        if hits:
            return r, hits[-1], False
        for k in range(1, n + 1):
            rr = (r - k) % n
            hits = [m.start() for m in rx.finditer(self.lines[rr])]
            if hits:
                return rr, hits[-1], rr >= r
        return None

    def find_next(self, back=False, count=1):
        rx = self.compile(self.search)
        if not rx:
            self.say("nothing searched yet: / searches", "warn")
            return None
        r, c, went = self.r, self.c, False
        for _ in range(count):
            got = self.find_from(rx, r, c, back)
            if not got:
                self.say("not found: " + self.search, "error")
                return None
            r, c, w = got
            went = went or w
        self.hl_search = True
        self.say(self.match_count(rx, r, c) + (" · went round the %s" % ("top" if back else "end") if went else ""))
        return r, c

    def match_count(self, rx, r, c):
        if len(self.lines) > 50000:
            return "/" + self.search
        total = before = 0
        for i, line in enumerate(self.lines):
            for m in rx.finditer(line):
                if m.end() == m.start() and not line:
                    continue
                total += 1
                if (i, m.start()) < (r, c):
                    before += 1
        return "/%s · %d of %d" % (self.search, before + 1, total) if total else "/" + self.search

    def word_search(self, back):
        line = self.lines[self.r]
        if not line or not (line[min(self.c, len(line) - 1)].isalnum() or line[min(self.c, len(line) - 1)] == "_"):
            m = re.compile(r"\w+").search(line, self.c)
            if not m:
                self.say("no word here to search for", "warn")
                return
            s, e = m.span()
        else:
            s = e = min(self.c, len(line) - 1)
            while s > 0 and (line[s - 1].isalnum() or line[s - 1] == "_"):
                s -= 1
            while e < len(line) and (line[e].isalnum() or line[e] == "_"):
                e += 1
        word = line[s:e]
        self.search = r"\b" + re.escape(word) + r"\b"
        if word.lower() == word:
            self.search = r"\b" + re.escape(word) + r"\b"
        self.c = s
        got = self.find_next(back=back)
        if got:
            self.r, self.c = got
            self.say(self.msg[0].replace("/" + self.search, "*" + word, 1))

    # ---------------------------------------------------- the keys ---

    def key(self, k):
        """One key, whatever the mode."""
        self.last_key_at = time.monotonic()
        if self.msg[1] != "sticky":
            self.msg = ("", "")
        self.popup = None
        if self.help_top is not None:
            self.help_key(k)
            return
        if self.confirm is not None:
            self.confirm_key(k)
            return
        if isinstance(k, tuple) and k[0] == "mouse":
            self.menu = None
            self.mouse_key(k)
            return
        self.press_at = None                    # (a drag goes on only from its own press)
        if self.recording and not self.replaying:
            self.dot.append(k)
        if self.mode == "insert":
            if not (self.menu and self.menu_key(k)):
                self.insert_key(k)
                self.after_typing(k)
            if self.mode != "insert":
                self.recording = False
            self.keep_in_view()
            return
        if self.mode in ("command", "search"):
            self.line_key(k)
            self.keep_in_view()
            return
        if isinstance(k, tuple) and k[0] == "paste":
            self.begin()
            line = self.lines[self.r]
            col = self.c + 1 if line else 0
            self.r, self.c = self.insert_text(self.r, col, k[1])
            self.c = max(0, self.c - 1)
            self.clamp()
            self.end()
            self.keep_in_view()
            return
        self.pending.append(k)
        visual = self.mode in ("visual", "vline")
        act = parse(self.pending, visual)
        if act is None:
            return
        keys, self.pending = self.pending, []
        if act == BAD:
            if keys[-1] not in ("esc", "ctrl-c") or len(keys) == 1:
                if keys[-1] in ("esc", "ctrl-c") or keys[-1] == "ctrl-[":
                    self.normal_esc()
                elif len(keys) > 1 and keys[-1] in ("esc", "ctrl-c"):
                    pass
                else:
                    self.say("not a key here: %s · ? lists them" % "".join(x if is_char(x) else "<%s>" % x
                                                                           for x in keys), "warn")
            return
        is_change = (act.get("op") in CHANGES or act.get("cmd") in DOT_CMDS) and not visual
        before_mode = self.mode
        try:
            if visual:
                self.visual_act(act)
            else:
                self.run(act)
        finally:
            if is_change and not self.replaying:
                self.dot = list(keys)
                self.recording = self.mode == "insert" and before_mode == "normal"
        self.keep_in_view()

    def normal_esc(self):
        self.hl_search = False
        if self.mode in ("visual", "vline"):
            self.leave_visual()

    def run(self, act):
        count = act.get("count")
        if "op" in act:
            rng = self.range_of(act)
            if rng is None:
                if "obj" in act:
                    ch = act["obj"][1]
                    opener = {")": "(", "b": "(", "]": "[", "}": "{", "B": "{", ">": "<"}.get(ch, ch)
                    what = {"w": "word", "W": "word", "p": "paragraph"}.get(ch) or \
                        (opener + " " + PAIRS[opener] if opener in PAIRS else ch + " " + ch)
                    self.say("no %s around the cursor" % what, "warn")
                elif act.get("motion", ("",))[0] in CHAR_MOTIONS:
                    self.say("no %s on this line after the cursor" % act["motion"][1], "warn")
                return
            self.apply(act["op"], rng, count)
            return
        if "motion" in act:
            name, arg = act["motion"]
            got = self.motion(name, arg, count)
            if got is None:
                return
            self.r, self.c = got[0], got[1]
            self.clamp()
            if name not in ("j", "k", "up", "down", "ctrl-n", "ctrl-p"):
                self.set_want()
            if name in ("$", "end"):
                self.want = 10 ** 9
            return
        self.command(act["cmd"], count, act.get("arg"))

    def command(self, cmd, count, arg=None):
        n = count or 1
        line = self.lines[self.r]
        if cmd in ("x", "delete"):
            if line:
                self.apply("d", (self.r, self.c, self.r, min(len(line), self.c + n), False))
        elif cmd == "X":
            if self.c:
                self.apply("d", (self.r, max(0, self.c - n), self.r, self.c, False))
        elif cmd == "s":
            self.apply("c", (self.r, self.c, self.r, min(len(line), self.c + n), False))
        elif cmd == "S":
            self.apply("c", (self.r, 0, min(len(self.lines) - 1, self.r + n - 1), 0, True))
        elif cmd in ("D", "C"):
            r2 = min(len(self.lines) - 1, self.r + n - 1)
            self.apply("d" if cmd == "D" else "c", (self.r, self.c, r2, len(self.lines[r2]), False))
        elif cmd == "Y":                             # (to the end of the line, as in Neovim)
            r2 = min(len(self.lines) - 1, self.r + n - 1)
            self.apply("y", (self.r, self.c, r2, len(self.lines[r2]), False))
        elif cmd in ("p", "P"):
            self.paste(cmd == "p", n)
        elif cmd == "u":
            for _ in range(n):
                self.undo()
        elif cmd == "ctrl-r":
            for _ in range(n):
                self.undo(redo=True)
        elif cmd == "i":
            self.start_insert()
        elif cmd == "a":
            self.c = min(len(line), self.c + 1) if line else 0
            self.start_insert()
        elif cmd == "I":
            self.c = self.first_nb(self.r) if line.strip() else len(line)
            self.start_insert()
        elif cmd == "A":
            self.c = len(line)
            self.start_insert()
        elif cmd in ("o", "O"):
            self.open_line(cmd == "o")
        elif cmd == "J":
            self.join(count)
        elif cmd == "gJ":
            self.join(count, spaces=False)
        elif cmd == "r":
            if self.c + n <= len(line) and arg == "\n":           # r<enter>: the line broken there
                self.begin()
                first, rest = line[:self.c], line[self.c + n:].lstrip(" \t")
                indent = first[:len(first) - len(first.lstrip(" \t"))]
                self.lines[self.r:self.r + 1] = [first, indent + rest]
                self.r, self.c = self.r + 1, max(0, len(indent) - 1)        # (where Vim leaves it)
                self.changed(self.r - 1)
                self.end()
            elif self.c + n <= len(line):
                self.begin()
                self.lines[self.r] = line[:self.c] + arg * n + line[self.c + n:]
                self.c += n - 1
                self.changed(self.r)
                self.end()
        elif cmd == "~":
            if line:
                e = min(len(line), self.c + n)
                self.apply("~", (self.r, self.c, self.r, e, False))
                self.c = min(e, len(line) - 1)
        elif cmd == ".":
            self.repeat(count)
        elif cmd in ("v", "V"):
            self.mode = "visual" if cmd == "v" else "vline"
            self.anchor = (self.r, self.c)
        elif cmd == "gv":
            if self.last_visual:
                mode, a, b = self.last_visual
                self.mode, self.anchor = mode, a
                self.r, self.c = b
                self.clamp()
        elif cmd in ("*", "#"):
            self.word_search(back=(cmd == "#"))
        elif cmd == ":":
            self.open_line_editor(":")
        elif cmd == "/":
            self.open_line_editor("/")
        elif cmd in ("?", "f1"):
            self.open_help()
        elif cmd in ("ctrl-d", "ctrl-u", "ctrl-f", "ctrl-b", "pgup", "pgdn", "ctrl-e", "ctrl-y"):
            self.scroll(cmd)
        elif cmd in ("zz", "z.", "zt", "zb"):
            rows = self.text_rows()
            self.top = max(0, self.r - (rows // 2 if cmd in ("zz", "z.") else 0 if cmd == "zt" else rows - 1))
        elif cmd == "ctrl-s":
            self.write()
        elif cmd == "ZZ":
            self.ex("x")
        elif cmd == "ZQ":
            self.ex("q!")
        elif cmd in ("ctrl-c", "ctrl-q"):
            self.ask_quit()
        elif cmd == "K":
            self.explain()
        elif cmd == "gd":
            self.go_definition()
        elif cmd in ("]d", "[d"):
            self.next_problem(1 if cmd == "]d" else -1, n)
        elif cmd == "ctrl-o":
            self.go_back()
        elif cmd == "ctrl-g":
            size = sum(len(x) + 1 for x in self.lines)
            self.say("%s · %d lines · %s · line %d of %d (%d%%)%s" % (
                self.display_name(), len(self.lines), human(size), self.r + 1, len(self.lines),
                (self.r + 1) * 100 // len(self.lines), " · changed" if self.modified else ""))
        elif cmd == "esc":
            self.normal_esc()
        elif cmd == "insert":
            self.start_insert()

    def repeat(self, count=None):
        if not self.dot:
            self.say("nothing to do again yet", "warn")
            return
        keys = list(self.dot)
        if count:                                   # (the new count in place of the old ones)
            def drop_count(at):
                if at < len(keys) and is_char(keys[at]) and keys[at] in "123456789":
                    while at < len(keys) and is_char(keys[at]) and keys[at].isdigit():
                        keys.pop(at)
            drop_count(0)
            op = 2 if keys[:1] == ["g"] else 1
            if "".join(k for k in keys[:op] if is_char(k)) in OPERATORS:
                drop_count(op)
            keys = list(str(count)) + keys
        self.replaying = True
        try:
            for k in keys:
                self.key(k)
            if self.mode == "insert":
                self.key("esc")
        finally:
            self.replaying = False
            self.recording = False

    def scroll(self, cmd):
        rows = self.text_rows()
        last = len(self.lines) - 1
        step = {"ctrl-d": rows // 2, "ctrl-u": -(rows // 2), "ctrl-f": rows - 2, "pgdn": rows - 2,
                "ctrl-b": -(rows - 2), "pgup": -(rows - 2), "ctrl-e": 1, "ctrl-y": -1}[cmd]
        if cmd in ("ctrl-e", "ctrl-y"):
            self.top = max(0, min(last, self.top + step))
            so = min(3, (rows - 1) // 2)
            if self.r < self.top + so:
                self.r = min(last, self.top + so)
            elif self.r > self.top + rows - 1 - so and not self.wrap:
                self.r = self.top + rows - 1 - so
            self.c = self.col_for_want(self.r)
            return
        if (step > 0 and self.r == last) or (step < 0 and self.r == 0):
            self.say("that is the %s" % ("end" if step > 0 else "top"), "warn")
            return
        self.top = max(0, min(max(0, last - rows + 1), self.top + step))
        self.r = max(0, min(last, self.r + step))
        self.c = self.col_for_want(self.r)

    # ------------------------------------------------------- visual ---

    def selection(self):
        """The selection as a range (r1, c1, r2, c2, linewise), the end not in it."""
        (ar, ac), (br, bc) = sorted([self.anchor, (self.r, self.c)])
        if self.mode == "vline":
            return ar, 0, br, 0, True
        if bc >= len(self.lines[br]):
            if br < len(self.lines) - 1:
                return ar, ac, br + 1, 0, False
            return ar, ac, br, len(self.lines[br]), False
        return ar, ac, br, bc + 1, False

    def leave_visual(self):
        if self.anchor is not None:
            self.last_visual = (self.mode, self.anchor, (self.r, self.c))
        self.mode = "normal"
        self.anchor = None
        self.clamp()

    def visual_act(self, act):
        if "motion" in act:
            name, arg = act["motion"]
            got = self.motion(name, arg, act.get("count"))
            if got:
                self.r, self.c = got[0], got[1]
                top = len(self.lines[self.r])
                self.c = min(self.c, max(0, top - 1) if top else 0)
                if name not in ("j", "k", "up", "down"):
                    self.set_want()
            return
        if "obj" in act:
            got = self.text_object(act["obj"][0], act["obj"][1])
            if got:
                r1, c1, r2, c2, linewise = got
                if linewise:
                    self.mode, self.anchor, self.r, self.c = "vline", (r1, 0), r2, 0
                else:
                    end = (r2, c2 - 1) if c2 > 0 else (r2 - 1, max(0, len(self.lines[r2 - 1]) - 1))
                    self.anchor, (self.r, self.c) = (r1, c1), end
            return
        cmd, count = act["cmd"], act.get("count")
        if cmd in ("esc", "ctrl-c"):
            self.leave_visual()
            return
        if cmd in ("v", "V"):
            want = "visual" if cmd == "v" else "vline"
            if self.mode == want:
                self.leave_visual()
            else:
                self.mode = want
            return
        if cmd == "o":
            self.anchor, (self.r, self.c) = (self.r, self.c), self.anchor
            return
        if cmd in ("ctrl-d", "ctrl-u", "ctrl-f", "ctrl-b", "pgup", "pgdn", "ctrl-e", "ctrl-y"):
            self.scroll(cmd)
            return
        if cmd == "?":
            self.open_help()
            return
        if cmd == "ctrl-s":
            self.write()
            return
        if cmd == "ctrl-q":
            self.ask_quit()
            return
        rng = self.selection()
        if cmd in ("D", "X", "Y", "C", "S", "R"):
            rng = (rng[0], 0, rng[2] if rng[4] or rng[3] > 0 or rng[0] == rng[2] else rng[2] - 1, 0, True)
            cmd = {"D": "d", "X": "d", "Y": "y", "C": "c", "S": "c", "R": "c"}[cmd]
        self.leave_visual()
        if cmd == ":":
            self.open_line_editor(":", "'<,'>")
            return
        if cmd == "*":
            r1, c1, r2, c2, _ = rng
            if r1 == r2:
                self.search = re.escape(self.lines[r1][c1:c2])
                self.r, self.c = r1, c1
                got = self.find_next()
                if got:
                    self.r, self.c = got
            return
        if cmd in ("d", "x", "delete"):
            self.apply("d", rng, visual=True)
        elif cmd in ("c", "s"):
            self.apply("c", rng, visual=True)
        elif cmd == "y":
            self.apply("y", rng, visual=True)
        elif cmd in (">", "<"):
            self.apply(cmd, rng, count, visual=True)
        elif cmd in ("~", "u", "U", "gu", "gU", "g~"):
            self.apply(cmd, rng)
        elif cmd == "J":
            self.r = rng[0]
            self.join(max(2, rng[2] - rng[0] + (1 if rng[4] or rng[3] else 0)))
        elif cmd == "r":
            r1, c1, r2, c2, linewise = rng
            self.begin()
            for r in range(r1, r2 + 1):
                line = self.lines[r]
                s = 0 if linewise or r > r1 else c1
                e = len(line) if linewise or r < r2 else c2
                self.lines[r] = line[:s] + re.sub(r"[^\n]", act["arg"], line[s:e]) + line[e:]
            self.changed(r1)
            self.r, self.c = r1, (0 if linewise else c1)
            self.end()
        elif cmd in ("p", "P"):
            text, lw = self.reg
            r1, c1, r2, c2, linewise = rng
            self.begin()
            if linewise:
                self.lines[r1:r2 + 1] = list(text) if lw else "\n".join(text).split("\n")
                self.changed(r1)
                self.r, self.c = r1, self.first_nb(r1)
            else:
                self.delete(r1, c1, r2, c2)
                piece = ("\n" + "\n".join(text) + "\n") if lw else "\n".join(text)
                end = self.insert_text(r1, c1, piece)
                self.r, self.c = (r1 + 1, 0) if lw else (end[0], max(0, end[1] - 1))
            self.clamp()
            self.end()

    # --------------------------------------------------- line editor ---

    def open_line_editor(self, kind, text=""):
        self.mode = "command" if kind == ":" else "search"
        self.line_kind, self.line_text, self.line_at = kind, text, len(text)
        self.hist_at, self.completing, self.choosing = None, None, None
        if kind == "/":
            self.search_origin = (self.r, self.c, self.top)

    def line_key(self, k):
        text, at = self.line_text, self.line_at
        if isinstance(k, tuple):
            if k[0] == "paste":
                piece = k[1].replace("\n", " ")
                self.line_text, self.line_at = text[:at] + piece + text[at:], at + len(piece)
                self.line_changed()
            return
        if k in ("esc", "ctrl-c"):
            self.close_line_editor(False)
            return
        if k == "enter":
            self.close_line_editor(True)
            return
        if k not in ("tab", "shift-tab", "up", "down"):
            self.completing = None
        if k not in ("up", "down"):
            self.choosing = None
        if k == "backspace":
            if not text:
                self.close_line_editor(False)
                return
            if at:
                self.line_text, self.line_at = text[:at - 1] + text[at:], at - 1
        elif k == "delete":
            self.line_text = text[:at] + text[at + 1:]
        elif k == "left":
            self.line_at = max(0, at - 1)
        elif k == "right":
            self.line_at = min(len(text), at + 1)
        elif k in ("home", "ctrl-a"):
            self.line_at = 0
        elif k in ("end", "ctrl-e"):
            self.line_at = len(text)
        elif k == "ctrl-u":
            self.line_text, self.line_at = text[at:], 0
        elif k == "ctrl-w":
            j = len(text[:at].rstrip())
            while j > 0 and not text[j - 1].isspace() and text[j - 1] not in "/":
                j -= 1
            self.line_text, self.line_at = text[:j] + text[at:], j
        elif k in ("up", "down") and self.line_kind == ":":
            self.choose(1 if k == "down" else -1)
        elif k in ("up", "down"):
            hist = self.history[self.line_kind]
            if hist:
                if self.hist_at is None:
                    self.hist_at = len(hist)
                self.hist_at = max(0, min(len(hist), self.hist_at + (-1 if k == "up" else 1)))
                self.line_text = hist[self.hist_at] if self.hist_at < len(hist) else ""
                self.line_at = len(self.line_text)
        elif k == "tab" and self.line_kind == ":":
            self.complete()
        elif k == "shift-tab" and self.completing:
            self.complete(-1)
        elif is_char(k):
            self.line_text, self.line_at = text[:at] + k + text[at:], at + 1
        self.line_changed()

    def line_changed(self):
        if self.line_kind != "/" or self.search_origin is None:
            return
        r, c, top = self.search_origin
        rx = self.compile(self.line_text)
        if not rx:
            self.r, self.c, self.top = r, c, top
            return
        got = self.find_from(rx, r, c - 1 if c > 0 else c, False) if (r, c) != (0, 0) else \
            ((0, rx.search(self.lines[0]).start(), False) if rx.search(self.lines[0]) else self.find_from(rx, 0, 0))
        if got:
            self.r, self.c = got[0], got[1]
        else:
            self.r, self.c, self.top = r, c, top

    def close_line_editor(self, run):
        kind, text = self.line_kind, self.line_text
        self.mode = "normal"
        if kind == "/":
            if run and text:
                self.search = text
                self.hl_search = True
                hist = self.history["/"]
                if text in hist:
                    hist.remove(text)
                hist.append(text)
                rx = self.compile(text)
                if rx and any(rx.search(x) for x in self.lines[:200000]):
                    self.say(self.match_count(rx, self.r, self.c))
                else:
                    self.say("not found: " + text, "error")
                    if self.search_origin:
                        self.r, self.c, self.top = self.search_origin
                self.set_want()
            elif self.search_origin:
                self.r, self.c, self.top = self.search_origin
            self.search_origin = None
            self.clamp()
            return
        text = text.strip()
        if run and text:
            hist = self.history[":"]
            if text in hist:
                hist.remove(text)
            hist.append(text)
            self.ex(text)

    def ex_hints(self):
        """What shows over the command line as you type: [(key, what)]."""
        if self.completing and self.completing[1]:
            top = max(0, self.completing[2] - 23)
            return [(os.path.basename(p.rstrip(os.sep)) + (os.sep if os.path.isdir(p) else ""), "")
                    for p in self.completing[1][top:top + 24]]
        return [(key, what) for key, what, _ in self.command_rows(
            self.choosing["text"] if self.choosing else self.line_text)]

    def lit_hint(self):
        """Which of ex_hints is the one chosen, or None."""
        if self.completing and self.completing[1]:
            return min(self.completing[2], 23)
        if self.choosing and self.choosing["at"] > 0:
            return self.choosing["rows"][self.choosing["at"] - 1][0]
        return None

    def command_rows(self, text):
        """The commands (or settings) a : line may become: [(key, what it
        does, the line it makes, None where there is none to choose)]."""
        text = text.lstrip()
        word = re.match(r"([%'<>,.$\d]*)([a-zA-Z!]*)", text)
        lines, name = word.groups()
        if re.match(r"^\d+$", text) or text == "$":
            return [(text, "go to line %s" % ("the last" if text == "$" else text), None)]
        if text.startswith(("s/", "%s/", "'<,'>s/")) or re.match(r"^[%'<>,.$\d]*s[/#|]", text):
            return [("s/this/that/g", "replace this with that: g every one on the line, i any case", None),
                    ("\\1 &", "in that: the first (bracketed) part found, all that was found", None)]
        if name.startswith("set") and " " in text:
            head, arg = re.match(r"(\S+\s+)(.*)", text).groups()
            return [(s, "", head + s) for s in SETTINGS if s.startswith(arg)][:12]
        if text.startswith("!"):
            return [(usage, what, None) for key, usage, what in EX_HELP if key == "!"]

        def line(key):
            if key == "NUMBER" or (lines and key == "%s"):
                return None
            return lines + key + ("/" if key in ("s", "%s") else
                                  " " if key in ("w", "e", "run", "set", "help") else "")
        return [(usage, what, line(key)) for key, usage, what in EX_HELP
                if not name or key.startswith(name)][:20]

    def choose(self, step):
        """Up and down on a : line. Down goes into the list over it, each one
        put in the line, and both go round at its ends; up from the line as
        typed goes through the earlier commands that start so, as in Vim.
        After :e and the like they go through the files, as tab does."""
        if self.completing:
            self.complete(step)
            return
        if not self.choosing:
            text = self.line_text
            older = [x for x in self.history[":"] if x.startswith(text) and x != text]
            if FILE_COMMAND.match(text) and (step > 0 or not older):
                self.complete(step)
                return
            rows = [(n, line) for n, (_, _, line) in enumerate(self.command_rows(text)) if line]
            self.choosing = {"text": text, "older": older, "rows": rows, "at": 0}
        c = self.choosing
        at = c["at"] + step                     # (0 the line as typed, over it the list, under it the older)
        if c["at"] > 0:                         # in the list: round at its ends
            at = (at - 1) % len(c["rows"]) + 1
        elif at > len(c["rows"]):
            at = 0
        elif at < -len(c["older"]):
            at = c["at"] if c["older"] else len(c["rows"])
        c["at"] = at
        self.line_text = c["rows"][at - 1][1] if at > 0 else c["older"][at] if at < 0 else c["text"]
        self.line_at = len(self.line_text)

    def complete(self, step=1):
        """Tab on a : line: a command, or after :e and the like the files that
        start so, one after the other (step: -1 the other way)."""
        text = self.line_text
        m = FILE_COMMAND.match(text)
        if m:
            if self.completing and self.completing[0] == text and self.completing[1]:
                options, i = self.completing[1], (self.completing[2] + step) % len(self.completing[1])
            else:
                import glob
                partial = os.path.expanduser(m.group(3))
                base = os.path.dirname(self.path) if self.path and not os.path.isabs(partial) else os.getcwd()
                options = sorted(glob.glob(os.path.join(base, partial) + "*"))[:200]
                i = 0 if step > 0 else len(options) - 1
                if not options:
                    self.say("no file starts so", "warn")
                    return
            pick = options[i]
            shown = os.path.relpath(pick, base if not self.completing else os.path.dirname(self.path) if self.path
                                    and not os.path.isabs(m.group(3)) else os.getcwd()) \
                if not os.path.isabs(m.group(3)) else pick
            if os.path.isdir(pick):
                shown += os.sep
            self.line_text = m.group(1) + m.group(2) + " " + shown
            self.line_at = len(self.line_text)
            self.completing = (self.line_text, options, i)
            return
        names = [key for key, _, _ in EX_HELP if key != "NUMBER" and key.startswith(text.strip())]
        if len(names) == 1:
            self.line_text = names[0] + (" " if names[0] in ("w", "e", "set") else "")
            self.line_at = len(self.line_text)
        elif names:
            common = os.path.commonprefix(names)
            if len(common) > len(text.strip()):
                self.line_text, self.line_at = common, len(common)

    # ------------------------------------------------------- : commands ---

    def line_range(self, spec):
        """A : range as (first row, last row), or None for the line here."""
        if not spec:
            return None
        if spec == "%":
            return 0, len(self.lines) - 1
        if spec == "'<,'>":
            if not self.last_visual:
                raise ValueError("nothing was selected yet")
            _, a, b = self.last_visual
            return min(a[0], b[0]), max(a[0], b[0])
        last = len(self.lines) - 1

        def one(x):
            if x == ".":
                return self.r
            if x == "$":
                return last
            return max(0, min(last, int(x) - 1))
        parts = spec.split(",")
        return (one(parts[0]), one(parts[0])) if len(parts) == 1 else tuple(sorted((one(parts[0]), one(parts[1]))))

    def ex(self, text):
        text = text.strip()
        m = re.match(r"^(%|'<,'>|(?:\d+|\.|\$)(?:,(?:\d+|\.|\$))?)?\s*(.*)$", text)
        spec, rest = m.group(1), m.group(2)
        try:
            rng = self.line_range(spec)
        except ValueError as exc:
            self.say(str(exc), "error")
            return
        if not rest:
            if rng:
                self.r = rng[1] if "," not in (spec or "") else rng[0]
                self.c = self.col_for_want(self.r)
                self.top = max(0, self.r - self.text_rows() // 2)
            return
        cmd = re.match(r"^([a-zA-Z]+!?|[!&~])\s*(.*)$", rest)
        if rest.startswith("s") and len(rest) > 1 and not rest[1].isalnum() and not rest[1].isspace():
            self.substitute(rng or (self.r, self.r), rest[1:])
            return
        if not cmd:
            self.say("not a command: %s · :help lists them" % rest, "error")
            return
        name, arg = cmd.group(1), cmd.group(2).strip()
        if name == "!":
            if rng:
                self.say("a command cannot take lines of the text: :!command, without a range", "error")
            else:
                self.run_command(arg)
            return
        bang = name.endswith("!")
        base = name.rstrip("!")
        if base in ("w", "write", "saveas"):
            self.write(arg or None, force=bang)
        elif base in ("wq", "x", "xit", "exit") or name == "wq!":
            if base in ("x", "xit", "exit") and not self.modified and not arg:
                self.quit = True
            elif self.write(arg or None, force=bang):
                self.quit = True
        elif base in ("q", "quit", "qa", "qall", "quitall", "cq"):
            if bang or not self.modified:
                self.quit = True
            else:
                self.say("not saved yet: :w saves, :q! leaves without saving", "error")
        elif base in ("e", "edit"):
            self.edit(arg, bang)
        elif base in ("noh", "nohl", "nohlsearch"):
            self.hl_search = False
        elif base in ("set", "se"):
            self.set_option(arg)
        elif base == "lsp":
            server = self.code.server if self.code else None
            if server:
                self.say("%s · %s · %s" % (server.name, "ready" if server.ready else "starting", server.root or "this file alone"))
            else:
                self.say(self.server_missing(), "warn")
        elif base == "run":
            self.run_file(arg)
        elif base == "settings":
            self.edit_settings(bang)
        elif base in ("h", "help", "keys"):
            self.open_help(arg)
        elif base in ("d", "delete"):
            a, b = rng or (self.r, self.r)
            self.r = a
            self.adjusted = True
            self.apply("d", (a, 0, b, 0, True))
        elif base in ("format", "fmt"):
            before = self.version
            how, wrong = self.put_in_order(self.path or "")
            if wrong:
                self.say("not formatted: " + how, "error")
            else:
                self.say("formatted (%s)" % how if self.version != before else "in order already (%s)" % how)
        elif base == "sort":
            a, b = rng or (0, len(self.lines) - 1)
            self.begin()
            self.lines[a:b + 1] = sorted(self.lines[a:b + 1], reverse=bang)
            self.changed(a)
            self.end()
            self.say("%d lines sorted" % (b - a + 1))
        elif base in ("y", "yank"):
            a, b = rng or (self.r, self.r)
            self.keep(self.lines[a:b + 1], True)
            self.say("%d line%s copied" % (b - a + 1, "" if a == b else "s"))
        else:
            self.say("not a command: %s · :help lists them" % name, "error")

    def substitute(self, rng, body):
        delim = body[0] if body else "/"
        parts, cur, i = [], "", 1 if body else 0
        body = body if body else ""
        while i < len(body):
            ch = body[i]
            if ch == "\\" and i + 1 < len(body) and body[i + 1] == delim:
                cur += delim
                i += 2
                continue
            if ch == delim:
                parts.append(cur)
                cur = ""
            else:
                cur += ch
            i += 1
        parts.append(cur)
        pattern = parts[0] if parts else ""
        rep = parts[1] if len(parts) > 1 else ""
        flags = parts[2] if len(parts) > 2 else ""
        pattern = pattern or self.search or ""
        if not pattern:
            self.say("nothing to replace: :s/this/that/", "error")
            return
        case = re.I if ("i" in flags or (not any(ch.isupper() for ch in pattern) and "I" not in flags)) else 0
        try:
            rx = re.compile(pattern, case)
        except re.error:
            rx = re.compile(re.escape(pattern), case)
        template = re.sub(r"(?<!\\)&", r"\\g<0>", rep).replace("\\&", "&").replace("\\0", "\\g<0>")
        self.search = pattern
        total = lines = 0
        a, b = rng
        new = []
        try:
            for r in range(a, b + 1):
                got, n = rx.subn(template, self.lines[r], count=0 if "g" in flags else 1)
                new.append(got)
                if n:
                    total += n
                    lines += 1
                    last = r + sum(chunk.count("\n") for chunk in new)
        except (re.error, IndexError) as exc:
            self.say("could not replace: %s" % exc, "error")
            return
        if not total:
            self.say("not found: " + pattern, "error")
            return
        self.begin()
        self.lines[a:b + 1] = [x for chunk in new for x in chunk.split("\n")]
        self.changed(a)
        self.end()
        self.r = min(last, len(self.lines) - 1)
        self.c = self.first_nb(self.r)
        self.say("%d replaced on %d line%s" % (total, lines, "" if lines == 1 else "s"))

    def set_option(self, arg):
        for opt in arg.split():
            m = re.match(r"^(ts|tabstop|sw|shiftwidth)=(\d+)$", opt)
            if m:
                n = max(1, min(16, int(m.group(2))))
                if m.group(1) in ("ts", "tabstop"):
                    self.ts = n
                elif self.indent != "\t":
                    self.indent = " " * n
                continue
            on = not opt.startswith("no")
            name = opt[2:] if not on else opt
            if name == "wrap":
                self.wrap, self.left = on, 0
            elif name in ("nu", "number"):
                self.number = on
            elif name in ("rnu", "relativenumber"):
                self.relative = on
            elif name == "mouse":
                self.mouse = on
            elif name == "list":
                self.list = on
            elif name == "lsp":
                self.use_lsp = on
            elif name == "format":
                self.format = on
            else:
                self.say("not a setting: %s (wrap, nu, rnu, ts=4, sw=4, mouse, list, lsp, format)" % opt, "error")
                return False
        self.say("wrap %s · numbers %s · tab %d · indent %s" % (
            "on" if self.wrap else "off", "relative" if self.relative else "on" if self.number else "off",
            self.ts, "tab" if self.indent == "\t" else "%d spaces" % len(self.indent)))
        return True

    def folder(self):
        return os.path.dirname(self.path) if self.path else os.getcwd()

    def run_file(self, words):
        """:run - the file saved, then run by its language."""
        if not self.path:
            self.say("no name yet: :w NAME saves it as NAME, then :run", "error")
            return
        try:
            words = shlex.split(words, posix=not WINDOWS)
        except ValueError:
            self.say("a quote is not closed: %s" % words, "error")
            return
        words = unquoted(words)
        cmd, why = runner(self.path, self.lines[0])
        if not cmd:
            self.say(why, "error")
            return
        if (self.modified or not os.path.exists(self.path)) and not self.write():
            return                                  # (write said why)
        if THEN in cmd:                             # (made, then run: its folder is of no interest)
            shown = "%s %s && %s" % (tool_name(cmd[0]), os.path.basename(self.path), " ".join(
                [tool_name(cmd[cmd.index(THEN) + 1])] + [os.path.basename(x) for x in cmd[cmd.index(THEN) + 2:]] + words))
        else:
            shown = " ".join([tool_name(cmd[0])] + [os.path.basename(x) if x == self.path else x for x in cmd[1:]] + words)
        self.to_run = (cmd + words, shown, self.folder())

    def run_command(self, words):
        """:!words - a command line for the shell."""
        if not words:
            self.say("what to run? :!git status, say", "error")
            return
        if re.search(FILE_WORD, words):
            if not self.path:
                self.say("% is this file's name, and it has none yet: :w NAME", "error")
                return
            words = re.sub(FILE_WORD, lambda m: quoted(self.path), words)
        self.to_run = (shell_command(words), words, self.folder())
        if self.modified:
            self.say("not saved yet: the command saw the file as it is on disk", "warn")

    def ran(self, code):
        """Back from a command: whether it did well, and whether it changed the file."""
        self.to_run = None
        if self.path and self.mtime and os.path.exists(self.path):
            try:
                changed = abs(os.path.getmtime(self.path) - self.mtime) > 0.001
            except OSError:
                changed = False
            if changed and not self.modified:       # (a formatter, say)
                self.edit("", True)
                self.say("%s was changed by the command: loaded again" % os.path.basename(self.path))
                return
            if changed:
                self.say("the file was changed on disk: :e! loads it, :w! saves over it", "warn")
                return
        if code:
            self.say("the command " + ending(code), "warn" if ending(code) == "stopped" else "error")

    def edit_settings(self, force):
        path = settings_file()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
        except OSError:
            pass                                    # (:w says what is wrong)
        self.edit(path, force)
        if self.path == os.path.abspath(path) and not os.path.exists(path):
            old = settings_text()
            self.lines = (old or SETTINGS_START).rstrip("\n").split("\n")
            self.hl_states, self.hl_valid = [None], 0
            self.say("your settings, taken over from settings.txt: :w keeps them here" if old else
                     "your settings: take the # off a line, then :w")

    def edit(self, path, force):
        if not path:
            if not self.path:
                self.say(":e needs a file's name", "error")
                return
            if self.modified and not force:
                self.say("not saved yet: :w first, or :e! throws the changes away", "error")
                return
            path = self.path
        elif self.modified and not force:
            self.say("not saved yet: :w first, or :e! %s throws the changes away" % path, "error")
            return
        full = os.path.abspath(os.path.join(os.path.dirname(self.path) if self.path else os.getcwd(),
                                            os.path.expanduser(path)))
        try:
            other = Editor(full, rows=self.rows, cols=self.cols)
        except (OSError, ValueError) as exc:
            self.say("could not open %s: %s" % (path, exc), "error")
            return
        keep_place(self.path, self.r, self.c)
        history, search, reg = self.history, self.search, self.reg
        code, jumps = self.code, self.jumps
        self.__dict__.update(other.__dict__)
        self.history, self.search, self.reg = history, search, reg
        self.code, self.jumps = code, jumps
        self.load_settings()
        trouble = self.msg if self.msg[1] == "error" else None
        place = read_places().get(self.path)
        if place:
            self.r, self.c = place
            self.clamp()
            self.top = max(0, self.r - self.text_rows() // 2)
        self.say("%s · %d lines" % (self.display_name(), len(self.lines)))
        self.msg = trouble or self.msg

    def put_in_order(self, path):
        """The text through its formatter: (its name, False), or (why not, True).
        One change, for u; the cursor stays on its word."""
        lang = self.lang.name if self.lang.name != "text" else lang_of(path, self.lines[0])
        cmd, how = formatter(path, lang)
        if not cmd:
            return how, True
        lines, ends, wrong = formatted(cmd, self.lines, os.path.dirname(path))
        if wrong:
            return "%s: %s" % (how, wrong), True
        if lines != self.lines:
            inside = self.in_change
            self.begin()
            first = next((i for i, (a, b) in enumerate(zip(lines, self.lines)) if a != b), min(len(lines), len(self.lines)))
            r, c = moved_to(self.lines, lines, self.r, self.c)
            self.top = max(0, self.top + r - self.r)
            self.lines, self.r, self.c, self.menu, self.anchor = lines, r, c, None, None
            self.changed(first)
            if any(x[:1] in (" ", "\t") and x.strip() for x in lines[:5000]):
                self.indent = detect_indent(lines)
            if self.mode in ("visual", "vline"):
                self.mode = "normal"
            if not inside:
                self.end()
            self.clamp()
            self.set_want()
        if ends != self.final:
            self.final = ends
        return how, False

    def write(self, path=None, force=False):
        """Save; True when it was."""
        target = os.path.abspath(os.path.join(os.path.dirname(self.path) if self.path else os.getcwd(),
                                              os.path.expanduser(path))) if path else self.path
        if not target:
            self.say("no name yet: :w NAME saves it as NAME", "error")
            return False
        same = target == self.path
        if same and self.mtime and os.path.exists(target) and not force:
            try:
                if abs(os.path.getmtime(target) - self.mtime) > 0.001:
                    self.say("%s was changed on disk since it was opened: :w! saves over it, :e! loads it" %
                             os.path.basename(target), "error")
                    return False
            except OSError:
                pass
        order = ""
        if (same or not self.path) and (self.format or (self.format is None and
                                                        read_extensions()[4].get(ext_of(target), "off") != "off")):
            how, wrong = self.put_in_order(target)
            if not wrong:
                order = " · formatted (%s)" % how
            elif not how.startswith(("no formatter for", "your settings turn")):
                order = " · not formatted: " + how
        try:
            size = save_text(target, self.lines, self.eol, self.final, self.bom)
        except OSError as exc:
            self.say("could not save: %s" % (exc.strerror or exc), "error")
            return False
        if same or not self.path:
            self.path = target
            self.saved_version = self.version
            self.mtime = os.path.getmtime(target)
            self.readonly = False
            if self.lang.name == "text":
                self.lang = LANGS[lang_of(target, self.lines[0])]
                self.hl_states, self.hl_valid = [None], 0
        self.say("saved %s · %d lines · %s" % (os.path.basename(target), len(self.lines), human(size)) + order,
                 "warn" if "not formatted" in order else "info")
        if target == os.path.abspath(settings_file()):
            self.load_settings()
        return True

    def ask_quit(self):
        if not self.modified:
            self.quit = True
            return
        self.confirm = "quit"
        self.confirm_at = time.monotonic()

    def confirm_key(self, k):
        if k in ("enter", "y", "Y") and time.monotonic() - self.confirm_at < 0.3:
            return                                  # (a double press or a paste is no yes)
        self.confirm = None
        if k in ("y", "Y", "enter"):
            self.quit = True
        elif k in ("w", "W"):
            if self.write():
                self.quit = True
        else:
            self.say("still here", "info")

    def open_help(self, find=""):
        self.help_top, self.help_find, self.help_typing = 0, find.strip(), False

    def help_type(self, k):
        """A key while the words to look for are typed; False when it is not one for them."""
        text = self.help_find
        if isinstance(k, tuple) and k[0] == "paste":
            text += k[1].split("\n")[0]
        elif is_char(k):
            text += k
        elif k == "space":
            text += " "
        elif k == "backspace":
            self.help_typing = bool(text)
            text = text[:-1]
        elif k == "ctrl-u":
            text = ""
        elif k == "ctrl-w":
            text = re.sub(r"\S+\s*$", "", text)
        elif k in ("esc", "ctrl-c"):
            text, self.help_typing = "", False
        elif k == "enter":
            self.help_typing = False
        else:
            return False
        self.help_find, self.help_top = text, 0
        return True

    def help_key(self, k):
        if self.help_typing and self.help_type(k):
            return
        page = self.text_rows()
        steps = {"j": 1, "down": 1, "k": -1, "up": -1, "space": page - 1, "pgdn": page - 1, "ctrl-f": page - 1,
                 "ctrl-d": page // 2, "b": -(page - 1), "pgup": -(page - 1), "ctrl-b": -(page - 1),
                 "ctrl-u": -(page // 2)}
        if isinstance(k, tuple):
            if k[0] == "mouse" and k[1] in ("wheel-up", "wheel-down"):
                self.help_top += 3 if k[1] == "wheel-down" else -3
            else:
                return
        elif k in steps:
            self.help_top += steps[k]
        elif k in ("g", "home"):
            self.help_top = 0
        elif k in ("G", "end"):
            self.help_top = 10 ** 6
        elif k == "/":
            self.help_find, self.help_top, self.help_typing = "", 0, True
            return
        elif k == "esc" and self.help_find:         # (first the whole list again, then out)
            self.help_find, self.help_top = "", 0
            return
        else:
            self.help_top = None
            return
        self.help_top = max(0, min(self.help_top, max(0, len(self.help_lines()) - page)))

    # -------------------------------------------------------- mouse ---

    def mouse_key(self, k):
        _, kind, y, x = k
        if kind in ("wheel-up", "wheel-down"):
            for _ in range(3):
                self.scroll("ctrl-e" if kind == "wheel-down" else "ctrl-y")
            return
        row = y - 2
        if not 0 <= row < len(self.screen_map):
            return
        r, start, room = self.screen_map[row]
        if r is None:
            return
        d = start + max(0, x - 1 - self.gutter - room)
        c = col_at(self.lines[r], d, self.ts)
        if kind == "press":
            if self.mode in ("visual", "vline"):
                self.leave_visual()
            if self.mode in ("command", "search"):
                return
            self.r, self.c = r, c
            self.press_at = (r, c)
        elif kind == "release":
            self.press_at = None
        elif kind == "drag" and self.press_at and self.press_at[0] < len(self.lines) and \
                self.mode in ("normal", "visual", "vline"):
            if self.mode == "normal":
                self.mode, self.anchor = "visual", self.press_at
            self.r, self.c = r, c
        self.clamp()
        self.set_want()

    # ------------------------------------------------------- the view ---

    def text_rows(self):
        return max(1, self.rows - 2)

    def text_width(self):
        return max(10, self.cols - self.gutter_width() - 1)

    def gutter_width(self):
        if not (self.number or self.relative):
            return 2
        return max(3, len(str(len(self.lines)))) + 3

    def states_to(self, r):
        """The highlighter's state at the start of line r (worked out from
        the last line it knows, and kept)."""
        lang = self.lang
        states = self.hl_states
        if len(states) > r:
            return states[r]
        state = states[-1]
        i = len(states) - 1
        while i < r:
            line = self.lines[i]
            if state is None and lang.markup is None and not (lang.delims and any(d in line for d in lang.delims)):
                pass
            elif lang.markup == "diff":
                state = None
            elif lang.markup == "md" and state is None and "```" not in line and "~~~" not in line:
                pass
            elif lang.markup == "html" and state is None and "<" not in line:
                pass
            else:
                state = highlight(lang, line, state)[1]
            states.append(state)
            i += 1
        self.hl_valid = len(states) - 1
        return state

    def wrap_cells(self, cells_, indent_w, width):
        n = len(cells_)
        if not self.wrap or n <= width:
            return [(0, n, 0)]
        lead = indent_w if indent_w < width // 2 else 0
        out, start = [], 0
        while start < n:
            room = width if not out else width - lead
            if start + room >= n:
                out.append((start, n, 0 if not out else lead))
                break
            end = start + room
            cut = None
            for j in range(end, start + room // 3, -1):
                if cells_[j - 1][0] == " ":
                    cut = j
                    break
            if cut is None:
                cut = end
                while cut > start + 1 and cells_[cut][0] == "":
                    cut -= 1
            out.append((start, cut, 0 if not out else lead))
            start = cut
        return out

    def line_cells(self, r, fg, bg):
        """Line r as screen cells [char, fg, bg]; where each character starts."""
        line = self.lines[r]
        out, starts, d, ts = [], [], 0, self.ts
        for i, ch in enumerate(line):
            starts.append(d)
            f, b = fg[i], bg[i]
            if ch == "\t":
                w = ts - d % ts
                out += [[" ", f, b] for _ in range(w)]
            elif ord(ch) < 32 or ord(ch) == 127:
                w = 2
                out += [["^", "ctrl", b], [chr((ord(ch) + 64) % 128), "ctrl", b]]
            else:
                w = width_of(ch)
                if w == 0:
                    if out:
                        out[-1][0] += ch
                    continue
                if 0xD800 <= ord(ch) <= 0xDFFF:
                    out.append(["?", "ctrl", b])
                    w = 1
                else:
                    out.append([ch, f, b])
                    if w == 2:
                        out.append(["", f, b])
            d += w
        starts.append(d)
        return out, starts

    def overlays(self, r, line):
        """The backgrounds of line r: what is selected, found, matched, copied."""
        bg = [None] * len(line)

        def mark(s, e, kind):
            for i in range(max(0, s), min(len(line), e)):
                bg[i] = kind
        pattern = self.line_text if self.mode == "search" else (self.search if self.hl_search else None)
        if pattern:
            rx = self.compile(pattern)
            if rx:
                for m in rx.finditer(line):
                    if m.end() > m.start():
                        here = self.mode == "search" and (r, m.start()) == (self.r, self.c)
                        mark(m.start(), m.end(), "cur" if here else "match")
        if self.mode in ("normal", "insert") and self.bracket:
            for br, bc in self.bracket:
                if br == r:
                    mark(bc, bc + 1, "bracket")
        if self.flash and time.monotonic() < self.flash[1]:
            r1, c1, r2, c2, linewise = self.flash[0]
            if r1 <= r <= r2:
                s = 0 if linewise or r > r1 else c1
                e = len(line) if linewise or r < r2 else c2
                mark(s, e, "flash")
        if self.mode in ("visual", "vline") and self.anchor:
            r1, c1, r2, c2, linewise = self.selection()
            last = r2 if (linewise or c2 > 0 or r1 == r2) else r2 - 1
            if r1 <= r <= last:
                s = 0 if linewise or r > r1 else c1
                e = len(line) if linewise or r < r2 else c2
                mark(s, max(e, s + 1) if not line else e, "sel")
        return bg

    def paint(self, cells_, line_bg, width):
        out, cur, used = [], None, 0
        for ch, f, b in cells_:
            if ch == "":
                continue
            style = (f, b or line_bg)
            if style != cur:
                under = "4" if f and f[-1] == "~" else ""           # (a problem: underlined)
                out.append(sgr(FG.get(f.rstrip("~"), "") if f else "", under, BG.get(style[1], "") if style[1] else ""))
                cur = style
            out.append(ch)
            used += width_of(ch[0]) if ch else 0
        if line_bg and used < width:
            out.append(sgr(BG[line_bg]) + " " * (width - used))
        return "".join(out) + OFF

    def view_lines(self):
        """The text rows: what each screen row shows, and where the cursor is."""
        rows, width = self.text_rows(), self.text_width()
        gw = self.gutter_width()
        out, smap, cursor = [], [], None
        wrong = self.problems_by_row()
        marks = {}
        for p in self.problems():
            marks.setdefault(p[0], []).append(p)
        r = self.top
        self.bracket = None
        if self.mode in ("normal", "insert"):
            line = self.lines[self.r]
            at = self.c if self.c < len(line) and line[self.c:self.c + 1] in "()[]{}" else \
                self.c - 1 if self.mode == "insert" and self.c and line[self.c - 1] in "()[]{}" else None
            if at is not None:
                got = self.match_bracket(self.r, at)
                if got:
                    self.bracket = [(self.r, at), got]
        while len(out) < rows:
            if r >= len(self.lines):
                out.append(sgr(UI["num"]) + " " * (gw - 3) + "~" + OFF)
                smap.append((None, 0, 0))
                r += 1
                continue
            line = self.lines[r]
            state = self.states_to(r)
            spans, nxt = highlight(self.lang, line, state)
            if len(self.hl_states) == r + 1:
                self.hl_states.append(nxt)
            fg = [None] * len(line)
            for s, e, style in spans:
                for i in range(s, min(e, len(line))):
                    fg[i] = style
            bg = self.overlays(r, line)
            cells_, starts = self.line_cells(r, fg, bg)
            # faint guides down the indentation, dots for spaces left at the end
            nb = len(line) - len(line.lstrip(" \t"))
            if self.list and line.strip() and self.lang.name not in PROSE and fg[nb] not in ("str", "com") \
                    and (nb == 0 or fg[0] not in ("str", "com")):
                unit = self.ts if self.indent == "\t" else len(self.indent)
                for col in range(unit, starts[nb], unit):
                    if col < len(cells_) and cells_[col][0] == " " and not cells_[col][2]:
                        cells_[col][0], cells_[col][1] = "│", "guide"
            if self.list and not (self.mode == "insert" and r == self.r):
                end = len(line.rstrip(" \t"))
                if end < len(line) and line.strip():
                    for i in range(end, len(line)):
                        for col in range(starts[i], starts[i + 1]):
                            cells_[col][0], cells_[col][1] = ("·" if col == starts[i] else " "), "trail"
            writing = self.mode == "insert" and r == self.r         # (not while you are at it)
            if r in wrong and not writing:
                for p in marks[r]:
                    a = from16(line, p[1])
                    b = from16(line, p[3]) if p[2] == r else len(line)
                    for col in range(starts[min(a, max(0, len(line) - 1))] if line else 0, starts[max(b, min(a + 1, len(line)))]):
                        cells_[col][1] = (cells_[col][1] or "").rstrip("~") + "~"
            here = r == self.r
            line_bg = "line" if here and self.mode != "vline" else None
            ind_w = starts[nb] if nb < len(starts) else 0
            if self.wrap:
                segs = self.wrap_cells(cells_, ind_w, width)
            else:
                segs = [(self.left, self.left + width, 0)]
            for k, (s, e, lead) in enumerate(segs):
                if len(out) >= rows:
                    break
                if k == 0:
                    num = self.gutter_text(r, gw, wrong.get(r))
                else:
                    num = " " * gw
                piece = cells_[s:e]
                more = (not self.wrap) and len(cells_) > e
                room = width - lead - len(piece) - 4
                if r in wrong and not writing and k == len(segs) - 1 and not more and room > 12 and (piece or not cells_):
                    kind = PROBLEM[wrong[r][4]]
                    piece = piece + [[ch, kind, None] for ch in "  ● "]
                    for ch in fit(self.problem_text(wrong[r]), room):
                        piece += [[ch, kind, None]] + ([["", kind, None]] if width_of(ch) == 2 else [])
                body = (sgr(BG[line_bg]) + " " * lead if lead and line_bg else " " * lead) + \
                    self.paint(piece, line_bg, width - lead - (1 if more else 0))
                if more:
                    body += sgr(FG["more"], BG[line_bg] if line_bg else "") + "›" + OFF
                out.append(num + body)
                smap.append((r, s, lead))
                if here and cursor is None:
                    d = starts[min(self.c, len(line))] if line else 0
                    last_seg = k == len(segs) - 1
                    if s <= d < e or (last_seg and d >= s) or (not self.wrap):
                        cursor = (len(out), gw + lead + (d - s) + 1)
            r += 1
        self.screen_map, self.gutter = smap, gw
        return out, cursor

    def gutter_text(self, r, gw, problem=None):
        mark = sgr(FG[PROBLEM[problem[4]]]) + "●" + OFF + " " if problem else "  "
        if not (self.number or self.relative):
            return mark + " " * (gw - 2)
        here = r == self.r
        n = abs(r - self.r) if self.relative and not here else r + 1
        style = UI["num-here"] if here else UI["num"]
        return sgr(style) + str(n).rjust(gw - 2) + OFF + mark

    def keep_in_view(self):
        """The view moved so that the cursor is in it, a few lines from its edges."""
        self.clamp()
        rows = self.text_rows()
        so = min(3, (rows - 1) // 2)
        last = len(self.lines) - 1
        if self.r < self.top + so:
            self.top = max(0, self.r - so)
        if not self.wrap:
            if self.r > self.top + rows - 1 - so:
                self.top = min(max(0, last - rows + 1 + so), self.r - (rows - 1 - so))
                self.top = max(0, min(self.top, self.r))
            width = self.text_width()
            d = dcols(self.lines[self.r], self.ts)[min(self.c, len(self.lines[self.r]))]
            if d < self.left:
                self.left = max(0, d - 8)
            elif d >= self.left + width - 2:
                self.left = d - width + 10
            return
        width = self.text_width()

        def rows_of(r):
            line = self.lines[r]
            n = cells(line.replace("\t", " " * self.ts))
            if n <= width:
                return 1
            ind = len(line) - len(line.lstrip(" \t"))
            return len(self.wrap_cells([[ch, None, None] for ch in line.expandtabs(self.ts)], ind, width))
        if self.top >= self.r:
            return
        # Up from the cursor till the screen is full: a jump to the end of a
        # long file measures a screen of lines, not all of them.
        top, used = self.r, sum(rows_of(r) for r in range(self.r, min(last, self.r + so) + 1))
        while top > self.top:
            used += rows_of(top - 1)
            if used > rows:
                break
            top -= 1
        self.top = top

    def help_found(self):
        """(the entries of KEYS with every word looked for, what to light in
        them or None). A word is the start of one there; a single character
        is a key: u finds undo, and not every word with a u."""
        words = self.help_find.split()
        tests = [re.compile((r"(?<![^\W_])" if w[0].isalnum() else "") + re.escape(w), re.I) for w in words if len(w) > 1]
        chars = [w for w in words if len(w) == 1]
        found = [e for e in KEYS if all(t.search(" ".join(e)) for t in tests) and all(c in e[1].split() for c in chars)]
        return found, re.compile("|".join(t.pattern for t in tests), re.I) if tests else None

    def help_lines(self):
        """The ? list: a group's name at the left, its keys beside it in as
        many columns as fit."""
        found, light = self.help_found()
        if not found:
            return ["", "  " + ui("warn", "no key here for: " + self.help_find)]
        groups = {}
        for group, key, what in found:
            groups.setdefault(group, []).append((key, what))
        left, kw, ww = 11, max(cells(k) for _, k, _ in KEYS), max(cells(w) for _, _, w in KEYS)
        per = max(1, (self.cols - left + 2) // (kw + ww + 4))
        ww = max(12, min(ww, self.cols - left - kw - 2))
        out = []
        for group, items in groups.items():
            rows = (len(items) + per - 1) // per
            for i in range(rows):
                texts = [(key, textwrap.wrap(what, ww)) for key, what in items[i::rows]]
                for n in range(max(len(t) for _, t in texts)):      # (more than one: a narrow window)
                    line = " " + ui("section", (group if i == n == 0 else "").ljust(left - 1))
                    for key, t in texts:
                        what = t[n] if n < len(t) else ""
                        lit = light.sub(lambda m: sgr(BG["match"]) + m.group() + OFF, what) if light else what
                        line += ui("key", (key if n == 0 else "").ljust(kw)) + "  " + lit + " " * (ww - cells(what) + 2)
                    out.append(line)
        return out

    def panel(self, title, items, width, lit=None, room=None):
        """The box over the text: a title, then each key and what it does,
        the keys in a column of their own, in as many columns as fit. lit:
        the one chosen, kept in sight when only room rows show."""
        if not items:
            return []
        kw = max(cells(k) for k, _ in items)
        ww = min(38, max(cells(w) for _, w in items))
        cw = kw + 2 + ww + 4
        per = max(1, min(len(items), (width - 2) // cw))
        rows = (len(items) + per - 1) // per
        bg = sgr(UI["panel"])
        lines = [sgr(UI["panel-title"]) + fit(" " + title, width).ljust(width) + OFF]
        top = max(0, lit % rows - room + 2) if lit is not None and room else 0
        for i in range(top, rows):
            line, used = bg + "  ", 2
            for j in range(per):
                k = j * rows + i
                if k >= len(items):
                    break
                key, what = items[k]
                what = fit(what, min(ww, width - used - kw - 3))
                pad = (cw if j < per - 1 else 0) - kw - 2 - cells(what)
                if k == lit:
                    line += sgr(UI["PICKED"]) + key.ljust(kw) + "  " + what + OFF + bg + " " * max(0, pad)
                else:
                    line += sgr(UI["panel-key"]) + key.ljust(kw) + "  " + sgr(UI["panel-word"]) + what + bg + \
                        " " * max(0, pad)
                used += kw + 2 + cells(what) + max(0, pad)
            lines.append(line + " " * max(0, width - used) + OFF)
        return lines

    def waiting_panel(self, now):
        """What can follow the keys typed so far, once you stop on them."""
        if not self.pending or now - self.last_key_at < 0.4:
            return None
        keys = [k for k in self.pending if not (is_char(k) and k.isdigit())]
        if not keys:
            return None
        text = "".join(k if is_char(k) else "" for k in keys)
        if text in OPERATORS:
            return "%s · %s what?" % (text, OP_NAMES[text]), NEXT["op"] + [(text[-1] if text in "dcy<>" else
                                                                         text, "the line")]
        if len(text) >= 2 and text[:-1] in OPERATORS and text[-1] in "ia":
            return "%s · %s %s what?" % (text, OP_NAMES[text[:-1]], "inside" if text[-1] == "i" else "around"), \
                NEXT["obj"]
        if len(text) >= 2 and text[:2] in ("gu", "gU", "g~") and text[2:] in ("i", "a"):
            return text, NEXT["obj"]
        if text in ("g", "z", "Z", "]", "["):
            return text + " · then", NEXT[text]
        if text[-1:] in CHAR_WAIT:
            return text + " · " + CHAR_WAIT[text[-1]], []
        if self.mode in ("visual", "vline") and text in ("i", "a"):
            return "select %s what?" % ("inside" if text == "i" else "around"), NEXT["obj"]
        return None

    def hints(self):
        """The keys worth knowing in this mode, for the bottom line."""
        if self.mode == "insert":
            pairs = [("tab", "pick"), ("enter", "take it"), ("esc", "done")] if self.menu else \
                [("esc", "done"), ("ctrl-s", "save"), ("tab", "indent")]
        elif self.mode in ("visual", "vline"):
            pairs = [("d", "delete"), ("y", "copy"), ("c", "change"), ("> <", "indent"), ("o", "other end")]
        elif self.mode == "search":
            pairs = [("enter", "stay there"), ("esc", "back"), ("↑ ↓", "earlier searches")]
        elif self.mode == "command":
            pairs = [("enter", "do it"), ("↑ ↓", "choose"), ("tab", "complete"), ("esc", "back")]
        else:
            pairs = [("i", "write"), ("v", "select"), ("u", "undo"), ("ctrl-s", "save"), (":q", "leave")]
        return pairs + [("?", "keys")] if self.mode in ("normal", "visual", "vline") else pairs

    def display_name(self):
        if not self.path:
            return "(no name)"
        home = os.path.expanduser("~")
        p = self.path
        return "~" + p[len(home):] if p.startswith(home + os.sep) else p

    def top_line(self, width):
        """ve · the folder, the file's name (● when changed) ... its language,
        line ends and indentation at the right; narrow, those go first, then
        the folder, then the name is cut."""
        name = self.display_name()
        folder, base = os.path.split(name) if self.path else ("", name)
        if folder and not folder.endswith(os.sep):
            folder += os.sep
        flags = (" " + ui("dot", "●") if self.modified else "") + (" " + ui("warn", "read-only") if self.readonly else "")
        found = [p[4] for p in self.problems()]
        said = ["%d %s%s" % (n, word, "" if n == 1 else "s") for n, word in (
            (found.count(1), "error"), (found.count(2), "warning")) if n]
        if self.code and self.code.server and not self.code.server.ready:
            said = [self.code.server.name + " is starting"]
        rights = said + [self.lang.name, "CRLF" if self.eol == "\r\n" else "LF",
                  "tabs" if self.indent == "\t" else "%d spaces" % len(self.indent)]
        fixed = cells(" ve · ") + cells(flags) + 1
        while rights and fixed + cells(base) + cells(" · ".join(rights)) + 2 > width:
            rights.pop()
        right = " · ".join(rights)
        room = width - fixed - (cells(right) + 2 if right else 0)
        base = fit(base, max(1, room))
        room -= cells(base)
        if cells(folder) > room:
            folder = "…" + fit_left(folder, room - 1) if room > 2 else ""
        text = ui("tool", " ve") + ui("dim", " · " + folder) + ui("name", base) + flags
        pad = max(1, width - cells(text) - cells(right) - 1)
        return text + " " * pad + ui("right", right) + (" " if right else "")

    def bottom_line(self, width):
        if self.confirm:
            return ui("LEAVE?", " LEAVE? ") + " " + ui("warn", "not saved - leave anyway?") + "  " + \
                ui("key", "y") + ui("word", " leave  ") + ui("key", "w") + ui("word", " save and leave  ") + \
                ui("key", "n") + ui("word", " stay")
        if self.help_top is not None:
            left = ui("KEYS", " KEYS ") + " "
            if self.help_typing or self.help_find:
                left += ui("pending", "/") + self.help_find + "  " + ui("dim", "%d of %d  " % (len(self.help_found()[0]), len(KEYS)))
            else:
                left += " " + ui("key", "/") + ui("word", " search  ")
            if self.help_typing:
                return left + ui("key", "enter") + ui("word", " keep  ") + ui("key", "esc") + ui("word", " whole list")
            return left + ui("key", "j k") + ui("word", " scroll  ") + ui("key", "esc") + \
                ui("word", " whole list" if self.help_find else " back")
        if self.mode in ("command", "search"):
            badge = ui("COMMAND" if self.mode == "command" else "SEARCH",
                       " COMMAND " if self.mode == "command" else " SEARCH ")
            return badge + " " + ui("pending", self.line_kind) + self.line_text
        names = {"normal": "NORMAL", "insert": "INSERT", "visual": "VISUAL", "vline": "V-LINE"}
        badge = ui(names[self.mode], " %s " % names[self.mode])
        pos = "%d:%d" % (self.r + 1, dcols(self.lines[self.r], self.ts)[min(self.c, len(self.lines[self.r]))] + 1)
        pct = "%d%%" % ((self.r + 1) * 100 // len(self.lines))
        if self.mode in ("visual", "vline") and self.anchor:
            r1, _, r2, c2, lw = self.selection()
            n = r2 - r1 + (1 if lw or c2 > 0 or r1 == r2 else 0)
            pos = "%d line%s selected · %s" % (n, "" if n == 1 else "s", pos)
        pend = "".join(k if is_char(k) else "<%s>" % k for k in self.pending)
        right = (ui("pending", pend) + "  " if pend else "") + ui("right", pos + " · " + pct)
        text, kind = self.msg
        if not text and self.mode == "normal" and not self.pending:
            p = self.problems_by_row().get(self.r)
            if p:
                text, kind = "● " + self.problem_text(p), PROBLEM[p[4]]
        room = width - cells(badge) - cells(right) - 2
        if text:
            middle = " " + ui(kind if kind in UI else "info", fit(text, max(1, room - 1)))
        else:
            pairs = self.hints()
            while True:                             # (narrow: from the middle; ? keys stays last)
                middle = " " + "  ".join(ui("key", k) + " " + ui("word", w) for k, w in pairs)
                if cells(middle) <= room:
                    break
                if len(pairs) <= 1:
                    middle = ""
                    break
                pairs = pairs[:-2] + pairs[-1:] if len(pairs) > 2 else pairs[1:]
        pad = max(1, width - cells(badge) - cells(middle) - cells(right) - 1)
        return badge + middle + " " * pad + right

    def render(self, rows=None, cols=None, now=None):
        """The screen: a string a row, and where the cursor goes (row, column,
        from 1; None to hide it), and its shape."""
        if rows:
            self.rows, self.cols = rows, cols
        now = time.monotonic() if now is None else now
        width = self.cols
        if self.rows < 4 or self.cols < 24:
            return ["ve: the window is too small"] + [""] * max(0, self.rows - 1), None, "block"
        top = self.top_line(width)
        if self.help_top is not None:
            body = self.help_lines()[self.help_top:self.help_top + self.text_rows()]
            body += [""] * (self.text_rows() - len(body))
            cursor = (self.rows, min(width, cells(" KEYS  /" + self.help_find) + 1)) if self.help_typing else None
            return [clip(row, width) for row in [top] + body + [self.bottom_line(width)]], cursor, "bar" if cursor else "block"
        self.keep_in_view()
        body, cursor = self.view_lines()
        panel = None
        waiting = self.waiting_panel(now)
        if waiting:
            panel = self.panel(waiting[0], waiting[1], width) if waiting[1] else \
                [sgr(UI["panel-title"]) + fit(" " + waiting[0] + " ", width).ljust(width) + OFF]
        elif self.mode == "command":
            hints = self.ex_hints()
            panel = self.panel(": commands" if not self.completing else ": files", hints, width,
                               self.lit_hint(), max(1, self.text_rows() - 2)) if hints else None
        elif self.popup:
            panel = self.popup_rows(width, max(3, self.text_rows() * 2 // 3))
        elif self.menu and self.menu["shown"] and cursor and self.mode == "insert":
            below, above = len(body) - cursor[0], cursor[0] - 1
            room = min(8, max(below, above), len(self.menu["shown"]))
            box, w = self.menu_box(width - 2, max(1, room))
            col = max(0, min(cursor[1] - 1 - cells(self.lines[self.r][self.menu["start"]:self.c]) - 1, width - w))
            first = cursor[0] if below >= len(box) else cursor[0] - 1 - len(box)
            for n, piece in enumerate(box):
                if 0 <= first + n < len(body):
                    body[first + n] = splice(body[first + n], col, piece, w)
        if panel:
            panel = panel[:max(1, self.text_rows() - 2)]
            low = cursor and cursor[0] > len(body) - len(panel)
            if low and self.mode != "command":
                body = panel + body[len(panel):]           # (the cursor's line stays in sight)
                if cursor[0] <= len(panel):
                    cursor = None
            else:
                body = body[:len(body) - len(panel)] + panel
                if low:
                    cursor = None
        screen = [clip(row, width) for row in [top] + body + [self.bottom_line(width)]]
        shape = "bar" if self.mode in ("insert", "command", "search") else "block"
        if self.mode in ("command", "search"):
            cursor = (self.rows, cells(" COMMAND " if self.mode == "command" else " SEARCH ") + 2 +
                      cells(self.line_text[:self.line_at]) + 1)
        elif cursor:
            cursor = (cursor[0] + 1, cursor[1])
        return screen, cursor, shape


def human(n):
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return ("%d %s" % (n, unit)) if unit == "bytes" else "%.1f %s" % (n, unit)
        n /= 1024.0


# ------------------------------------------------------------- terminal ---

WIN_SCAN = {"H": "up", "P": "down", "K": "left", "M": "right", "G": "home", "O": "end", "I": "pgup",
            "Q": "pgdn", "S": "delete", "R": "insert", "s": "ctrl-left", "t": "ctrl-right",
            "\x8d": "ctrl-up", "\x91": "ctrl-down", "w": "ctrl-home", "u": "ctrl-end", ";": "f1",
            "\x0f": "shift-tab", "\x94": "shift-tab"}


def win_key(ch, getch):
    """A key from what msvcrt.getwch gave (getch: the next character, for
    the two an arrow or the like comes as); None to skip."""
    if ch in ("\x00", "\xe0"):
        return WIN_SCAN.get(getch())
    o = ord(ch)
    if o < 32 or o == 127:
        if o in CONTROL:
            return CONTROL[o]
        return "ctrl-" + chr(96 + o)
    return ch


def win_burst(keys):
    """Several characters at once, more than a person types between two
    looks: a paste (Windows' console does not mark one). Not one key held
    down (all the same)."""
    plain = [k for k in keys if is_char(k) or k in ("enter", "tab")]
    if len(plain) == len(keys) and len(keys) >= 4 and len(set(keys)) > 1:
        return [("paste", "".join("\n" if k == "enter" else "\t" if k == "tab" else k for k in keys))]
    return keys


class PosixTerm:
    """The terminal raw (no echo, no signals, no flow control), keys by name."""

    def __init__(self):
        import termios
        self.termios = termios
        self.fd = sys.stdin.fileno()
        self.saved = termios.tcgetattr(self.fd)
        raw = termios.tcgetattr(self.fd)
        raw[0] &= ~(termios.IXON | termios.ICRNL | termios.INLCR | termios.IGNCR)
        raw[3] &= ~(termios.ICANON | termios.ECHO | termios.ISIG | termios.IEXTEN)
        raw[6][termios.VMIN], raw[6][termios.VTIME] = 1, 0
        termios.tcsetattr(self.fd, termios.TCSANOW, raw)
        self.dec = Decoder()

    def get(self, timeout):
        import select
        if not select.select([self.fd], [], [], timeout)[0]:
            return self.dec.feed(b"", final=True) if (self.dec.buf or self.dec.paste is not None) else []
        keys = self.dec.feed(os.read(self.fd, 65536))
        while self.dec.buf or self.dec.paste is not None:
            if select.select([self.fd], [], [], 0.2 if self.dec.paste is not None else 0.03)[0]:
                keys += self.dec.feed(os.read(self.fd, 65536))
            else:
                keys += self.dec.feed(b"", final=True)
                break
        return keys

    def close(self):
        self.termios.tcsetattr(self.fd, self.termios.TCSANOW, self.saved)


class WindowsTerm:
    """The Windows console: keys through msvcrt, ctrl-c a key (not a
    signal), escape codes on for drawing; every mode put back by close()."""

    def __init__(self):
        import ctypes
        import msvcrt
        self.msvcrt = msvcrt
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetStdHandle.restype = ctypes.c_void_p
        k.GetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        k.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.k, self.saved = k, []
        for which, on, off in ((-10, 0, 0x0001),                 # input: ENABLE_PROCESSED_INPUT off
                               (-11, 0x0004, 0)):                # output: VIRTUAL_TERMINAL_PROCESSING on
            h = k.GetStdHandle(which)
            mode = ctypes.c_uint32()
            if not k.GetConsoleMode(h, ctypes.byref(mode)):
                self.close()
                raise OSError("not a console")
            self.saved.append((h, mode.value))
            k.SetConsoleMode(h, (mode.value | on) & ~off)

    def get(self, timeout):
        end = time.time() + timeout
        while not self.msvcrt.kbhit():
            if time.time() >= end:
                return []
            time.sleep(0.01)
        out = []
        while self.msvcrt.kbhit():
            key = win_key(self.msvcrt.getwch(), self.msvcrt.getwch)
            if key:
                out.append(key)
        return win_burst(out)

    def close(self):
        for h, mode in self.saved:
            self.k.SetConsoleMode(h, mode)


# Opened from lsx: its bar (jobs, headlines, what is playing, the battery,
# the time) stays along the bottom. lsx writes it to the file LSX_BAR names.

BAR_BATTERY = {"good": "38;5;16;48;5;71", "mid": "38;5;16;48;5;178", "low": "38;5;16;48;5;167", "empty": "38;5;255;48;5;240"}


def read_bar(path):
    try:
        with open(path, encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) else None
    except (OSError, ValueError):
        return None


def bar_battery(battery, bolt):
    """The charge filled in over 8 cells, the percent inside, a nub at the end."""
    if not isinstance(battery, (list, tuple)) or not battery or not isinstance(battery[0], (int, float)):
        return ""
    pct = int(battery[0])
    full = max(0, min(8, int(pct / 100 * 8 + 0.5)))
    label = ((bolt if battery[1:2] == ["charging"] else "") + "%d%%" % pct).center(8)
    if NO_COLOR:
        return label.strip() + "   "
    kind = "low" if pct <= 20 else "mid" if pct <= 40 else "good"
    return sgr(BAR_BATTERY[kind]) + label[:full] + sgr(BAR_BATTERY["empty"]) + label[full:] + \
        sgr("38;5;240") + "\u258c" + OFF + "   "


def bar_line(data, width, clock, bolt=""):
    """lsx's bar as one row: the time always, then the battery, what is
    playing, the jobs and the headlines, as far as there is room."""
    def said(name):
        return "".join(ch for ch in str(data.get(name) or "") if ch.isprintable()).strip()
    right = bar_battery(data.get("battery"), bolt or "\u03df") + ui("name", clock) + " "
    if cells(right) > width - 1:
        right = ui("name", clock) + " "
    room = width - cells(right) - 1
    media = said("media")
    if media and room > 12:
        media = fit(media, min(room - 3, max(10, room // 2)))
        right = ui("info", media) + "   " + right
        room -= cells(media) + 3
    left = ""
    for name, style in (("left", "tool"), ("news", "dim")):
        text = said(name)
        if text and room > 8:
            text = fit(text, room - 2)
            left += ui(style, text) + "  "
            room -= cells(text) + 2
    return " " + left + " " * max(0, room) + right


SHAPES = {"block": E + "[2 q", "bar": E + "[6 q"}


def run(ed):
    """The editor full screen in this terminal till it quits; every mode
    put back after, whatever happens."""
    term = WindowsTerm() if WINDOWS else PosixTerm()
    out = sys.stdout
    try:
        out.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    hand_back = OFF + "%s" + E + "[?2004l" + E + "[0 q" + E + "[?25h" + E + "[?1049l"
    modes_on = E + "[?1049h" + E + "[?2004h"
    mouse_on = (E + "[?1000h" + E + "[?1002h" + E + "[?1006h") if not WINDOWS else E + "[?1007h"
    mouse_off = (E + "[?1006l" + E + "[?1002l" + E + "[?1000l") if not WINDOWS else E + "[?1007l"
    out.write(modes_on + (mouse_on if ed.mouse else ""))
    out.flush()
    last, mouse = [], ed.mouse
    bar_file, bar = os.environ.get("LSX_BAR"), {}
    ed.code = Code()
    try:
        while not ed.quit:
            size = shutil.get_terminal_size((80, 24))
            ed.code.tick(ed)
            if bar_file:
                bar = read_bar(bar_file) or bar         # (caught between two writes: the one before)
            if bar and size.lines >= 8:
                screen, cursor, shape = ed.render(size.lines - 1, size.columns)
                screen = screen + [bar_line(bar, size.columns, time.strftime("%H:%M:%S"), os.environ.get("LSX_BOLT", ""))]
            else:
                screen, cursor, shape = ed.render(size.lines, size.columns)
            parts = [E + "[?2026h" + E + "[?25l"]
            if len(last) != len(screen):
                parts.append(E + "[2J")
                last = []
            for n, row in enumerate(screen):
                if n >= len(last) or last[n] != row:
                    parts.append(E + "[%d;1H" % (n + 1) + row + OFF + E + "[K")
            if cursor:
                parts.append(E + "[%d;%dH" % cursor + SHAPES[shape] + E + "[?25h")
            parts.append(E + "[?2026l")
            out.write("".join(parts))
            out.flush()
            last = screen
            if ed.mouse != mouse:
                out.write(mouse_on if ed.mouse else mouse_off)
                mouse = ed.mouse
            waiting = ed.pending and time.monotonic() - ed.last_key_at < 0.45
            flashing = ed.flash and time.monotonic() < ed.flash[1] + 0.05
            for k in term.get(0.05 if (waiting or flashing or ed.code.busy) else 0.25):
                if k == "ctrl-l":
                    last = []
                    continue
                try:
                    ed.key(k)
                except Exception as exc:             # a bug in ve must not cost the text
                    ed.pending, ed.in_change = [], False
                    if ed.mode not in ("normal", "insert"):
                        ed.mode = "normal"
                    ed.clamp()
                    log_error()
                    ed.say("ve tripped over a bug (%s: %s) - your text is as it was; :w saves it" % (
                        type(exc).__name__, exc), "error")
                if ed.quit or ed.to_run:
                    break
            if ed.to_run:
                keep_place(ed.path, ed.r, ed.c)
                out.write(hand_back % mouse_off + ui("dim", ed.to_run[2]) + "\n" + ui("key", "$ ") + ui("name", ed.to_run[1]) + "\n")
                out.flush()
                term.close()                        # (after: closed, Windows' console may draw no colours)
                code = run_outside(ed.to_run)
                term = WindowsTerm() if WINDOWS else PosixTerm()
                wait_for_key(term, out, code)
                out.write(modes_on + (mouse_on if ed.mouse else ""))
                out.flush()
                last = []
                ed.ran(code)
    finally:
        keep_place(ed.path, ed.r, ed.c)
        out.write(hand_back % mouse_off)
        out.flush()
        term.close()
        ed.code.stop()


def ending(code):
    """How a command ended, in words; "" when it did well."""
    if code in (0xC000013A, 130, -signal.SIGINT):       # (Windows, a shell, a signal)
        return "stopped"
    return "ended with %s" % code if code else ""


def run_outside(job):
    """A command with the terminal to itself; its exit code, or what is
    wrong in words. ctrl-c is the command's: ve does not stop on it."""
    cmd, _, folder = job
    old = None
    try:
        old = signal.signal(signal.SIGINT, lambda *_: None)
        if THEN in cmd:
            first = cmd.index(THEN)
            code = subprocess.call(cmd[:first], cwd=folder)
            if code:
                return code
            cmd = cmd[first + 1:]
        return subprocess.call(cmd, cwd=folder)
    except OSError as exc:
        return exc.strerror or str(exc)
    finally:
        if old is not None:
            signal.signal(signal.SIGINT, old)


def wait_for_key(term, out, code):
    """What the command wrote stays till a key; keys typed while it ran do not count."""
    while term.get(0):
        pass
    how = ui("error", ending(code)) if code else ui("info", "done")
    out.write(OFF + "\n" + how + ui("dim", " · any key: back to ve") + " ")
    out.flush()
    while not term.get(0.25):
        pass
    out.write("\n")


def log_error():
    try:
        with open(os.path.join(cache_dir(), "errors.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + traceback.format_exc() + "\n")
    except OSError:
        pass


TUTOR = """\
# ve in five minutes

This page is for trying things: nothing here is saved.
Do each step where it stands. A wrong key? Press esc, then u to undo.

## 1. Moving

Press j to go down and k to go up. The arrows work too.
On a line, w goes to the next word and b back a word.
0 goes to the start of the line, $ to its end.
Now go down with j to step 2.

## 2. Writing

ve starts in NORMAL: keys are commands. i starts writing (INSERT, at the
bottom left), and esc is back to NORMAL.
Put the cursor on the X below, press x to delete it, then i, write your
name, and press esc.

My name is X

## 3. Deleting, and taking it back

dd deletes a line. Try it on the second of these:

keep this line
delete this line
keep this line too

u undoes it, and ctrl-r does it again.

## 4. A verb and how far

d deletes, c changes, y copies - then say how far: w a word, $ to the
end of the line. dw deletes a word.
Put the cursor on the first "very" and press dw twice:

This is a very very short line

i means inside: go inside the quotes, press ci" and write something else:

colour = "grey"

Not sure what can follow d? Press d and wait: ve shows it.

## 5. Copying

yy copies a line, p puts it below. Try it here:

copy me

v selects as you move, y copies what is selected, p puts it back.

## 6. Finding

/ searches: type /verb and press enter. n goes to the next one, N back.
esc stops lighting them.

## 7. Saving and leaving

ctrl-s or :w saves, :q leaves, :wq does both.
:q! leaves and throws away what you changed.

? shows every key, at any time; / there finds one by a word.
You are done: type :q! and press enter.
"""


def tutor(rows=24, cols=80):
    ed = Editor(lines=TUTOR.rstrip("\n").split("\n"), rows=rows, cols=cols)
    ed.lang, ed.wrap = LANGS["markdown"], True
    return ed


def parse_args(argv):
    """(path, line) from ve's arguments: FILE, FILE:12, +12 FILE."""
    path, line = None, None
    for a in argv:
        if re.fullmatch(r"\+\d+", a):
            line = int(a[1:])
        elif path is None:
            path = a
    if path and not os.path.exists(path):
        m = re.fullmatch(r"(.+?):(\d+)(?::\d+)?:?", path)
        if m and os.path.exists(m.group(1)):
            path, line = m.group(1), int(m.group(2))
    return path, line


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if argv and argv[0] in ("-V", "--version"):
        print("ve " + VERSION)
        return 0
    lesson = argv == ["--tutor"]
    if argv and argv[0] == "--":
        argv = argv[1:]                             # (what follows is a file, whatever it starts with)
    elif argv and argv[0].startswith("-") and not lesson:
        print("ve: no option %s (ve -h lists them; a file named so: ve -- %s)" % (argv[0], argv[0]), file=sys.stderr)
        return 2
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("ve needs a terminal to run in", file=sys.stderr)
        return 1
    path, line = (None, None) if lesson else parse_args(argv)
    if path and os.path.isdir(path):
        print("ve: %s is a folder; ve opens files" % path, file=sys.stderr)
        return 1
    try:
        size = shutil.get_terminal_size((80, 24))
        ed = tutor(size.lines, size.columns) if lesson else Editor(path, rows=size.lines, cols=size.columns)
    except (OSError, ValueError) as exc:
        print("ve: %s" % exc, file=sys.stderr)
        return 1
    if not lesson:
        ed.load_settings()
    if not path and not lesson and not ed.msg[0]:
        ed.say("an empty page · i to write · ? every key · new here? leave with :q, then ve --tutor")
    if line:
        ed.r = line - 1
    elif ed.path:
        place = read_places().get(ed.path)
        if place:
            ed.r, ed.c = place
    ed.clamp()
    ed.c = ed.first_nb(ed.r) if line else ed.c
    ed.top = max(0, ed.r - ed.text_rows() // 2)
    try:
        run(ed)
    except KeyboardInterrupt:
        pass
    except Exception:
        log_error()
        if ed.modified and ed.path:
            rescue = ed.path + ".ve-rescue"
            try:
                save_text(rescue, ed.lines, ed.eol, ed.final, ed.bom)
                print("ve stopped on a bug; your unsaved text is in %s" % rescue, file=sys.stderr)
            except OSError:
                print("ve stopped on a bug, and could not keep your text", file=sys.stderr)
        raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
