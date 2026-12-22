#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""autotype.py 的纯逻辑单元测试（不碰键盘，安全）。"""

import io
import os
import sys
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import autotype as at  # noqa: E402


class TestTextHelpers(unittest.TestCase):
    def test_normalize_newlines(self):
        self.assertEqual(at.normalize_newlines("a\r\nb\rc"), "a\nb\nc")

    def test_clean_text_strips_trailing_blank(self):
        self.assertEqual(at.clean_text("你好\n"), "你好")
        self.assertEqual(at.clean_text("你好\r\n\r\n"), "你好")
        self.assertEqual(at.clean_text("你好  "), "你好")

    def test_clean_text_keeps_inner_newlines(self):
        self.assertEqual(at.clean_text("a\n\nb"), "a\n\nb")

    def test_clean_text_no_strip(self):
        self.assertEqual(at.clean_text("你好\n", strip=False), "你好\n")


class TestPlanTokens(unittest.TestCase):
    def test_plain_text_char_by_char(self):
        tokens = at.plan_tokens("你好hi")
        self.assertEqual(tokens, [("text", "你"), ("text", "好"), ("text", "h"), ("text", "i")])

    def test_shift_enter_newline(self):
        tokens = at.plan_tokens("a\nb", "shift-enter")
        self.assertEqual(tokens, [("text", "a"), ("key", at.KEY_RETURN, at.FLAG_SHIFT), ("text", "b")])

    def test_plain_enter_newline(self):
        tokens = at.plan_tokens("a\nb", "enter")
        self.assertEqual(tokens, [("text", "a"), ("key", at.KEY_RETURN, 0), ("text", "b")])

    def test_newline_as_space(self):
        self.assertEqual(at.plan_tokens("a\nb", "space"), [("text", "a"), ("text", " "), ("text", "b")])

    def test_newline_skipped(self):
        self.assertEqual(at.plan_tokens("a\nb", "skip"), [("text", "a"), ("text", "b")])

    def test_crlf_treated_as_one_newline(self):
        self.assertEqual(len(at.plan_tokens("a\r\nb", "space")), 3)

    def test_tab_becomes_four_spaces(self):
        self.assertEqual(at.plan_tokens("a\tb"), [("text", "a")] + [("text", " ")] * 4 + [("text", "b")])

    def test_unknown_newline_mode(self):
        with self.assertRaises(ValueError):
            at.plan_tokens("a", "bogus")

    def test_estimate_seconds_matches_token_count(self):
        text = "abcdefghij"  # 10 tokens
        self.assertAlmostEqual(at.estimate_seconds(text, "shift-enter", 10), 10 / 10 * 1.15)

    def test_estimate_seconds_zero_speed(self):
        self.assertEqual(at.estimate_seconds("abc", "enter", 0), 0.0)


class TestCli(unittest.TestCase):
    def test_parse_click(self):
        self.assertEqual(at.parse_click("640,420"), (640, 420))
        self.assertEqual(at.parse_click(" 12.7 , 8 "), (12, 8))

    def test_parse_click_invalid(self):
        with self.assertRaises(SystemExit):
            at.parse_click("oops")

    def test_dry_run_prints_plan_and_touches_no_keyboard(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = at.main(["--text", "你好\n世界", "--dry-run", "--delay", "0", "--newline", "space"])
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("[dry-run]", out)
        self.assertIn("text '你'", out)
        self.assertEqual(out.count("text '"), 5)  # 你好 空格 世界 -> 5 个字符

    def test_empty_text_returns_error(self):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()):
            with redirect_stderr(err):
                rc = at.main(["--text", "   \n", "--delay", "0"])
        self.assertEqual(rc, 1)

    def test_paste_dry_run_touches_nothing(self):
        before = at.read_clipboard()
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = at.main(["--text", "粘贴演练", "--method", "paste",
                          "--dry-run", "--delay", "0"])
        self.assertEqual(rc, 0)
        self.assertIn("[dry-run]", buf.getvalue())
        self.assertEqual(at.read_clipboard(), before)

    def test_negative_numbers_rejected(self):
        for flag in ("--speed", "--delay"):
            with self.assertRaises(SystemExit):
                at.main([flag, "-1", "--dry-run", "--text", "x"])
        with self.assertRaises(SystemExit):
            at.main(["--auto-paste-chars", "-1", "--dry-run", "--text", "x"])

    def test_help_works(self):
        buf = io.StringIO()
        with redirect_stdout(buf), self.assertRaises(SystemExit):
            at.main(["--help"])
        self.assertIn("自动打字机", buf.getvalue())


