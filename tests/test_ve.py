"""ve's rules, without a terminal: keys go in as a person types them, the
text and the screen come out."""
import contextlib
import io
import os
import re
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ve  # noqa: E402

TMP = tempfile.mkdtemp(prefix="ve-test-")
BEFORE = {name: os.environ.get(name) for name in ("VE_PLACES", "VE_SETTINGS")}


def setUpModule():
    os.environ["VE_PLACES"] = os.path.join(TMP, "places.json")
    os.environ["VE_SETTINGS"] = os.path.join(TMP, "settings", "settings.yml")     # (never the user's own)
    ve.copy_to_clipboard = lambda text: None          # (never the real clipboard)


def tearDownModule():
    for name, value in BEFORE.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
    shutil.rmtree(TMP, ignore_errors=True)


KEY_RE = re.compile(r"<([a-z0-9-]+)>|(.)", re.S)


def typed(ed, keys):
    """Keys as written in Vim's help: dw, ci", <esc>, <ctrl-r>, <enter>."""
    for name, ch in KEY_RE.findall(keys):
        ed.key(name or ch)
    return ed


def editor(text, keys="", lang=None, rows=20, cols=80, at=None):
    ed = ve.Editor(lines=text.split("\n"), rows=rows, cols=cols)
    if lang:
        ed.lang = ve.LANGS[lang]
        ed.wrap = lang in ve.PROSE
    if at:
        ed.r, ed.c = at
    ed.render()
    return typed(ed, keys)


def text(ed):
    return "\n".join(ed.lines)


def plain(row):
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", row)


class Keys(unittest.TestCase):
    def feed(self, data, final=True):
        return ve.Decoder().feed(data, final)

    def test_arrows_and_named_keys(self):
        self.assertEqual(self.feed(b"\x1b[A\x1b[B\x1bOC\x1b[3~\x1b[5~\x1b[Z"),
                         ["up", "down", "right", "delete", "pgup", "shift-tab"])

    def test_modifiers(self):
        self.assertEqual(self.feed(b"\x1b[1;5D\x1b[1;2A"), ["ctrl-left", "shift-up"])

    def test_control_letters(self):
        self.assertEqual(self.feed(b"\x03\x13\r\t\x7f\x17"), ["ctrl-c", "ctrl-s", "enter", "tab", "backspace", "ctrl-w"])

    def test_a_lone_esc_waits_for_the_rest_unless_none_comes(self):
        d = ve.Decoder()
        self.assertEqual(d.feed(b"\x1b"), [])
        self.assertEqual(d.feed(b"[A"), ["up"])
        self.assertEqual(d.feed(b"\x1b", final=True), ["esc"])

    def test_alt(self):
        self.assertEqual(self.feed(b"\x1bx"), ["alt-x"])

    def test_a_character_split_between_reads(self):
        d = ve.Decoder()
        data = "é→".encode()
        self.assertEqual(d.feed(data[:1]), [])
        self.assertEqual(d.feed(data[1:]), ["é", "→"])

    def test_a_paste_is_one_thing_whatever_is_in_it(self):
        d = ve.Decoder()
        self.assertEqual(d.feed(b"\x1b[200~a\x1b[Ab\r\n"), [])
        self.assertEqual(d.feed(b"c\x1b[201~x"), [("paste", "a\x1b[Ab\nc"), "x"])

    def test_mouse(self):
        self.assertEqual(self.feed(b"\x1b[<0;10;5M\x1b[<32;11;5M\x1b[<0;11;5m\x1b[<65;1;1M"),
                         [("mouse", "press", 5, 10), ("mouse", "drag", 5, 11), ("mouse", "release", 5, 11),
                          ("mouse", "wheel-down", 1, 1)])

    def test_windows_keys(self):
        self.assertEqual(ve.win_key("\xe0", lambda: "H"), "up")
        self.assertEqual(ve.win_key("\x03", None), "ctrl-c")
        self.assertEqual(ve.win_key("q", None), "q")

    def test_windows_marks_no_paste_so_a_burst_is_one(self):
        self.assertEqual(ve.win_burst(list("hello") + ["enter"]), [("paste", "hello\n")])
        self.assertEqual(ve.win_burst(["j", "j", "j", "j", "j"]), ["j"] * 5)       # a key held down
        self.assertEqual(ve.win_burst(["d", "w"]), ["d", "w"])


class Parsing(unittest.TestCase):
    def test_commands(self):
        self.assertEqual(ve.parse(["3", "d", "w"]), {"op": "d", "motion": ("w", None), "count": 3})
        self.assertEqual(ve.parse(["2", "d", "3", "w"])["count"], 6)
        self.assertEqual(ve.parse(["d", "i", "w"]), {"op": "d", "obj": ("i", "w"), "count": None})
        self.assertEqual(ve.parse(["d", "d"]), {"op": "d", "line": True, "count": None})
        self.assertEqual(ve.parse(["g", "U", "i", "w"])["op"], "gU")
        self.assertEqual(ve.parse(["g", "g"])["motion"], ("gg", None))
        self.assertEqual(ve.parse(["f", "x"])["motion"], ("f", "x"))

    def test_waiting_for_more(self):
        for keys in (["d"], ["d", "i"], ["g"], ["f"], ["3"], ["z"], ["c", "2"]):
            self.assertIsNone(ve.parse(keys), keys)

    def test_not_a_key(self):
        self.assertEqual(ve.parse(["Q"]), ve.BAD)
        self.assertEqual(ve.parse(["d", "Q"]), ve.BAD)


class Moving(unittest.TestCase):
    def test_words(self):
        ed = editor("one two.three\n  four")
        typed(ed, "w")
        self.assertEqual((ed.r, ed.c), (0, 4))
        typed(ed, "w")
        self.assertEqual((ed.r, ed.c), (0, 7))
        typed(ed, "ww")
        self.assertEqual((ed.r, ed.c), (1, 2))
        typed(ed, "b")
        self.assertEqual((ed.r, ed.c), (0, 8))
        typed(ed, "0e")
        self.assertEqual((ed.r, ed.c), (0, 2))
        typed(ed, "0W")
        self.assertEqual((ed.r, ed.c), (0, 4))

    def test_line_ends_and_finding(self):
        ed = editor("  a(b, c) d")
        typed(ed, "$")
        self.assertEqual(ed.c, 10)
        typed(ed, "^")
        self.assertEqual(ed.c, 2)
        typed(ed, "f,")
        self.assertEqual(ed.c, 5)
        typed(ed, "0tc")
        self.assertEqual(ed.c, 6)
        typed(ed, "F(")
        self.assertEqual(ed.c, 3)
        typed(ed, "%")
        self.assertEqual(ed.c, 8)
        typed(ed, "%")
        self.assertEqual(ed.c, 3)

    def test_semicolon_repeats_a_find(self):
        ed = editor("a-b-c-d")
        typed(ed, "f-;;")
        self.assertEqual(ed.c, 5)
        typed(ed, ",")
        self.assertEqual(ed.c, 3)

    def test_top_bottom_and_line_numbers(self):
        ed = editor("\n".join("line %d" % i for i in range(1, 51)))
        typed(ed, "G")
        self.assertEqual(ed.r, 49)
        typed(ed, "gg")
        self.assertEqual(ed.r, 0)
        typed(ed, "12G")
        self.assertEqual(ed.r, 11)
        typed(ed, ":30<enter>")
        self.assertEqual(ed.r, 29)
        typed(ed, ":$<enter>")
        self.assertEqual(ed.r, 49)

    def test_paragraphs(self):
        ed = editor("a\nb\n\nc\nd\n\ne")
        typed(ed, "}")
        self.assertEqual(ed.r, 2)
        typed(ed, "}")
        self.assertEqual(ed.r, 5)
        typed(ed, "{")
        self.assertEqual(ed.r, 2)

    def test_up_and_down_keep_the_column(self):
        ed = editor("abcdef\nab\nabcdef")
        typed(ed, "4lj")
        self.assertEqual(ed.c, 1)
        typed(ed, "j")
        self.assertEqual(ed.c, 4)

    def test_counts(self):
        ed = editor("\n".join(str(i) for i in range(10)))
        typed(ed, "3j")
        self.assertEqual(ed.r, 3)
        typed(ed, "2k")
        self.assertEqual(ed.r, 1)


class Changing(unittest.TestCase):
    def test_delete_a_word_stops_at_the_line_end(self):
        self.assertEqual(text(editor("one two\nthree", "wdw")), "one \nthree")

    def test_change_word_keeps_the_space(self):
        self.assertEqual(text(editor("one two", "cwsix<esc>")), "six two")

    def test_lines(self):
        ed = editor("a\nb\nc\nd", "j2dd")
        self.assertEqual(text(ed), "a\nd")
        typed(ed, "p")
        self.assertEqual(text(ed), "a\nd\nb\nc")
        typed(ed, "ggyyP")
        self.assertEqual(text(ed), "a\na\nd\nb\nc")

    def test_to_the_end_of_the_line(self):
        self.assertEqual(text(editor("abc def", "wD")), "abc ")
        self.assertEqual(text(editor("abc def", "wCx<esc>")), "abc x")

    def test_characters(self):
        self.assertEqual(text(editor("abcd", "x")), "bcd")
        self.assertEqual(text(editor("abcd", "$X")), "abd")
        self.assertEqual(text(editor("abcd", "rz")), "zbcd")
        self.assertEqual(text(editor("abcd", "3~")), "ABCd")

    def test_join(self):
        self.assertEqual(text(editor("a\n   b\nc", "J")), "a b\nc")
        self.assertEqual(text(editor("a\nb\nc", "3J")), "a b c")

    def test_indent(self):
        ed = editor("a\nb", ">>")
        self.assertEqual(text(ed), "    a\nb")
        typed(ed, "<<")
        self.assertEqual(text(ed), "a\nb")
        self.assertEqual(text(editor("a\nb\nc", ">j")), "    a\n    b\nc")

    def test_case(self):
        self.assertEqual(text(editor("hello world", "gUiw")), "HELLO world")
        self.assertEqual(text(editor("HELLO", "guu")), "hello")

    def test_undo_and_redo(self):
        ed = editor("one two", "dwdw")
        self.assertEqual(text(ed), "")
        typed(ed, "u")
        self.assertEqual(text(ed), "two")
        typed(ed, "u")
        self.assertEqual(text(ed), "one two")
        self.assertFalse(ed.modified)
        typed(ed, "<ctrl-r>")
        self.assertEqual(text(ed), "two")
        self.assertTrue(ed.modified)

    def test_a_whole_insert_is_one_undo(self):
        ed = editor("x", "ihello<enter>there<esc>")
        self.assertEqual(text(ed), "hello\ntherex")
        typed(ed, "u")
        self.assertEqual(text(ed), "x")

    def test_dot_repeats(self):
        self.assertEqual(text(editor("a b c d", "dw..")), "d")
        self.assertEqual(text(editor("foo bar", "ciwx<esc>w.")), "x x")
        self.assertEqual(text(editor("a\nb", "Ax<esc>j.")), "ax\nbx")
        self.assertEqual(text(editor("a\nb\nc", "ddj.")), "b")

    def test_paste_characters(self):
        self.assertEqual(text(editor("abc", "xp")), "bac")
        self.assertEqual(text(editor("abc", "ylP")), "aabc")