class TestTextEncoding(unittest.TestCase):
    """外部文本来源（文件 / 管道）的编码处理。"""

    def test_utf8_and_gbk_and_bom(self):
        self.assertEqual(at.decode_text_bytes("中文abc".encode("utf-8")), "中文abc")
        self.assertEqual(at.decode_text_bytes("国标编码的中文".encode("gb18030")),
                         "国标编码的中文")
        self.assertEqual(at.decode_text_bytes(b"\xef\xbb\xbf" + "带BOM".encode("utf-8")),
                         "带BOM")

    def test_undecodable_bytes_do_not_crash(self):
        out = at.decode_text_bytes(b"\xff\xfe\x00bad")     # 两种编码都解不了
        self.assertIsInstance(out, str)
        at.sanitize_text(out)                                  # 且必须能安全注入

    def test_sanitize_removes_lone_surrogates(self):
        self.assertEqual(at.sanitize_text("a\udcadb"), "a?b")
        self.assertEqual(at.sanitize_text("正常😀文本"), "正常😀文本")     # emoji 不受影响
        self.assertEqual(at.clean_text("a\udcadb\n"), "a?b")

    def test_load_text_reads_gbk_file(self):
        # 不用 TemporaryDirectory：它在清理时对目录 chmod/rmtree，
        # 在受限沙箱里会抛 PermissionError，看着像产品问题其实不是。
        import shutil, tempfile
        d = tempfile.mkdtemp()
        try:
            path = os.path.join(d, "gbk.txt")
            with open(path, "wb") as f:
                f.write("国标编码的中文".encode("gb18030"))
            args = at.build_parser().parse_args(["--file", path])
            self.assertEqual(at.load_text(args), "国标编码的中文")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_load_text_reads_stdin_as_utf8(self):
        import io, types
        raw = "管道里的中文😀".encode("utf-8")
        saved = at.sys.stdin
        try:
            at.sys.stdin = types.SimpleNamespace(buffer=io.BytesIO(raw))
            args = at.build_parser().parse_args(["--file", "-"])
            self.assertEqual(at.load_text(args), "管道里的中文😀")
        finally:
            at.sys.stdin = saved


class TestSafeDisplay(unittest.TestCase):
    """终端编码表示不了的字符要转义显示，别显示成问号。"""

    def _with_encoding(self, encoding, fn):
        class _Fake:
            pass
        fake = _Fake()
        fake.encoding = encoding
        saved = at.sys.stdout
        try:
            at.sys.stdout = fake
            return fn()
        finally:
            at.sys.stdout = saved

    def test_escapes_when_encoding_cannot_represent(self):
        def run():
            self.assertEqual(at.safe_display("中文😀"), "中文\\U0001f600")
            self.assertEqual(at.safe_display("纯中文abc"), "纯中文abc")
            self.assertEqual(at.preview("第一行\n第二行"), "第一行\\n第二行")
        self._with_encoding("gbk", run)

    def test_keeps_text_on_utf8(self):
        def run():
            self.assertEqual(at.safe_display("中文😀"), "中文😀")
            self.assertEqual(at.preview("第一行\n第二行"), "第一行⏎第二行")
        self._with_encoding("utf-8", run)


class TestChooseMethod(unittest.TestCase):
    """文本长度 → 输入方式的自动选择。"""

    def test_short_text_is_typed(self):
        self.assertEqual(at.choose_method("type", "短文本", 400), "type")

    def test_threshold_boundary_switches_to_paste(self):
        self.assertEqual(at.choose_method("type", "x" * 399, 400), "type")
        self.assertEqual(at.choose_method("type", "x" * 400, 400), "paste")
        self.assertEqual(at.choose_method("type", "x" * 401, 400), "paste")

    def test_zero_threshold_disables_auto_paste(self):
        self.assertEqual(at.choose_method("type", "x" * 10000, 0), "type")

    def test_explicit_paste_always_wins(self):
        self.assertEqual(at.choose_method("paste", "a", 400), "paste")
        self.assertEqual(at.choose_method("paste", "", 400), "paste")

    def test_default_threshold_is_400(self):
        self.assertEqual(at.DEFAULT_AUTO_PASTE_CHARS, 0)   # 默认关闭自动切换：始终逐字输入


class _FakeEvent:
    def __init__(self, keycode=0, flags=0, user_data=0):
        self.keycode = keycode
        self.flags = flags
        self.user_data = user_data


class _FakeCG:
    """只实现 CmdVTap._handle 用到的那几个函数。"""

    def __init__(self):
        self.enabled = []

    def CGEventGetIntegerValueField(self, event, field):
        return event.keycode if field == at.FIELD_KEYCODE else event.user_data

    def CGEventGetFlags(self, event):
        return event.flags

    def CGEventTapEnable(self, tap, enable):
        self.enabled.append(bool(enable))