class AsNeovimDoes(unittest.TestCase):
    """Rules checked against Neovim's own answers to the same keys."""

    def test_dw_on_an_empty_line_takes_the_line(self):
        self.assertEqual(text(editor("a\n\nb", "jdw")), "a\nb")

    def test_dw_on_a_line_of_blanks_takes_the_blanks(self):
        self.assertEqual(text(editor("a\n  \nb", "jdw")), "a\n\nb")

    def test_db_at_a_lines_start_keeps_the_line_break(self):
        self.assertEqual(text(editor("ab cd\nx", "jdb")), "ab \nx")

    def test_a_delete_over_lines_with_only_blanks_left_takes_the_lines(self):
        self.assertEqual(text(editor("a\n\nb\nc", "jjd}")), "a\n")
        self.assertEqual(text(editor("a\nb\n\nc", "jjjd{")), "a\nb\nc")

    def test_paragraphs_end_only_at_empty_lines(self):
        ed = editor("a\n  \nb\n\nc", "}")
        self.assertEqual(ed.r, 3)

    def test_ge_stops_at_an_empty_line(self):
        ed = editor("ab\n\ncd", "G$ge")
        self.assertEqual((ed.r, ed.c), (1, 0))

    def test_cw_at_a_words_end_changes_that_character(self):
        self.assertEqual(text(editor("ab.cd", "lcwX<esc>")), "aX.cd")

    def test_Y_copies_to_the_end_of_the_line(self):
        ed = editor("abc def", "wY")
        self.assertEqual(ed.reg, (["def"], False))

    def test_the_column_is_kept(self):
        ed = editor("abcdef\nx\nabcdef", "4lG")
        self.assertEqual((ed.r, ed.c), (2, 4))
        typed(ed, "gg")
        self.assertEqual((ed.r, ed.c), (0, 4))
        self.assertEqual(editor("abcdef\nabcdef", "3ldd").c, 3)

    def test_r_enter_breaks_the_line(self):
        self.assertEqual(text(editor("    if x:", "fir<enter>")), "    \n    f x:")

    def test_a_count_before_dot_takes_the_place_of_the_old(self):
        self.assertEqual(text(editor("abcdef", "x3.")), "ef")
        self.assertEqual(text(editor("a b c d e f", "d2w3.")), "f")

    def test_enter_keeps_what_was_typed(self):
        self.assertEqual(text(editor("foo   bar", "fbi<enter><esc>")), "foo   \nbar")
        self.assertEqual(text(editor("  x", "A<enter><esc>")), "  x\n")

    def test_a_quotes_with_the_space_before_when_none_after(self):
        self.assertEqual(text(editor('f(a, "s")', 'fsda"')), "f(a,)")

    def test_aw_on_blanks_takes_the_word_after(self):
        self.assertEqual(text(editor("    y = 1", "daw")), " = 1")


class TextObjects(unittest.TestCase):
    def test_quotes(self):
        self.assertEqual(text(editor('say "hi there" now', 'fhci"yo<esc>')), 'say "yo" now')
        self.assertEqual(text(editor('say "hi" now', 'fhda"')), "say now")

    def test_brackets(self):
        self.assertEqual(text(editor("f(a, (b), c)", "fadi(")), "f()")
        self.assertEqual(text(editor("f(a, (b), c)", "fbdi(")), "f(a, (), c)")
        self.assertEqual(text(editor("f(a, b)", "fada(")), "f")

    def test_brackets_ahead_on_the_line(self):
        self.assertEqual(text(editor("call(x, y)", "ci(z<esc>")), "call(z)")

    def test_a_block_on_lines_of_its_own(self):
        ed = editor("if x {\n    a\n    b\n}", "jdi{")
        self.assertEqual(text(ed), "if x {\n}")

    def test_words_and_paragraphs(self):
        self.assertEqual(text(editor("one two three", "wdaw")), "one three")
        self.assertEqual(text(editor("a\nb\n\nc", "dap")), "c")

    def test_nothing_there_says_so(self):
        ed = editor("plain", "di(")
        self.assertEqual(text(ed), "plain")
        self.assertIn("no ( )", ed.msg[0])


class Selecting(unittest.TestCase):
    def test_characters(self):
        self.assertEqual(text(editor("abcdef", "lvlld")), "aef")

    def test_lines(self):
        ed = editor("a\nb\nc", "Vjy")
        self.assertEqual(ed.reg, (["a", "b"], True))
        typed(ed, "Gp")
        self.assertEqual(text(ed), "a\nb\nc\na\nb")

    def test_indent_and_case(self):
        self.assertEqual(text(editor("a\nb", "Vj>")), "    a\n    b")
        self.assertEqual(text(editor("abc", "vlU")), "ABc")

    def test_paste_over_a_selection(self):
        self.assertEqual(text(editor("one two", "yiwwviwp")), "one one")

    def test_objects_select(self):
        ed = editor('x = "hello"', "fevi\"")
        self.assertEqual(ed.selection()[:4], (0, 5, 0, 10))

    def test_gv_selects_again(self):
        ed = editor("abcdef", "vll<esc>0gv")
        self.assertEqual(ed.mode, "visual")
        self.assertEqual(ed.selection()[:4], (0, 0, 0, 3))

    def test_esc_leaves(self):
        ed = editor("abc", "v<esc>")
        self.assertEqual(ed.mode, "normal")


class Writing(unittest.TestCase):
    def test_enter_keeps_the_indentation_and_adds_one_after_an_opener(self):
        ed = editor("def f():", "A<enter>x", lang="python")
        self.assertEqual(text(ed), "def f():\n    x")

    def test_enter_between_brackets_puts_the_closer_on_its_own_line(self):
        ed = editor("f {}", "$i<enter>x", lang="javascript")
        self.assertEqual(text(ed), "f {\n    x\n}")

    def test_a_closer_goes_back_to_its_openers_indentation(self):
        ed = editor("if (a) {", "o}", lang="javascript")
        self.assertEqual(text(ed), "if (a) {\n}")

    def test_an_indent_left_unused_is_taken_away(self):
        ed = editor("def f():", "o<esc>", lang="python")
        self.assertEqual(text(ed), "def f():\n")

    def test_backspace_takes_away_an_indentation_step(self):
        ed = editor("    a\n        x", "j^i<backspace>")
        self.assertEqual(text(ed), "    a\n    x")

    def test_tab_goes_to_the_next_stop(self):
        self.assertEqual(text(editor("ab", "A<tab>")), "ab  ")

    def test_a_file_indented_with_tabs_gets_tabs(self):
        ed = editor("a {\n\tb\n}", "jo", lang="javascript")
        self.assertEqual(ed.indent, "\t")
        typed(ed, "x")
        self.assertEqual(ed.lines[2], "\tx")

    def test_rubbing_out(self):
        self.assertEqual(text(editor("", "ione two<ctrl-w>")), "one ")
        self.assertEqual(text(editor("", "i  one two<ctrl-u>")), "  ")

    def test_a_paste_goes_in_as_it_is(self):
        ed = editor("", "i")
        ed.key(("paste", "if a:\n  b"))
        self.assertEqual(text(ed), "if a:\n  b")

    def test_arrows_move_while_writing(self):
        ed = editor("ab\ncd", "i<down><right>x")
        self.assertEqual(text(ed), "ab\ncxd")


class Searching(unittest.TestCase):
    def test_search_and_go_on(self):
        ed = editor("foo\nbar foo\nfoo bar", "/bar<enter>")
        self.assertEqual((ed.r, ed.c), (1, 0))
        self.assertIn("1 of 2", ed.msg[0])
        typed(ed, "n")
        self.assertEqual((ed.r, ed.c), (2, 4))
        typed(ed, "n")
        self.assertEqual((ed.r, ed.c), (1, 0))
        self.assertIn("went round", ed.msg[0])
        typed(ed, "N")
        self.assertEqual((ed.r, ed.c), (2, 4))

    def test_the_cursor_follows_as_you_type(self):
        ed = editor("abc\nxyz\nxya", "/xy")
        self.assertEqual((ed.r, ed.c), (1, 0))
        typed(ed, "a")
        self.assertEqual(ed.r, 2)
        typed(ed, "<esc>")
        self.assertEqual((ed.r, ed.c), (0, 0))

    def test_any_case_until_a_capital(self):
        ed = editor("x\nFoo\nfoo", "/foo<enter>")
        self.assertEqual(ed.r, 1)
        ed = editor("x\nfoo\nFoo", "/Foo<enter>")
        self.assertEqual(ed.r, 2)

    def test_the_word_under_the_cursor(self):
        ed = editor("ab abc ab", "*")
        self.assertEqual(ed.c, 7)

    def test_not_found(self):
        ed = editor("abc", "/zzz<enter>")
        self.assertEqual(ed.msg[1], "error")
        self.assertEqual((ed.r, ed.c), (0, 0))