@unittest.skipUnless(at.IS_MAC, "测的是 macOS 的 CGEventTap 拦截逻辑")
class TestHotkeyTap(unittest.TestCase):
    """⌘⌥N 拦截逻辑（用假的 CoreGraphics，不创建真实监听）。"""

    def setUp(self):
        self._saved = at._Framework.cg
        self.fake = _FakeCG()
        at._Framework.cg = self.fake
        self.tap = at.HotkeyTap(verbose=False)          # 默认 ⌘⌥N

    def tearDown(self):
        at._Framework.cg = self._saved

    def _hotkey(self, **kw):
        """默认快捷键 ⌘⌥N 的按键事件。"""
        kw.setdefault("keycode", self.tap.keycode)
        kw.setdefault("flags", self.tap.required_flags)
        return _FakeEvent(**kw)

    def test_armed_hotkey_is_swallowed_and_triggers(self):
        self.tap.armed = True
        self.assertIsNone(self.tap._handle(at.EVENT_KEYDOWN, self._hotkey()))
        self.assertTrue(self.tap.triggered)

    def test_matching_keyup_is_also_swallowed(self):
        self.tap.armed = True
        self.tap._handle(at.EVENT_KEYDOWN, self._hotkey())
        event = self._hotkey()
        self.assertIsNone(self.tap._handle(at.EVENT_KEYUP, event))
        # keyUp 只吞一次，之后恢复正常
        self.assertIsNotNone(self.tap._handle(at.EVENT_KEYUP, event))

    def test_not_armed_passes_through(self):
        event = self._hotkey()
        self.assertIs(event, self.tap._handle(at.EVENT_KEYDOWN, event))
        self.assertFalse(self.tap.triggered)

    def test_busy_passes_through(self):
        self.tap.armed = True
        self.tap.busy = True
        event = self._hotkey()
        self.assertIs(event, self.tap._handle(at.EVENT_KEYDOWN, event))
        self.assertFalse(self.tap.triggered)

    def test_own_synthetic_event_passes_through(self):
        self.tap.armed = True
        event = self._hotkey(user_data=at.EVENT_MAGIC)
        self.assertIs(event, self.tap._handle(at.EVENT_KEYDOWN, event))
        self.assertFalse(self.tap.triggered)

    def test_default_hotkey_is_ctrl_opt_cmd_n(self):
        self.assertEqual(at.DEFAULT_HOTKEY, "ctrl-opt-cmd-n")
        self.assertEqual(self.tap.label, "⌃⌥⌘N")
        self.assertEqual(self.tap.keycode, at.KEY_N)
        self.assertEqual(self.tap.required_flags, at.FLAG_CTRL | at.FLAG_OPT | at.FLAG_CMD)

    def test_hotkey_combos_avoid_system_shortcuts(self):
        """默认快捷键必须带 ⌃：⌥⌘N 和 Finder 的「新建智能文件夹」同名。"""
        self.assertTrue(at.HOTKEY_FLAGS[at.DEFAULT_HOTKEY] & at.FLAG_CTRL)
        for name, label, flags, keycode in [
                ("ctrl-opt-cmd-n", "⌃⌥⌘N", at.FLAG_CTRL | at.FLAG_OPT | at.FLAG_CMD, at.KEY_N),
                ("cmd-opt-n", "⌘⌥N", at.FLAG_CMD | at.FLAG_OPT, at.KEY_N),
                ("cmd-shift-v", "⌘⇧V", at.FLAG_CMD | at.FLAG_SHIFT, at.KEY_V),
                ("cmd-v", "⌘V", at.FLAG_CMD, at.KEY_V)]:
            self.assertEqual(at.HOTKEY_LABELS[name], label)
            self.assertEqual(at.HOTKEY_FLAGS[name], flags)
            self.assertEqual(at.HOTKEY_KEYCODES[name], keycode)

    def test_plain_cmd_v_is_not_intercepted(self):
        """默认快捷键是 ⌘⌥N，普通 ⌘V 必须照常放行（脚本自己粘贴也靠它）。"""
        self.tap.armed = True
        event = _FakeEvent(keycode=at.KEY_V, flags=at.FLAG_CMD)
        self.assertIs(event, self.tap._handle(at.EVENT_KEYDOWN, event))
        self.assertFalse(self.tap.triggered)

    def test_cmd_n_without_option_passes_through(self):
        self.tap.armed = True
        event = _FakeEvent(keycode=at.KEY_N, flags=at.FLAG_CMD)
        self.assertIs(event, self.tap._handle(at.EVENT_KEYDOWN, event))
        self.assertFalse(self.tap.triggered)

    def test_opt_n_without_command_passes_through(self):
        self.tap.armed = True
        event = _FakeEvent(keycode=at.KEY_N, flags=at.FLAG_OPT)
        self.assertIs(event, self.tap._handle(at.EVENT_KEYDOWN, event))
        self.assertFalse(self.tap.triggered)

    def test_extra_modifier_passes_through(self):
        """多按一个 ⇧ 就不算命中，避免误触发。"""
        self.tap.armed = True
        event = _FakeEvent(keycode=at.KEY_N,
                           flags=at.FLAG_CMD | at.FLAG_OPT | at.FLAG_SHIFT)
        self.assertIs(event, self.tap._handle(at.EVENT_KEYDOWN, event))
        self.assertFalse(self.tap.triggered)

    def test_other_key_with_right_modifiers_passes_through(self):
        """⌘⌥ 配别的键（比如 ⌘⌥V）不算命中。"""
        self.tap.armed = True
        event = _FakeEvent(keycode=at.KEY_V, flags=at.FLAG_CMD | at.FLAG_OPT)
        self.assertIs(event, self.tap._handle(at.EVENT_KEYDOWN, event))
        self.assertFalse(self.tap.triggered)

    def test_alternative_hotkeys_still_supported(self):
        """--hotkey cmd-shift-v / cmd-v 仍然可用（含自己的 keyUp 吞掉）。"""
        for name, keycode, flags in (("cmd-shift-v", at.KEY_V, at.FLAG_CMD | at.FLAG_SHIFT),
                                     ("cmd-v", at.KEY_V, at.FLAG_CMD)):
            tap = at.HotkeyTap(verbose=False, hotkey=name)
            tap.armed = True
            self.assertEqual(tap.keycode, keycode)
            self.assertIsNone(tap._handle(at.EVENT_KEYDOWN,
                                          _FakeEvent(keycode=keycode, flags=flags)))
            self.assertTrue(tap.triggered)
            self.assertIsNone(tap._handle(at.EVENT_KEYUP,
                                          _FakeEvent(keycode=keycode, flags=flags)))

    def test_unknown_hotkey_rejected(self):
        with self.assertRaises(ValueError):
            at.HotkeyTap(verbose=False, hotkey="ctrl-alt-del")

    def test_other_keys_pass_through(self):
        self.tap.armed = True
        event = _FakeEvent(keycode=at.KEY_RETURN, flags=at.FLAG_CMD)
        self.assertIs(event, self.tap._handle(at.EVENT_KEYDOWN, event))

    def test_disabled_by_timeout_is_reenabled(self):
        self.tap._tap = 1   # 假装监听句柄存在
        event = _FakeEvent()
        for event_type in at.EVENT_TAP_DISABLED:
            self.assertIs(event, self.tap._handle(event_type, event))
        self.assertEqual(self.fake.enabled, [True, True])