class Commands(unittest.TestCase):
    def test_replace(self):
        self.assertEqual(text(editor("a a\na", ":s/a/b/<enter>")), "b a\na")
        self.assertEqual(text(editor("a a\na", ":%s/a/b/g<enter>")), "b b\nb")
        self.assertEqual(text(editor("ab", r":s/(a)(b)/\2\1&/<enter>")), "baab")

    def test_replace_in_a_selection(self):
        self.assertEqual(text(editor("a\na\na", "Vj:s/a/b/<enter>")), "b\nb\na")

    def test_sort_and_delete(self):
        self.assertEqual(text(editor("c\na\nb", ":sort<enter>")), "a\nb\nc")
        self.assertEqual(text(editor("a\nb\nc", ":2,3d<enter>")), "a")

    def test_settings(self):
        ed = editor("x", ":set wrap ts=8<enter>")
        self.assertTrue(ed.wrap)
        self.assertEqual(ed.ts, 8)
        typed(ed, ":set nowrap<enter>")
        self.assertFalse(ed.wrap)
        typed(ed, ":set bogus<enter>")
        self.assertEqual(ed.msg[1], "error")

    def test_not_a_command(self):
        ed = editor("x", ":frob<enter>")
        self.assertIn("not a command", ed.msg[0])

    def test_history(self):
        ed = editor("a\nb\nc", ":2<enter>:<up>")
        self.assertEqual(ed.line_text, "2")

    def test_down_and_up_choose_a_command(self):
        ed = editor("x", ":w<down>")
        self.assertEqual((ed.line_text, ed.line_at, ed.lit_hint()), ("w ", 2, 0))
        typed(ed, "<down>")
        self.assertEqual((ed.line_text, ed.lit_hint()), ("wq", 1))
        self.assertIn("w [file]", [k for k, _ in ed.ex_hints()])            # (the list stays as it was)
        self.assertIn(ve.sgr(ve.UI["PICKED"]) + "wq", "".join(ed.render()[0]))
        typed(ed, "<down>")                                                 # past the last: the first
        self.assertEqual((ed.line_text, ed.lit_hint()), ("w ", 0))
        self.assertEqual(typed(ed, "<up>").line_text, "wq")                 # and round the other way
        self.assertEqual(typed(ed, "<up>").line_text, "w ")
        ed = editor("x", ":set wrap<enter>:<down><up>")                     # (not into the earlier ones)
        self.assertEqual(ed.lit_hint(), len(ed.choosing["rows"]) - 1)

    def test_a_chosen_command_is_done_with_enter(self):
        self.assertEqual(editor("b\na", ":so<down><enter>").lines, ["a", "b"])
        self.assertEqual(editor("c\nb\na", "Vj:so<down><enter>").lines, ["b", "c", "a"])

    def test_typing_on_after_choosing(self):
        ed = editor("x", ":set wr<down>")
        self.assertEqual(ed.line_text, "set wrap")
        self.assertIsNone(typed(ed, "<backspace>").choosing)
        self.assertEqual(ed.line_text, "set wra")
        self.assertEqual(editor("x", ":s<down>").line_text, "s/")

    def test_up_is_the_earlier_commands_first(self):
        ed = editor("a\nb\nc", ":2<enter>:set wrap<enter>:")
        self.assertEqual([typed(ed, k).line_text for k in ("<up>", "<up>", "<up>", "<down>", "<down>")],
                         ["set wrap", "2", "2", "set wrap", ""])
        self.assertEqual(typed(ed, "<down>").line_text, "w ")
        self.assertEqual(editor("x", ":set wrap<enter>:q<up>").line_text, "q!")     # (none starts so: the list)

    def test_every_choice_is_seen_in_a_small_window(self):
        ed = editor("x", ":", rows=9, cols=40)
        for _ in range(len(ed.command_rows("")) - 1):
            typed(ed, "<down>")
            self.assertIn(ve.sgr(ve.UI["PICKED"]), "".join(ed.render()[0]), ed.line_text)

    def test_down_and_up_go_through_the_files(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("one.txt", "two.txt", "zed.txt"):
                open(os.path.join(d, name), "w").close()
            ed = editor("x", ":")
            ed.key(("paste", "e " + os.path.join(d, "")))
            names = [os.path.basename(typed(ed, k).line_text) for k in ("<down>", "<down>", "<up>", "<up>")]
            self.assertEqual(names, ["one.txt", "two.txt", "one.txt", "zed.txt"])
            self.assertEqual(ed.lit_hint(), 2)

    def test_hints_follow_what_is_typed(self):
        ed = editor("x", ":w")
        shown = [k for k, _ in ed.ex_hints()]
        self.assertIn("w [file]", shown)
        self.assertIn("wq", shown)
        self.assertNotIn("sort", shown)

    def test_tab_completes_a_command(self):
        ed = editor("x", ":so<tab>")
        self.assertEqual(ed.line_text, "sort")


class Files(unittest.TestCase):
    def path(self, name, data=None):
        p = os.path.join(TMP, name)
        if data is not None:
            with open(p, "wb") as f:
                f.write(data)
        return p

    def test_line_endings_and_the_last_newline_are_kept(self):
        for data in (b"a\r\nb\r\n", b"a\nb", b"\xef\xbb\xbfa\nb\n"):
            p = self.path("keep.txt", data)
            ed = ve.Editor(p)
            typed(ed, "x:w<enter>")
            with open(p, "rb") as f:
                got = f.read()
            self.assertEqual(got, data.replace(b"a", b"", 1), data)

    def test_bytes_that_are_not_utf8_come_back_as_they_were(self):
        p = self.path("latin.txt", b"caf\xe9\nx\n")
        ed = ve.Editor(p)
        typed(ed, "jx:w<enter>")
        with open(p, "rb") as f:
            self.assertEqual(f.read(), b"caf\xe9\n\n")

    def test_saving_leaves_no_file_behind_and_keeps_permissions(self):
        p = self.path("perm.sh", b"echo\n")
        os.chmod(p, 0o755)
        ed = ve.Editor(p)
        typed(ed, "Ahi<esc>:w<enter>")
        if not ve.WINDOWS:                          # (Windows keeps no such permissions)
            self.assertEqual(os.stat(p).st_mode & 0o777, 0o755)
        self.assertEqual([n for n in os.listdir(TMP) if n.endswith(".ve")], [])

    def test_a_file_changed_on_disk_is_not_saved_over(self):
        p = self.path("disk.txt", b"one\n")
        ed = ve.Editor(p)
        typed(ed, "x")
        with open(p, "w") as f:
            f.write("someone else\n")
        os.utime(p, (time.time() + 5, time.time() + 5))
        typed(ed, ":w<enter>")
        self.assertIn("changed on disk", ed.msg[0])
        with open(p) as f:
            self.assertEqual(f.read(), "someone else\n")
        typed(ed, ":w!<enter>")
        with open(p) as f:
            self.assertEqual(f.read(), "ne\n")

    def test_a_new_file(self):
        p = os.path.join(TMP, "new.py")
        ed = ve.Editor(p)
        self.assertEqual(ed.lines, [""])
        self.assertFalse(os.path.exists(p))
        typed(ed, "iprint(1)<esc><ctrl-s>")
        with open(p) as f:
            self.assertEqual(f.read(), "print(1)\n")
        self.assertFalse(ed.modified)

    def test_save_as(self):
        ed = editor("hi")
        typed(ed, ":w %s<enter>" % os.path.join(TMP, "as.txt"))
        self.assertTrue(os.path.exists(os.path.join(TMP, "as.txt")))
        self.assertEqual(ed.path, os.path.join(TMP, "as.txt"))

    def test_a_binary_file_is_not_opened(self):
        with self.assertRaises(ValueError):
            ve.Editor(self.path("bin.dat", b"\x00\x01\x02"))

    def test_open_another_file(self):
        p = self.path("other.txt", b"other\n")
        ed = editor("x", "ihi<esc>:e %s<enter>" % p)
        self.assertIn("not saved", ed.msg[0])
        typed(ed, ":e! %s<enter>" % p)
        self.assertEqual(ed.lines, ["other"])

    def test_where_you_were_is_kept(self):
        p = self.path("place.txt", b"a\nb\nc\n")
        ve.keep_place(p, 2, 0)
        self.assertEqual(ve.read_places()[p], [2, 0])

    def test_arguments(self):
        p = self.path("args.txt", b"x\n")
        self.assertEqual(ve.parse_args([p + ":12"]), (p, 12))
        self.assertEqual(ve.parse_args(["+3", p]), (p, 3))
        self.assertEqual(ve.parse_args([p]), (p, None))


class Leaving(unittest.TestCase):
    def test_nothing_changed_leaves_at_once(self):
        self.assertTrue(editor("x", ":q<enter>").quit)
        self.assertTrue(editor("x", "<ctrl-c>").quit)

    def test_unsaved_work_is_not_thrown_away(self):
        ed = editor("x", "dd:q<enter>")
        self.assertFalse(ed.quit)
        self.assertIn(":q!", ed.msg[0])
        self.assertTrue(typed(ed, ":q!<enter>").quit)

    def test_ctrl_c_asks_and_a_quick_enter_is_no_answer(self):
        ed = editor("x", "dd<ctrl-c>")
        self.assertEqual(ed.confirm, "quit")
        ed.key("enter")                           # (at once: a double press)
        self.assertFalse(ed.quit)
        ed.confirm_at -= 1
        ed.key("n")
        self.assertFalse(ed.quit)
        self.assertIsNone(ed.confirm)
        typed(ed, "<ctrl-c>")
        ed.confirm_at -= 1
        ed.key("y")
        self.assertTrue(ed.quit)


class Colours(unittest.TestCase):
    def styles(self, lang, line, state=None):
        spans, state = ve.highlight(ve.LANGS[lang], line, state)
        return {line[s:e]: style for s, e, style in spans}, state

    def test_python(self):
        got, _ = self.styles("python", 'def go(x): return "hi"  # done')
        self.assertEqual(got["def"], "kw")
        self.assertEqual(got["go"], "fn")
        self.assertEqual(got['"hi"'], "str")
        self.assertEqual(got["# done"], "com")

    def test_a_string_running_on_to_the_next_lines(self):
        _, state = self.styles("python", 'x = """start')
        self.assertEqual(state, ("str", '"""'))
        got, state = self.styles("python", 'end""" + y', state)
        self.assertEqual(got['end"""'], "str")
        self.assertIsNone(state)

    def test_others(self):
        self.assertEqual(self.styles("json", '{"a": 1}')[0]['"a"'], "fn")
        self.assertEqual(self.styles("markdown", "## Head")[0]["## Head"], "head")
        self.assertEqual(self.styles("html", '<a href="x">')[0]["<a"], "tag")
        self.assertEqual(self.styles("shell", "echo $HOME")[0]["$HOME"], "var")
        self.assertEqual(self.styles("javascript", "/* a */ let")[0]["let"], "kw")

    def test_kotlin_csharp_php_ruby_lua(self):
        for lang, line, want in (
                ("kotlin", 'override fun go(a: Int) = "x" // y', {"override": "kw", "go": "fn", "Int": "type", "// y": "com"}),
                ("csharp", 'public string Go(int a) => "x"; // y', {"public": "kw", "string": "type", "Go": "type", "// y": "com"}),
                ("csharp", "#region a", {"#region a": "pre"}),
                ("php", 'public function go($a) { return $this; } # y', {"function": "kw", "go": "fn", "$a": "var", "$this": "const", "# y": "com"}),
                ("ruby", 'def go(a) = @b + :c + Foo::Bar # y', {"def": "kw", "go": "fn", "@b": "fn", ":c": "fn", "Bar": "type", "# y": "com"}),
                ("lua", 'local a = go("x") -- y', {"local": "kw", "go": "fn", '"x"': "str", "-- y": "com"})):
            got, state = self.styles(lang, line)
            self.assertIsNone(state)
            for word, style in want.items():
                self.assertEqual(got.get(word), style, (lang, word))

    def test_lua_runs_on_over_lines(self):
        for start, kind in (("--[[ a", "com"), ("x = [[ a", "str")):
            _, state = self.styles("lua", start)
            got, state = self.styles("lua", "b ]] local", state)
            self.assertEqual((got["b ]]"], got["local"], state), (kind, "kw", None))

    def test_the_language_from_the_name(self):
        for name, lang in (("a.kt", "kotlin"), ("a.cs", "csharp"), ("a.php", "php"), ("Gemfile", "ruby"), ("a.lua", "lua")):
            self.assertEqual(ve.detect_lang(name), lang)
        self.assertEqual(ve.detect_lang("run", "#!/usr/bin/env pwsh"), "powershell")
        self.assertEqual(ve.detect_lang("a/b.py"), "python")
        self.assertEqual(ve.detect_lang("Makefile"), "shell")
        self.assertEqual(ve.detect_lang("run", "#!/usr/bin/env python3"), "python")
        self.assertEqual(ve.detect_lang("notes"), "text")

    def test_the_indentation_from_the_text(self):
        self.assertEqual(ve.detect_indent(["a", "  b", "    c", "  d"]), "  ")
        self.assertEqual(ve.detect_indent(["a", "\tb"]), "\t")
        self.assertEqual(ve.detect_indent(["a"]), "    ")


class Screen(unittest.TestCase):
    def test_every_row_fits(self):
        long = "word " * 60
        for wrap in (True, False):
            ed = editor("short\n" + long + "\n\tlast", rows=12, cols=50)
            ed.wrap = wrap
            screen, cursor, _ = ed.render()
            self.assertEqual(len(screen), 12)
            for row in screen:
                self.assertLessEqual(ve.cells(plain(row)), 50, row)

    def test_a_long_line_wraps_at_a_word_under_its_indentation(self):
        ed = editor("    " + "alpha beta gamma delta " * 4, lang="text", cols=40)
        screen, _, _ = ed.render()
        rows = [plain(r) for r in screen[1:5]]
        self.assertTrue(rows[1].startswith(" " * (ed.gutter_width() + 4)))
        self.assertFalse(rows[0].rstrip().endswith("alph"))

    def test_line_numbers_and_the_line_here(self):
        ed = editor("a\nb\nc", "j")
        screen, cursor, _ = ed.render()
        self.assertIn("2", plain(screen[2]))
        self.assertIn(ve.UI["num-here"], screen[2])
        self.assertEqual(cursor, (3, ed.gutter_width() + 1))

    def test_the_bottom_line_says_the_mode_and_keys(self):
        ed = editor("a")
        bottom = plain(ed.render()[0][-1])
        self.assertIn("NORMAL", bottom)
        self.assertIn("? keys", bottom)
        typed(ed, "i")
        self.assertIn("INSERT", plain(ed.render()[0][-1]))

    def test_the_top_line_says_the_file_and_when_it_is_changed(self):
        ed = editor("a")
        self.assertNotIn("●", plain(ed.render()[0][0]))
        typed(ed, "x")
        self.assertIn("●", plain(ed.render()[0][0]))

    def test_stopping_after_an_operator_shows_what_can_follow(self):
        ed = editor("a b c", "d")
        screen, _, _ = ed.render(now=ed.last_key_at + 0.1)
        self.assertFalse(any("delete what" in plain(r) for r in screen))
        screen, _, _ = ed.render(now=ed.last_key_at + 1)
        self.assertTrue(any("delete what" in plain(r) for r in screen))
        self.assertTrue(any("iw" in plain(r) for r in screen))

    def test_the_command_line_shows_its_commands(self):
        ed = editor("a", ":")
        screen, cursor, shape = ed.render()
        self.assertTrue(any("save and leave" in plain(r) for r in screen))
        self.assertEqual(shape, "bar")
        self.assertEqual(cursor[0], ed.rows)

    def test_matches_are_lit(self):
        ed = editor("foo bar foo", "/foo<enter>")
        screen, _, _ = ed.render()
        self.assertEqual(screen[1].count(ve.BG["match"]), 2)

    def test_spaces_at_the_end_show(self):
        ed = editor("x   \ny")
        ed.r = 1
        self.assertIn("·", plain(ed.render()[0][1]))

    def test_a_click_puts_the_cursor_there(self):
        ed = editor("abc\ndefgh")
        ed.render()
        ed.key(("mouse", "press", 3, ed.gutter_width() + 3))
        self.assertEqual((ed.r, ed.c), (1, 2))

    def test_a_drag_selects(self):
        ed = editor("abcdef")
        ed.render()
        g = ed.gutter_width()
        ed.key(("mouse", "press", 2, g + 1))
        ed.key(("mouse", "drag", 2, g + 4))
        self.assertEqual(ed.mode, "visual")
        self.assertEqual(ed.selection()[:4], (0, 0, 0, 4))

    def test_the_keys_screen_names_each_group_once(self):
        ed = editor("a", "?")
        lines = [plain(x)[1:11].strip() for x in ed.help_lines()]
        for group in ("Moving", "Changing", "Selecting", "Searching", "Files"):
            self.assertEqual(lines.count(group), 1)
        typed(ed, "q")
        self.assertIsNone(ed.help_top)

    def test_the_keys_screen_is_compact(self):
        for _, key, what in ve.KEYS:
            self.assertLessEqual(len(key), 15, key)
            self.assertLessEqual(len(what), 38, what)
        for cols, most in ((80, len(ve.KEYS)), (130, len(ve.KEYS) // 2 + 9)):
            lines = [plain(x) for x in editor("a", "?", cols=cols).help_lines()]
            self.assertLessEqual(len(lines), most)
            self.assertLessEqual(max(len(x.rstrip()) for x in lines), cols)
            self.assertTrue(all(any(key in x and what in x for x in lines) for _, key, what in ve.KEYS))
        narrow = " ".join(plain(x) for x in editor("a", "?", cols=40).help_lines())
        self.assertIn("matches", narrow)

    def test_the_keys_screen_is_searched_by_word(self):
        ed = editor("a", "?/undo")
        self.assertEqual([k for _, k, _ in ed.help_found()[0]], ["u ctrl-r"])
        rows, cursor, shape = ed.render()
        self.assertIn("/undo  1 of", plain(rows[-1]))
        self.assertEqual((cursor, shape), ((20, 13), "bar"))
        typed(ed, "<enter>j")
        self.assertEqual((ed.help_find, ed.help_top), ("undo", 0))
        typed(ed, "<esc>")
        self.assertEqual((ed.help_find, ed.help_top), ("", 0))
        typed(ed, "<esc>")
        self.assertIsNone(ed.help_top)

    def test_words_for_the_keys_screen(self):
        for find, key in (("SAVE leave", ":wq  :x  ZZ"), ("copy line", "dd cc yy"), ("u", "u ctrl-r"), ("ctrl-g", "ctrl-g"), ("files name", "ctrl-g")):
            ed = editor("a", ":help %s<enter>" % find)
            self.assertIn(key, [k for _, k, _ in ed.help_found()[0]], find)
        self.assertNotIn("Moving", [g for g, _, _ in editor("a", "?/u").help_found()[0]])
        self.assertIn("no key here", plain(editor("a", "?/qqqq").render()[0][2]))
        ed = editor("a", "?/ab<backspace><backspace>")
        self.assertTrue(ed.help_typing)
        self.assertFalse(typed(ed, "<backspace>").help_typing)

    def test_a_tiny_window(self):
        ed = editor("a", rows=3, cols=20)
        self.assertIn("too small", ed.render()[0][0])

    def test_scrolling_keeps_the_cursor_in_view(self):
        ed = editor("\n".join(str(i) for i in range(200)), rows=12)
        typed(ed, "<ctrl-d><ctrl-d>")
        ed.render()
        self.assertTrue(ed.top <= ed.r < ed.top + ed.text_rows())
        typed(ed, "G")
        ed.render()
        self.assertTrue(ed.top <= ed.r < ed.top + ed.text_rows())


class Running(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(dir=TMP)
        self.here = {"python", "python3", "node", "pwsh", "sh", "bash", "go", "java", "cargo"}
        patch = mock.patch.object(ve.shutil, "which", lambda name, *a, **kw: "/bin/" + name if name in self.here else None)
        patch.start()
        self.addCleanup(patch.stop)

    def open(self, name, text_="x\n"):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as f:
            f.write(text_)
        return ve.Editor(path)

    def test_run_saves_and_runs_by_the_language(self):
        ed = typed(self.open("a.js"), "x:run one two<enter>")
        self.assertEqual(ed.to_run, (["/bin/node", ed.path, "one", "two"], "node a.js one two", self.tmp))
        self.assertFalse(ed.modified)

    def test_each_language(self):
        for name, tool in (("a.py", "python"), ("a.ps1", "pwsh"), ("a.go", "go"), ("A.java", "java")):
            cmd, why = ve.runner(os.path.join(self.tmp, name))
            self.assertIn(tool, os.path.basename(cmd[0]), why)
            self.assertEqual(os.path.basename(cmd[-1]), name)

    def test_php_ruby_lua_and_csharp(self):
        self.here |= {"php", "ruby", "luajit", "dotnet"}
        for name, tool in (("a.php", "php"), ("a.rb", "ruby"), ("a.lua", "luajit")):
            path = os.path.join(self.tmp, name)
            self.assertEqual(ve.runner(path)[0], ["/bin/" + tool, path])
        path = os.path.join(self.tmp, "a.cs")
        with mock.patch.object(ve, "csharp_project", lambda path: None):
            self.assertEqual(ve.runner(path)[0], ["/bin/dotnet", "run", path, "--"])
        project = self.open("a.csproj").path
        self.assertEqual(ve.runner(path)[0], ["/bin/dotnet", "run", "--project", project, "--"])

    def test_c_is_made_and_then_run(self):
        self.here |= {"gcc", "g++", "kotlinc"}
        with mock.patch.object(ve, "cache_dir", lambda: self.tmp):
            ed = typed(self.open("a.c"), "x:run one<enter>")
            cmd, shown, _ = ed.to_run
            made = cmd.index(ve.THEN)
            self.assertEqual(cmd[:3], ["/bin/gcc", ed.path, "-o"])
            self.assertEqual(cmd[made + 1:], [cmd[3], "one"])
            self.assertNotEqual(os.path.dirname(cmd[3]), os.path.dirname(ed.path))
            self.assertTrue(shown.startswith("gcc a.c && a"), shown)
            self.assertEqual(ve.runner("/x/a.cpp")[0][0], "/bin/g++")
            self.assertEqual(ve.runner("/x/a.kt")[0][-3:-1], ["/bin/java", "-jar"])
        self.assertIsNone(ve.runner("/x/a.h")[0])
        self.here -= {"gcc", "java"}
        self.assertIn("cc or gcc or clang", ve.runner("/x/a.c")[1])
        self.assertIn("java", ve.runner("/x/a.kt")[1])

    def test_what_could_not_be_made_is_not_run(self):
        mark = os.path.join(self.tmp, "ran")
        second = [sys.executable, "-c", "open(%r, 'w').close()" % mark]
        for code in (3, 0):
            first = [sys.executable, "-c", "raise SystemExit(%d)" % code]
            self.assertEqual(ve.run_outside((first + [ve.THEN] + second, "", self.tmp)), code)
            self.assertEqual(os.path.exists(mark), code == 0)

    def test_shell(self):
        with mock.patch.object(ve, "WINDOWS", False):
            self.assertEqual(ve.runner("/x/a.sh")[0], ["/bin/bash", "/x/a.sh"])
            self.assertEqual(ve.runner("/x/a.sh", "#!/bin/sh")[0], ["/bin/sh", "/x/a.sh"])
        with mock.patch.object(ve, "WINDOWS", True), mock.patch.object(ve, "git_bash", lambda: None):
            self.assertIn("Git for Windows", ve.runner("/x/a.sh")[1])

    def test_rust_wants_a_cargo_project(self):
        ed = self.open("main.rs")
        self.assertIsNone(ve.runner(ed.path)[0])
        self.open("Cargo.toml")
        self.assertEqual(ve.runner(ed.path)[0], ["/bin/cargo", "run"])

    def test_what_it_cannot_run_is_said_and_not_saved(self):
        for name, said in (("a.css", ":!command"), ("a.tsx", "tsx or bun")):
            ed = typed(self.open(name), "x:run<enter>")
            self.assertIsNone(ed.to_run)
            self.assertIn(said, ed.msg[0])
            self.assertTrue(ed.modified)

    def test_a_page_without_a_name(self):
        ed = editor("print(1)", ":run<enter>")
        self.assertIsNone(ed.to_run)
        self.assertIn("no name", ed.msg[0])

    def test_a_file_changed_on_disk_is_not_saved_over_to_run_it(self):
        ed = self.open("a.py")
        os.utime(ed.path, (1, 1))
        typed(ed, "x:run<enter>")
        self.assertIsNone(ed.to_run)
        self.assertIn("changed on disk", ed.msg[0])

    def test_a_command_with_the_file_in_it(self):
        ed = self.open("a b.txt")
        typed(ed, ":!git diff %<enter>")
        cmd, shown, folder = ed.to_run
        self.assertEqual(shown, "git diff " + ve.quoted(ed.path))
        self.assertIn(shown, cmd[-1])
        self.assertEqual(folder, self.tmp)

    def test_only_a_percent_on_its_own_is_the_file(self):
        ed = typed(self.open("a.txt"), ":!echo %PATH% 50% a%b<enter>")
        self.assertEqual(ed.to_run[1], "echo %PATH% 50% a%b")

    def test_a_range_or_nothing_runs_nothing(self):
        for keys in ("V:!sort<enter>", ":!<enter>"):
            ed = typed(self.open("a.txt"), keys)
            self.assertIsNone(ed.to_run)
            self.assertEqual(ed.msg[1], "error")

    def test_a_file_the_command_changed_is_loaded_again(self):
        ed = self.open("a.txt")
        with open(ed.path, "w") as f:
            f.write("formatted\n")
        os.utime(ed.path, (1, 1))
        ed.ran(0)
        self.assertEqual(text(ed), "formatted")

    def test_but_never_over_unsaved_work(self):
        ed = typed(self.open("a.txt", "one\n"), "x")
        os.utime(ed.path, (1, 1))
        ed.ran(0)
        self.assertEqual(text(ed), "ne")
        self.assertIn(":e!", ed.msg[0])

    def test_how_it_ended(self):
        ed = self.open("a.txt")
        ed.ran(3)
        self.assertEqual(ed.msg, ("the command ended with 3", "error"))
        ed.ran(0xC000013A)
        self.assertEqual(ed.msg, ("the command stopped", "warn"))

    def test_hints(self):
        self.assertEqual([k for k, _ in editor("x", ":!git").ex_hints()], ["!command"])
        self.assertIn("run [words]", [k for k, _ in editor("x", ":").ex_hints()])


class Formatting(unittest.TestCase):
    """Through a formatter made up here: it strips each line, and fails on BAD."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(dir=TMP)
        self.tool = os.path.join(self.tmp, "tool.py")
        with open(self.tool, "w") as f:
            f.write("import sys\nt = sys.stdin.read()\nif 'BAD' in t: sys.exit('\\x1b[31mline 1: BAD')\n"
                    "sys.stdout.write(''.join(x.strip() + '\\n' for x in t.split('\\n') if x.strip()))\n")
        patch = mock.patch.object(ve, "formatter", lambda path, lang: ([sys.executable, self.tool], "tool"))
        patch.start()
        self.addCleanup(patch.stop)

    def open(self, text_, on=True):
        path = os.path.join(self.tmp, "a.zz")
        with open(path, "w", newline="") as f:
            f.write(text_)
        ed = ve.Editor(path)
        ed.format = on
        return ed

    def saved(self, ed):
        with open(ed.path, newline="") as f:
            return f.read()

    def test_each_save_when_it_is_on(self):
        ed = typed(self.open("  a\r\n\r\n  bcd\r\n"), "jj$:w<enter>")
        self.assertEqual(self.saved(ed), "a\r\nbcd\r\n")
        self.assertEqual((ed.r, ed.c, ed.modified), (1, 2, False))
        self.assertIn("formatted (tool)", ed.msg[0])
        typed(ed, "u")
        self.assertEqual(text(ed), "  a\n\n  bcd")
        self.assertTrue(ed.modified)

    def test_not_when_it_is_off(self):
        for on in (None, False):
            ed = typed(self.open("  a\n", on), ":w<enter>")
            self.assertEqual(self.saved(ed), "  a\n")
        typed(ed, ":format<enter>")
        self.assertEqual((text(ed), ed.modified, ed.msg[0]), ("a", True, "formatted (tool)"))
        self.assertIn("already", typed(ed, ":format<enter>").msg[0])

    def test_a_formatter_of_your_own_runs_without_the_setting(self):
        with mock.patch.object(ve, "read_extensions", lambda: ({}, {}, "", {}, {"zz": "tool"})):
            self.assertEqual(self.saved(typed(self.open("  a\n", None), ":w<enter>")), "a\n")
            self.assertEqual(self.saved(typed(self.open("  a\n", False), ":w<enter>")), "  a\n")

    def test_what_it_cannot_read_is_saved_as_it_is(self):
        ed = typed(self.open("  BAD\n"), "Ax<esc>:w<enter>")
        self.assertEqual(self.saved(ed), "  BADx\n")
        self.assertEqual(ed.msg[1], "warn")
        self.assertIn("not formatted: tool: line 1: BAD", ed.msg[0])

    def test_one_that_hangs_or_gives_nothing_changes_nothing(self):
        for code, said in (("import time; time.sleep(9)", "took over"), ("", "gave nothing")):
            with mock.patch.object(ve, "FORMAT_SECONDS", 0.5 if said == "took over" else 5):
                lines, _, wrong = ve.formatted([sys.executable, "-c", code], ["a"], self.tmp)
            self.assertIsNone(lines)
            self.assertIn(said, wrong)

    def test_saving_a_copy_leaves_the_text(self):
        ed = typed(self.open("  a\n"), ":w copy.zz<enter>")
        self.assertEqual(text(ed), "  a")

    def test_while_writing(self):
        ed = typed(self.open("  a\n"), "A b<ctrl-s>c<esc>")
        self.assertEqual((text(ed), self.saved(ed)), ("a bc", "a b\n"))
        self.assertEqual(text(typed(ed, "u")), "  a")

    def test_the_cursor_stays_on_its_word(self):
        self.assertEqual(ve.moved_to(["x=1", "if a:", "  b(c,d)"], ["x = 1", "", "if a:", "    b(c, d)"], 2, 6), (3, 9))
        self.assertEqual(ve.moved_to(["a", " b", "c"], ["a", "b", "", "c"], 2, 0), (3, 0))
        self.assertEqual(ve.moved_to(["", "", "a"], ["a"], 0, 0), (0, 0))


class Formatters(unittest.TestCase):
    def test_which_one(self):
        with mock.patch.object(ve, "on_path", lambda name: "/bin/" + name if name != "ruff" else None):
            for name, lang, tool in (("a.py", "python", "black"), ("a.ts", "javascript", "prettier"), ("a.vue", "html", "prettier"),
                                     ("a.toml", "ini", "taplo"), ("a.go", "go", "gofmt")):
                cmd, how = ve.formatter("/x/" + name, lang)
                self.assertEqual((cmd[0], how), ("/bin/" + tool, tool))
                self.assertNotIn("%", cmd)
            for name, lang in (("Makefile", "shell"), ("a.ini", "ini"), ("a.svg", "html"), ("a.txt", "text")):
                self.assertIsNone(ve.formatter("/x/" + name, lang)[0], name)
        with mock.patch.object(ve, "on_path", lambda name: None):
            self.assertEqual(ve.formatter("/x/a.py", "python")[1], "ruff or black is not on PATH: pip install ruff")
            for name, lang in (("a.js", "javascript"), ("a.jsx", "javascript"), ("a.ts", "javascript"), ("a.tsx", "javascript"),
                               ("a.html", "html"), ("a.htm", "html"), ("a.css", "css"), ("a.scss", "css")):
                self.assertEqual(ve.formatter("/x/" + name, lang)[1], "prettier is not on PATH: npm install -g prettier")
            self.assertEqual(ve.formatter("/x/a.go", "go")[1], "gofmt is not on PATH")

    def test_your_own(self):
        own = {"sql": "mine -f %", "py": "off"}
        with mock.patch.object(ve, "on_path", lambda name: "/bin/" + name), \
                mock.patch.object(ve, "read_extensions", lambda: ({}, {}, "", {}, own)):
            self.assertEqual(ve.formatter("/x/a.sql", "sql"), (["/bin/mine", "-f", "/x/a.sql"], "mine"))
            self.assertIn("turn it off", ve.formatter("/x/a.py", "python")[1])


class LongFiles(unittest.TestCase):
    """A jump in a wrapped file measures the lines near the cursor only."""

    def slow_top(self, ed):
        """Where the view belongs, by trying every line from the top on."""
        ed.clamp()
        rows, width, last = ed.text_rows(), ed.text_width(), len(ed.lines) - 1
        so = min(3, (rows - 1) // 2)
        top = max(0, ed.r - so) if ed.r < ed.top + so else ed.top

        def rows_of(r):
            line = ed.lines[r]
            return 1 if len(line) <= width else len(ed.wrap_cells([[ch, None, None] for ch in line], 0, width))
        while top < ed.r and sum(rows_of(r) for r in range(top, min(last, ed.r + so) + 1)) > rows:
            top += 1
        return top

    def test_the_view_is_where_it_was_before(self):
        text_ = "\n".join("word " * (i * 7 % 60) for i in range(120))
        ed = editor(text_, lang="text", rows=14, cols=50)
        for r in (0, 5, 119, 60, 64, 71, 70, 20, 118, 3, 90):
            ed.r, ed.c = r, 0
            wanted = self.slow_top(ed)
            ed.keep_in_view()
            self.assertEqual(ed.top, wanted, r)

    def test_a_jump_to_the_end_measures_few_lines(self):
        ed = editor("\n".join(["a line of a log"] * 20000), lang="text", rows=30)
        with mock.patch.object(ve, "cells", side_effect=ve.cells) as measured:
            typed(ed, "G")
            ed.keep_in_view()
        self.assertLess(measured.call_count, 200)
        self.assertEqual(ed.r, 19999)


class LsxBar(unittest.TestCase):
    DATA = {"left": "2 jobs", "news": "a headline", "media": "a song", "battery": [74, "on battery", None]}

    def test_all_of_it_and_as_wide_as_the_window(self):
        for width in (120, 80, 60, 40, 24):
            row = plain(ve.bar_line(self.DATA, width, "12:34:56"))
            self.assertEqual(ve.cells(row), width, row)
            self.assertTrue(row.endswith("12:34:56 "), row)
        row = plain(ve.bar_line(self.DATA, 120, "12:34:56"))
        for part in ("2 jobs", "a headline", "a song", "74%"):
            self.assertIn(part, row)

    def test_long_words_are_cut(self):
        row = plain(ve.bar_line(dict(self.DATA, news="n" * 500, media="m" * 500), 80, "12:34:56"))
        self.assertEqual(ve.cells(row), 80)

    def test_nothing_but_the_time(self):
        self.assertEqual(plain(ve.bar_line({"battery": None}, 30, "12:34:56")).strip(), "12:34:56")

    def test_escape_codes_in_it_do_nothing(self):
        self.assertNotIn("\x1b[2J", ve.bar_line({"news": "a\x1b[2Jb"}, 60, "12:34:56"))

    def test_a_file_that_is_not_there_or_half_written(self):
        p = os.path.join(TMP, "bar.json")
        self.assertIsNone(ve.read_bar(p))
        with open(p, "w") as f:
            f.write('{"left": "2 jo')
        self.assertIsNone(ve.read_bar(p))


class LanguageServer(unittest.TestCase):
    """The whole way, through a server's pipes: tests/fake_server.py."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(dir=TMP)
        fake = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_server.py")]
        patch = mock.patch.object(ve.Code, "choose", lambda code, ed: (fake, "fake") if ed.path and ed.use_lsp else (None, "none here"))
        patch.start()
        self.addCleanup(patch.stop)
        with open(os.path.join(self.tmp, "other.zz"), "w") as f:
            f.write("first\nsecond\n")

    def open(self, text_, **kw):
        path = os.path.join(self.tmp, "a.zz")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text_)
        ed = ve.Editor(path, rows=kw.get("rows", 14), cols=70)
        ed.code = ve.Code()
        self.addCleanup(ed.code.stop)
        return ed

    def until(self, ed, done):
        end = time.time() + 10
        while time.time() < end:
            ed.last_key_at = 0
            ed.code.tick(ed)
            if done():
                return
            time.sleep(0.005)
        self.fail("it never came: %r %r" % (ed.msg, ed.code.why))

    def test_problems_are_marked_and_gone_to(self):
        ed = self.open("fine\n\U0001d4b3 BAD x\nWARN HINT\n")
        self.until(ed, lambda: len(ed.problems()) == 2)
        rows = ed.render()[0]
        self.assertIn("1 error · 1 warning", plain(rows[0]))
        self.assertIn("●", plain(rows[2]).split("x")[0])
        self.assertIn("BAD is wrong", plain(rows[2]))
        self.assertNotIn("more of it", plain(rows[2]))
        typed(ed, "]d")
        self.assertEqual((ed.r, ed.c), (1, 2))
        typed(ed, "]d")
        self.assertEqual((ed.r, ed.c, ed.msg[1]), (2, 0, "warn"))
        typed(ed, "]d")
        self.assertEqual(ed.r, 1)
        typed(ed, "[d")
        self.assertEqual(ed.r, 2)

    def test_a_change_is_told_and_the_mark_goes(self):
        ed = self.open("BAD\n")
        self.until(ed, ed.problems)
        typed(ed, "x")
        self.until(ed, lambda: not ed.problems())
        typed(ed, "u")
        self.until(ed, ed.problems)

    def test_what_a_name_is(self):
        ed = self.open("\U0001d4b3 BAD\n")
        self.until(ed, ed.problems)
        typed(ed, "wK")
        self.until(ed, lambda: ed.popup)
        self.assertEqual([x for _, x in ed.popup], ["BAD is wrong", "more of it", "", "word at 3", "bold code"])
        self.assertTrue(any("word at 3" in plain(row) for row in ed.render()[0]))
        typed(ed, "l")
        self.assertIsNone(ed.popup)

    def test_an_answer_that_comes_after_you_went_on_does_nothing(self):
        ed = self.open("one two\n")
        self.until(ed, lambda: ed.code.server.ready)
        typed(ed, "Kl")
        self.until(ed, lambda: not ed.code.busy)
        self.assertIsNone(ed.popup)

    def test_to_the_definition_and_back(self):
        ed = self.open("one\ntwo\n")
        self.until(ed, lambda: ed.code.server.ready)
        typed(ed, "jgd")
        self.until(ed, lambda: ed.path.endswith("other.zz"))
        self.assertEqual((ed.r, ed.c), (1, 2))
        ed.code.tick(ed)
        self.assertEqual(len(ed.code.servers), 1)
        typed(ed, "<ctrl-o>")
        self.assertEqual((os.path.basename(ed.path), ed.r), ("a.zz", 1))
        typed(ed, "<ctrl-o>")
        self.assertIn("nowhere", ed.msg[0])

    def test_unsaved_work_is_not_left_for_it(self):
        ed = self.open("one\n")
        self.until(ed, lambda: ed.code.server.ready)
        typed(ed, "xgd")
        self.until(ed, lambda: not ed.code.busy)
        self.assertTrue(ed.path.endswith("a.zz"))
        self.assertIn("not saved", ed.msg[0])
        self.assertEqual(ed.jumps, [])

    def menu(self, keys):
        ed = self.open("one\n")
        self.until(ed, lambda: ed.code.server.ready)
        typed(ed, keys)
        self.until(ed, lambda: ed.menu)
        return ed

    def test_suggestions_narrow_as_you_type(self):
        ed = self.menu("oap")
        self.assertEqual([i[0] for i in ed.menu["shown"]], ["apple", "apply", "Apricot"])
        self.assertTrue(any("apply" in plain(row) for row in ed.render()[0]))
        typed(ed, "pl")
        self.assertEqual([i[0] for i in ed.menu["shown"]], ["apple", "apply"])
        typed(ed, "z")
        self.assertIsNone(ed.menu)

    def test_tab_picks_and_enter_takes(self):
        ed = self.menu("oap")
        typed(ed, "<tab><tab>")
        self.assertEqual(ed.lines[1], "apply")
        typed(ed, "<shift-tab><enter>")
        self.assertEqual((ed.lines[1], ed.menu), ("apple", None))
        typed(ed, "<enter>x<esc>")
        self.assertEqual(ed.lines[:3], ["one", "apple", "x"])

    def test_enter_with_nothing_picked_is_a_new_line(self):
        ed = self.menu("oap")
        typed(ed, "<enter>")
        self.assertEqual(ed.lines[:3], ["one", "ap", ""])

    def test_the_dot_writes_the_word_again(self):
        ed = self.menu("oap")
        typed(ed, "<tab><tab><enter>!<esc>.")
        self.assertEqual(ed.lines[:3], ["one", "apply!", "apply!"])
        typed(ed, "uu")
        self.assertEqual(ed.lines, ["one"])

    def test_a_server_that_stops_is_said_once_and_ve_goes_on(self):
        ed = self.open("crash\n")
        self.until(ed, lambda: ed.msg[0])
        self.assertIn("stopped", ed.msg[0])
        typed(ed, "x")
        ed.code.tick(ed)
        self.assertEqual((ed.lines[0], ed.msg[0]), ("rash", ""))
        typed(ed, "K")
        self.assertIn("stopped", ed.msg[0])

    def test_off(self):
        ed = self.open("BAD\n")
        self.until(ed, ed.problems)
        typed(ed, ":set nolsp<enter>")
        ed.code.tick(ed)
        self.assertIsNone(ed.code.server)
        typed(ed, "gd")
        self.assertIn("none here", ed.msg[0])

    def test_it_ends_with_ve(self):
        ed = self.open("one\n")
        self.until(ed, lambda: ed.code.server.ready)
        proc = ed.code.server.proc
        ed.code.stop()
        self.assertIsNotNone(proc.wait(2))


class ServerPieces(unittest.TestCase):
    def test_a_file_and_its_uri(self):
        for path in ((r"D:\a b\é#1.py", "D:\\x.py") if ve.WINDOWS else ("/a b/é#1.py", "/x.py")):
            uri = ve.path_uri(path)
            self.assertTrue(uri.startswith("file:///"), uri)
            self.assertNotIn(" ", uri)
            self.assertEqual(ve.uri_path(uri), path)
        if ve.WINDOWS:
            self.assertEqual(ve.uri_path("file:///d%3A/x.py"), "D:\\x.py")
        self.assertIsNone(ve.uri_path("untitled:1"))

    def test_columns_as_servers_count(self):
        line = "a\U0001d4b3b"
        self.assertEqual([ve.to16(line, c) for c in range(4)], [0, 1, 3, 4])
        self.assertEqual([ve.from16(line, n) for n in (0, 1, 3, 4, 99)], [0, 1, 2, 3, 3])

    def test_a_server_comes_from_path_and_never_from_the_folder_you_are_in(self):
        here, there = tempfile.mkdtemp(dir=TMP), tempfile.mkdtemp(dir=TMP)
        name = "srv.cmd" if ve.WINDOWS else "srv"
        for folder in (here, there):
            with open(os.path.join(folder, name), "w") as f:
                f.write("x")
            os.chmod(os.path.join(folder, name), 0o755)
        before = os.getcwd()
        os.chdir(here)
        try:
            with mock.patch.dict(os.environ, {"PATH": os.pathsep.join(["", "."])}):
                self.assertIsNone(ve.on_path("srv"))
            with mock.patch.dict(os.environ, {"PATH": there}):
                self.assertEqual(ve.on_path("srv"), os.path.join(there, name))
                self.assertIsNone(ve.on_path(os.path.join(".", "srv")))
        finally:
            os.chdir(before)

    def test_no_server_says_what_to_install(self):
        ed = ve.Editor(os.path.join(TMP, "none.py"))
        with mock.patch.object(ve, "on_path", lambda name: None):
            self.assertIn("npm install -g pyright", ve.Code().choose(ed)[1])
        ed.path = None
        self.assertIsNone(ve.Code().choose(ed)[0])

    def test_each_language_has_its_server(self):
        self.assertEqual(set(ve.SERVERS), set(ve.SERVER_INSTALL))
        self.assertLessEqual(set(ve.SERVED_AS.values()) - {""}, set(ve.SERVERS))
        with mock.patch.object(ve, "on_path", lambda name: "/bin/" + name), mock.patch.object(ve, "rust_analyzer_here", lambda: True):
            for name, server, called in (
                    ("a.go", "gopls", "go"), ("a.rs", "rust-analyzer", "rust"), ("a.h", "clangd", "c"), ("a.cpp", "clangd", "cpp"),
                    ("a.cs", "csharp-ls", "csharp"), ("a.kts", "kotlin-lsp", "kotlin"), ("a.php", "intelephense", "php"),
                    ("a.svg", "lemminx", "xml"), ("a.toml", "taplo", "toml"), ("a.scss", "vscode-css-language-server", "scss"),
                    ("Dockerfile", "docker-langserver", "dockerfile"), (".bashrc", "bash-language-server", "shellscript"),
                    ("tsconfig.json", "vscode-json-language-server", "jsonc"), ("Gemfile", "solargraph", "ruby")):
                ed = ve.Editor(os.path.join(TMP, name))
                self.assertEqual(ve.Code().choose(ed)[0][0], "/bin/" + server, name)
                self.assertEqual(ve.language_id(ed.path, ed.lang.name), called, name)
            for name in ("Makefile", ".gitignore", "a.zsh", "a.vue", "a.ini", "a.txt", "a.patch", "a.ps1"):
                self.assertIsNone(ve.Code().choose(ve.Editor(os.path.join(TMP, name)))[0], name)

    def test_borrowed_colours_bring_no_server(self):
        with mock.patch.object(ve, "read_extensions", lambda: ({"dart": "java", "mts": "javascript"}, {}, "", {})):
            self.assertEqual(ve.served_as("/x/a.dart", "java"), "")
            self.assertEqual(ve.served_as("/x/a.mts", "javascript"), "javascript")

    def test_rustups_stand_in_is_not_a_server(self):
        tmp = tempfile.mkdtemp(dir=TMP)
        real = os.path.join(tmp, "toolchains", "stable", "bin")
        os.makedirs(real)
        found = os.path.join(tmp, "rust-analyzer")
        with mock.patch.object(ve, "on_path", lambda name: found), mock.patch.dict(os.environ, {"RUSTUP_HOME": tmp}):
            self.assertTrue(ve.rust_analyzer_here())
            open(os.path.join(tmp, "rustup"), "w").close()
            self.assertFalse(ve.rust_analyzer_here())
            open(os.path.join(real, "rust-analyzer"), "w").close()
            self.assertTrue(ve.rust_analyzer_here())

    def test_a_drawn_row_with_a_box_over_it(self):
        row = ve.sgr("31") + "abcdef" + ve.OFF
        self.assertEqual(plain(ve.splice(row, 2, "XY", 2)), "abXYef")
        self.assertEqual(plain(ve.splice(row, 8, "XY", 2)), "abcdef  XY")
        self.assertEqual(plain(ve.splice(row, 5, "XY", 2)), "abcdeXY")
        self.assertIn(ve.sgr("31") + "ef", ve.splice(row, 2, "XY", 2))


class Settings(unittest.TestCase):
    def setUp(self):
        self.file = ve.settings_file()
        shutil.rmtree(os.path.dirname(self.file), ignore_errors=True)

    tearDown = setUp

    def keep(self, words):
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        with open(self.file, "w", encoding="utf-8") as f:
            f.write(words)

    def test_none_kept(self):
        self.assertEqual(ve.read_settings(), [])

    def wrong(self, words):
        self.keep(words)
        ed = editor("a")
        ed.msg = ("", "")
        ed.load_settings()
        return ed

    def test_names_and_values(self):
        self.keep("---\n# mine\nrnu: true  # counted\n\ntabstop: 8\nwrap: no\n'list': Off\n")
        self.assertEqual(ve.read_settings(), ["rnu", "ts=8", "nowrap", "nolist"])

    def test_they_work_on_a_file(self):
        ed = self.wrong("rnu: true\nts: 8\nwrap: true\n")
        self.assertEqual((ed.relative, ed.ts, ed.wrap), (True, 8, True))
        self.assertEqual(ed.msg[0], "")

    def test_a_file_keeps_its_own_indentation(self):
        self.keep("sw: 2\n")
        for text_, indent in (("a", 2), ("if a:\n    b", 4)):
            ed = editor(text_)
            ed.load_settings()
            self.assertEqual(len(ed.indent), indent, text_)

    def test_a_wrong_line_is_named_and_the_rest_work(self):
        for line, said in (("rainbow: true", "not a setting"), ("wrap", "wrap: true"), ("wrap:true", "a space"),
                           ("nowrap: true", "wrap: false"), ("wrap: 3", "true or false"), ("ts: wide", "a number"),
                           ("run: php", "lines of their own"), ("languages:\n  php: klingon", "no language klingon"),
                           ("run:\n  php:", "nothing after"), ("  dart: java", "take the # off")):
            ed = self.wrong(line + "\nrnu: true\n")
            self.assertIn(said, ed.msg[0], line)
            self.assertIn("line %d" % (line.count("\n") + 1), ed.msg[0])
            self.assertTrue(ed.relative, line)

    def test_quotes_and_remarks_in_a_value(self):
        for written, value in (("php -f  # mine", "php -f"), ("'say \"it''s\" %'", 'say "it\'s" %'), ("a#b", "a#b"),
                               ('"C:\\\\My Tools\\\\x.exe"  # it', "C:\\My Tools\\x.exe"),
                               ('"C:\\new\\x.exe" -f', '"C:\\new\\x.exe" -f'), ("'# not a remark'", "# not a remark")):
            self.keep("run:\n  x: " + written + "\n")
            self.assertEqual(ve.read_extensions()[1:3], ({"x": value}, ""), written)
            self.assertEqual(ve.yml_value(ve.yml_written(value)), value)

    def test_a_command_that_is_a_file_with_a_space(self):
        path = os.path.join(TMP, "my tool.exe")
        open(path, "w").close()
        self.assertEqual(ve.own_words(path), [path])
        self.assertEqual(ve.own_words("php -f"), ["php", "-f"])

    def test_the_settings_command_starts_the_file_and_saving_uses_it(self):
        ed = editor("a", ":settings<enter>")
        self.assertEqual(ed.path, os.path.abspath(self.file))
        self.assertEqual(ed.lang.name, "yaml")
        self.assertFalse(ed.modified)
        self.assertFalse(os.path.exists(self.file))
        self.assertEqual(ve.read_settings(), [])
        typed(ed, "/#rnu<enter>x")
        self.assertFalse(ed.relative)
        typed(ed, ":w<enter>")
        self.assertEqual(ve.read_settings(), ["rnu"])
        self.assertTrue(ed.relative)

    def test_the_hash_taken_off_is_all_it_needs(self):
        lines = [x for x in ve.SETTINGS_START.split("\n") if re.match(r"#\S|#  \S", x)]
        self.assertEqual(len(lines), 13)
        said = []
        for line in lines:
            ed = self.wrong(ve.SETTINGS_START.replace(line + "\n", line[1:] + "\n"))
            self.assertEqual(ed.msg[0], "", line)
            langs, runs, _, servers, formatters = ve.read_extensions()
            said.append(ve.read_settings() or [langs, runs, servers, formatters])
        self.assertEqual(said[:9], [["wrap"], ["rnu"], ["nonu"], ["nolist"], ["nomouse"], ["nolsp"], ["format"],
                                    ["ts=8"], ["sw=2"]])
        self.assertEqual(said[9:], [[{"dart": "java"}, {}, {}, {}], [{}, {"dart": "dart"}, {}, {}],
                                    [{}, {}, {"dart": "dart language-server"}, {}],
                                    [{}, {}, {}, {"sql": "sql-formatter -l postgresql"}]])

    def test_an_old_settings_txt_still_counts_until_there_is_a_yml(self):
        self.keep("")
        os.remove(self.file)
        old = ve.old_settings_file()
        words = ("# wrap      long lines\nset rnu  # counted\nnowrap      long lines wrapped\nts=2  nu\n"
                 "ext .dart = c   # near enough\nrun dart = \"C:\\My Tools\\dart\" % -v\nlsp py = off\nfmt sql = tool -l x: y\n")
        with open(old, "w", encoding="utf-8") as f:
            f.write(words)
        want = (["nowrap", "rnu", "nu", "ts=2"], ({"dart": "c"}, {"dart": '"C:\\My Tools\\dart" % -v'}, "",
                                                 {"py": "off"}, {"sql": "tool -l x: y"}))
        self.assertEqual((ve.read_settings(), ve.read_extensions()), want)
        ed = editor("a", ":settings<enter>")
        self.assertIn("settings.txt", ed.msg[0])
        self.assertIn("nu: true          # line numbers", ed.lines)
        self.assertFalse(os.path.exists(self.file))                 # (written by :w alone)
        typed(ed, ":w<enter>")
        self.assertTrue(os.path.exists(self.file))
        with open(old, encoding="utf-8") as f:
            self.assertEqual(f.read(), words)                       # (left as it was)
        self.assertEqual((ve.read_settings(), ve.read_extensions()), want)
        self.keep("wrap: true\n")
        self.assertEqual(ve.read_settings(), ["wrap"])

    def test_an_extension_gets_a_language(self):
        path = os.path.join(TMP, "a.DART")
        self.assertEqual(ve.Editor(path).lang.name, "text")
        self.keep("wrap: true\nlanguages:\n  .dart: c   # near enough\n  txt: Markdown\nts: 2\n")
        self.assertEqual(ve.Editor(path).lang.name, "c")
        self.assertEqual(ve.Editor(os.path.join(TMP, "a.txt")).lang.name, "markdown")
        self.assertEqual(ve.Editor(os.path.join(TMP, "a.py")).lang.name, "python")
        self.assertEqual(ve.read_settings(), ["wrap", "ts=2"])

    def test_an_extension_gets_a_command(self):
        with mock.patch.object(ve.shutil, "which", lambda name, *a, **kw: "/bin/" + name if name != "gone" else None):
            self.keep("run:\n  php: php -f\n  lua: lua % --last\n  py: python3.12\n  x: gone\n")
            self.assertEqual(ve.runner("/x/a.php")[0], ["/bin/php", "-f", "/x/a.php"])
            self.assertEqual(ve.runner("/x/a.lua")[0], ["/bin/lua", "/x/a.lua", "--last"])
            self.assertEqual(ve.runner("/x/a.py")[0], ["/bin/python3.12", "/x/a.py"])
            self.assertIn("gone", ve.runner("/x/a.x")[1])
            self.assertIn("pl: COMMAND  under run:", ve.runner("/x/a.pl")[1])

    def test_an_extension_gets_a_server(self):
        self.keep("servers:\n  php: mine --stdio\n  py: off\nlsp: false\n")
        ed = ve.Editor(os.path.join(TMP, "a.php"))
        with mock.patch.object(ve, "on_path", lambda name: "/bin/" + name):
            self.assertEqual(ve.Code().choose(ed), (["/bin/mine", "--stdio"], "mine"))
            self.assertIn("turn it off", ve.Code().choose(ve.Editor(os.path.join(TMP, "a.py")))[1])
        ed.msg = ("", "")
        ed.load_settings()
        self.assertEqual((ed.use_lsp, ed.msg[0]), (False, ""))
        self.keep("lsp: true\n")
        ed.load_settings()
        self.assertEqual((ed.use_lsp, ed.msg[0]), (True, ""))

    def test_unsaved_work_is_not_left_for_them(self):
        ed = editor("a", "x:settings<enter>")
        self.assertIsNone(ed.path)
        self.assertIn("not saved", ed.msg[0])


class Tutor(unittest.TestCase):
    """The lesson's steps, done as it says them."""

    def at(self, line, nth=0):
        ed = ve.tutor()
        ed.r = [i for i, x in enumerate(ed.lines) if x == line][nth]
        return ed

    def test_writing(self):
        ed = self.at("My name is X")
        self.assertEqual(ed.lines[ed.r], "My name is X")
        typed(ed, "$xaAda<esc>")
        self.assertEqual(ed.lines[ed.r], "My name is Ada")

    def test_deleting_and_taking_it_back(self):
        ed = self.at("delete this line")
        before = text(ed)
        typed(ed, "dd")
        self.assertNotIn("delete this line", ed.lines)
        typed(ed, "u")
        self.assertEqual(text(ed), before)

    def test_a_verb_and_how_far(self):
        ed = typed(self.at("This is a very very short line"), "wwwdwdw")
        self.assertEqual(ed.lines[ed.r], "This is a short line")
        ed = typed(self.at('colour = "grey"'), 'wwwci"blue<esc>')
        self.assertEqual(ed.lines[ed.r], 'colour = "blue"')

    def test_copying(self):
        ed = typed(self.at("copy me"), "yyp")
        self.assertEqual(ed.lines.count("copy me"), 2)

    def test_finding_and_leaving(self):
        ed = typed(ve.tutor(), "/verb<enter>")
        self.assertIn("verb", ed.lines[ed.r])
        self.assertTrue(typed(ed, "<esc>x:q!<enter>").quit)


class CommandLine(unittest.TestCase):
    def out(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ve.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_the_version(self):
        self.assertEqual(self.out("--version"), (0, "ve %s\n" % ve.VERSION, ""))

    def test_an_option_it_does_not_have(self):
        code, _, err = self.out("--tutr")
        self.assertEqual(code, 2)
        self.assertIn("--tutr", err)


if __name__ == "__main__":
    unittest.main()