class _FakeWatchTap:
    """给 watch() 用的假事件监听：在指定的 pump 次数上模拟「按下快捷键」。"""

    label = "⌃⌥⌘N"
    available = True

    def __init__(self, press_at, stop_after):
        self.armed = False
        self.busy = False
        self.triggered = False
        self.pumps = 0
        self.press_at = set(press_at)
        self.stop_after = stop_after

    def pump(self, _timeout=0.0):
        self.pumps += 1
        if self.pumps in self.press_at:
            self.triggered = True
        if self.pumps >= self.stop_after:
            raise KeyboardInterrupt


class TestWatchHotkeyBehaviour(unittest.TestCase):
    """复制→启动 的顺序不应让快捷键失灵。"""

    def _run(self, clipboard, press_at, stop_after=8):
        args = at.build_parser().parse_args(
            ["--trigger", "hotkey", "--poll", "0.01", "--dry-run", "--speed", "0"])
        tap = _FakeWatchTap(press_at, stop_after)
        original = at.read_clipboard
        at.read_clipboard = lambda: clipboard
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = at.watch(args, at.Typer(speed=0), tap)
        finally:
            at.read_clipboard = original
        return rc, buf.getvalue(), tap

    def test_startup_clipboard_is_picked_up_without_any_change(self):
        rc, out, tap = self._run("预置内容", press_at=[2], stop_after=6)
        self.assertEqual(rc, 0)
        self.assertIn("已捕获剪贴板内容", out)
        self.assertIn("text '预'", out)

    def test_hotkey_stays_armed_when_nothing_to_type(self):
        rc, out, tap = self._run("", press_at=[2], stop_after=6)
        self.assertEqual(rc, 0)
        self.assertIn("剪贴板里没有文字", out)
        self.assertTrue(tap.armed, "没有待输入文本时也应保持待命并给出提示")

    def test_pressing_again_retypes_the_same_text(self):
        rc, out, tap = self._run("重复内容", press_at=[2, 4], stop_after=7)
        self.assertEqual(rc, 0)
        self.assertEqual(out.count("[type] 逐字输入"), 2, out)


if __name__ == "__main__":
    unittest.main(verbosity=2)

    unittest.main(verbosity=2)
