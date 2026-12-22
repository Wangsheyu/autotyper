# -*- coding: utf-8 -*-
"""
Windows 后端测试。

在 macOS 上也能跑：Win32 调用全部经过 autotype._winapi 这层封装，
这里把它替换成假的记录器，验证「该发哪些事件」而不真的碰系统 API。
"""
import contextlib
import ctypes
import io
import types
import unittest

import autotype as at


class FakeWinAPI:
    """记录调用顺序的假 Win32 层。"""

    def __init__(self):
        self.calls = []
        self.available = True
        self.register_ok = True
        self.esc = False

    def load(self):
        return self.available

    # 键盘
    def send_unicode(self, text):
        self.calls.append(("unicode", text))
        return len(text)

    def send_key(self, vk, shift=False, ctrl=False):
        self.calls.append(("key", vk, shift, ctrl))
        return 2

    def reset_modifiers(self):
        self.calls.append(("reset",))

    def is_pressed(self, vk):
        return self.esc

    # 快捷键
    def register_hotkey(self, hotkey_id, mods, vk):
        self.calls.append(("register", hotkey_id, mods, vk))
        return self.register_ok

    def unregister_hotkey(self, hotkey_id):
        self.calls.append(("unregister", hotkey_id))
        return True

    def pump(self, seconds):
        self.calls.append(("pump", seconds))
        return 0

    # 鼠标/DPI/剪贴板
    def click(self, x, y):
        self.calls.append(("click", x, y))

    def dpi_aware(self):
        self.calls.append(("dpi",))

    def read_clipboard(self):
        return "clip"

    def write_clipboard(self, text):
        self.calls.append(("write_clipboard", text))
        return True


class WinTestCase(unittest.TestCase):
    def setUp(self):
        self._saved = at._winapi
        self.fake = FakeWinAPI()
        at._winapi = self.fake

    def tearDown(self):
        at._winapi = self._saved


class TestWinHotkeyTable(unittest.TestCase):
    def test_windows_hotkey_table(self):
        self.assertIn("ctrl-alt-shift-n", at.WIN_HOTKEYS)
        self.assertIn("ctrl-alt-n", at.WIN_HOTKEYS)
        label, mods, vk = at.WIN_HOTKEYS["ctrl-alt-shift-n"]
        self.assertEqual(label, "Ctrl+Alt+Shift+N")
        self.assertEqual(mods, at.MOD_CONTROL | at.MOD_ALT | at.MOD_SHIFT)
        self.assertEqual(vk, at.VK_N)

    def test_mac_hotkey_table_untouched(self):
        self.assertIn("ctrl-opt-cmd-n", at.MAC_HOTKEYS)
        self.assertEqual(at.MAC_HOTKEYS["ctrl-opt-cmd-n"][1],
                         at.FLAG_CTRL | at.FLAG_OPT | at.FLAG_CMD)


class TestWinTyper(WinTestCase):
    def test_plain_text_uses_unicode_injection(self):
        typer = at.WinTyper(speed=0, jitter=False)
        self.assertTrue(typer.type_text("你好ab"))
        self.assertEqual([c for c in self.fake.calls if c[0] == "unicode"],
                         [("unicode", "你"), ("unicode", "好"), ("unicode", "a"),
                          ("unicode", "b")])

    def test_shift_enter_newline(self):
        typer = at.WinTyper(speed=0, jitter=False, newline="shift-enter")
        typer.type_text("a\r\nb")
        self.assertEqual([c for c in self.fake.calls if c[0] == "key"],
                         [("key", at.VK_RETURN, True, False)])

    def test_plain_enter_newline(self):
        typer = at.WinTyper(speed=0, jitter=False, newline="enter")
        typer.type_text("a\nb")
        self.assertEqual([c for c in self.fake.calls if c[0] == "key"],
                         [("key", at.VK_RETURN, False, False)])

    def test_space_newline_mode(self):
        typer = at.WinTyper(speed=0, jitter=False, newline="space")
        typer.type_text("a\nb")
        self.assertIn(("unicode", " "), self.fake.calls)
        self.assertEqual([c for c in self.fake.calls if c[0] == "key"], [])

    def test_skip_newline_mode(self):
        typer = at.WinTyper(speed=0, jitter=False, newline="skip")
        typer.type_text("ab\ncd")
        self.assertEqual(len([c for c in self.fake.calls if c[0] == "unicode"]), 4)

    def test_tab_becomes_spaces(self):
        typer = at.WinTyper(speed=0, jitter=False)
        typer.type_text("a\tb")
        self.assertEqual(self.fake.calls.count(("unicode", " ")), 4)

    def test_reset_modifiers_before_typing(self):
        typer = at.WinTyper(speed=0, jitter=False)
        typer.type_text("a")
        self.assertEqual(self.fake.calls[0][0], "reset")

    def test_esc_aborts(self):
        typer = at.WinTyper(speed=0, jitter=False)
        self.fake.esc = True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(typer.type_text("一二三"))
        self.assertEqual([c for c in self.fake.calls if c[0] == "unicode"], [])

    def test_dry_run_sends_nothing(self):
        typer = at.WinTyper(speed=0)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(typer.type_text("abc", dry_run=True))
        self.assertEqual([c for c in self.fake.calls if c[0] in ("unicode", "key")], [])

    def test_paste_uses_ctrl_v_and_restores_clipboard(self):
        typer = at.WinTyper(speed=0, jitter=False)
        self.assertTrue(typer.paste_text("hello", restore_clipboard=True))
        self.assertIn(("write_clipboard", "hello"), self.fake.calls)
        self.assertIn(("key", at.VK_V, False, True), self.fake.calls)     # ctrl=True
        self.assertEqual(self.fake.calls[-1], ("write_clipboard", "clip"))


class TestWinHotkeyTap(WinTestCase):
    def test_start_probes_registration(self):
        tap = at.WinHotkeyTap(verbose=False)
        self.assertTrue(tap.start())
        kinds = [c[0] for c in self.fake.calls]
        self.assertIn("register", kinds)
        self.assertIn("unregister", kinds)

    def test_start_fails_when_taken(self):
        self.fake.register_ok = False
        tap = at.WinHotkeyTap(verbose=False)
        self.assertFalse(tap.start())
        self.assertFalse(tap.available)

    def test_armed_registers_and_releases(self):
        tap = at.WinHotkeyTap(verbose=False)
        tap.start()
        self.fake.calls.clear()
        tap.armed = True
        self.assertIn("register", [c[0] for c in self.fake.calls])
        self.fake.calls.clear()
        tap.armed = False
        self.assertIn("unregister", [c[0] for c in self.fake.calls])

    def test_idle_hotkey_does_not_occupy(self):
        """不待命时不注册，系统快捷键完全不受影响。"""
        tap = at.WinHotkeyTap(verbose=False)
        tap.start()
        self.fake.calls.clear()
        tap.pump(0.01)
        self.assertNotIn("register", [c[0] for c in self.fake.calls])

    def test_pump_triggers_only_when_armed(self):
        tap = at.WinHotkeyTap(verbose=False)
        tap.start()
        self.fake.pump = lambda seconds: 1        # 模拟收到 WM_HOTKEY
        tap.pump(0.01)
        self.assertFalse(tap.triggered)           # 没待命，不触发
        tap.armed = True
        tap.pump(0.01)
        self.assertTrue(tap.triggered)

    def test_busy_hotkey_ignored(self):
        tap = at.WinHotkeyTap(verbose=False)
        tap.start()
        tap.armed = True
        tap.busy = True
        self.fake.pump = lambda seconds: 1
        tap.pump(0.01)
        self.assertFalse(tap.triggered)

    def test_unknown_hotkey_rejected(self):
        with self.assertRaises(ValueError):
            at.WinHotkeyTap(verbose=False, hotkey="ctrl-alt-del")

    def test_stop_unregisters(self):
        tap = at.WinHotkeyTap(verbose=False)
        tap.start()
        tap.armed = True
        self.fake.calls.clear()
        tap.stop()
        self.assertIn("unregister", [c[0] for c in self.fake.calls])


class TestWinInputStruct(unittest.TestCase):
    def test_input_size_matches_windows_abi(self):
        """INPUT 必须是 40 字节(64位)/28 字节(32位)，否则 SendInput 直接失败。"""
        self.assertIn(ctypes.sizeof(at.INPUT), (40, 28))

    def test_unicode_code_units_for_emoji(self):
        """emoji 要拆成代理对，两个码元各发一次按下/松开。"""
        w = at._Win32()
        captured = []
        w.send = lambda inputs: captured.extend(inputs) or len(inputs)
        w.send_unicode("中😀")
        self.assertEqual(len(captured), 2 + 4)
        self.assertEqual(captured[0].ki.wScan, ord("中"))
        self.assertEqual(captured[0].ki.dwFlags, 0x0004)                    # KEYEVENTF_UNICODE
        self.assertEqual(captured[1].ki.dwFlags, 0x0004 | 0x0002)           # + KEYUP
        high, low = "😀".encode("utf-16-le")[0:2], "😀".encode("utf-16-le")[2:4]
        self.assertEqual(captured[2].ki.wScan, int.from_bytes(high, "little"))
        self.assertEqual(captured[4].ki.wScan, int.from_bytes(low, "little"))

    def test_send_key_with_ctrl_wraps_release(self):
        """粘贴必须有 Ctrl 的按下/松开，否则只会敲出一个 v。"""
        w = at._Win32()
        captured = []
        w.send = lambda inputs: captured.extend(inputs) or len(inputs)
        w.send_key(at.VK_V, ctrl=True)
        vks = [(e.ki.wVk, e.ki.dwFlags) for e in captured]
        self.assertEqual(vks, [(at.VK_CONTROL, 0), (at.VK_V, 0),
                               (at.VK_V, 0x0002), (at.VK_CONTROL, 0x0002)])

    def test_esc_accepts_latched_press(self):
        """快速轻点 Esc：只剩锁存位 0x0001 时也必须识别。"""
        w = at._Win32()
        w.load = lambda: True
        for state, expect in ((0x8000, True), (0x0001, True), (0x8001, True), (0, False)):
            w.user32 = types.SimpleNamespace(GetAsyncKeyState=lambda vk, s=state: s)
            self.assertEqual(w.is_pressed(at.VK_ESCAPE), expect, hex(state))

    def test_send_unicode_drops_lone_surrogates(self):
        """孤立代理（管道里读到的坏 UTF-8）不能把注入阶段炸掉。"""
        w = at._Win32()
        w.load = lambda: True
        sent = []
        w.send = lambda items: sent.extend(items) or len(items)
        w.send_unicode("a\udcadb")                 # 换行前：这里会抛 UnicodeEncodeError
        self.assertEqual(len(sent), 6)              # 3 个字符 ×（按下 + 松开）

    def test_send_rejects_garbage_input(self):
        w = at._Win32()
        w.load = lambda: True
        self.assertEqual(w.send(["不是 INPUT"]), 0)

    def test_send_key_with_shift_wraps_release(self):
        w = at._Win32()
        captured = []
        w.send = lambda inputs: captured.extend(inputs) or len(inputs)
        w.send_key(at.VK_RETURN, shift=True)
        vks = [(e.ki.wVk, e.ki.dwFlags) for e in captured]
        self.assertEqual(vks, [(at.VK_SHIFT, 0), (at.VK_RETURN, 0),
                               (at.VK_RETURN, 0x0002), (at.VK_SHIFT, 0x0002)])

    def test_unavailable_backend_is_safe(self):
        w = at._Win32()
        w.load = lambda: False            # 显式模拟「后端不可用」，别依赖平台
        self.assertEqual(w.send(["x"]), 0)
        self.assertEqual(w.read_clipboard(), "")
        self.assertFalse(w.write_clipboard("x"))


class TestWinWatchHotkey(WinTestCase):
    """Windows 版走同一套 watch()：先复制再启动也应能按快捷键输入。"""

    def _run(self, clipboard, press_at, stop_after=8, mutate=None):
        state = {"n": 0, "clip": clipboard}

        def pump(seconds):
            state["n"] += 1
            if mutate is not None:
                mutate(state["n"], state)
            if state["n"] in press_at:
                return 1                       # 模拟收到 WM_HOTKEY
            if state["n"] >= stop_after:
                raise KeyboardInterrupt
            return 0

        self.fake.pump = pump
        args = at.build_parser().parse_args(
            ["--trigger", "hotkey", "--poll", "0.01", "--dry-run", "--speed", "0"])
        tap = at.WinHotkeyTap(hotkey=at.DEFAULT_WIN_HOTKEY)
        self.assertTrue(tap.start())
        self.fake.calls.clear()
        original = at.read_clipboard
        at.read_clipboard = lambda: state["clip"]
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = at.watch(args, at.WinTyper(speed=0), tap)
        finally:
            at.read_clipboard = original
        return rc, buf.getvalue(), tap

    def test_startup_clipboard_is_typed_on_hotkey(self):
        rc, out, _ = self._run("预置内容", press_at=[2], stop_after=6)
        self.assertEqual(rc, 0)
        self.assertIn("已捕获剪贴板内容", out)
        self.assertIn("text '预'", out)
        self.assertIn("register", [c[0] for c in self.fake.calls])

    def test_hotkey_registered_even_when_nothing_to_type(self):
        rc, out, _ = self._run("", press_at=[2], stop_after=6)
        self.assertEqual(rc, 0)
        self.assertIn("剪贴板里没有文字", out)
        self.assertIn("register", [c[0] for c in self.fake.calls],
                      "没有待输入文本也必须注册快捷键，按下去才有反馈")

    def test_clipboard_copied_after_start_still_works(self):
        def mutate(n, state):
            if n == 2:
                state["clip"] = "后复制内容"

        rc, out, _ = self._run("", press_at=[3], stop_after=7, mutate=mutate)
        self.assertEqual(rc, 0)
        self.assertIn("已捕获 5 个字符", out)
        self.assertIn("text '后'", out)

    def test_pressing_again_retypes_the_same_text(self):
        rc, out, _ = self._run("重复内容", press_at=[2, 4], stop_after=7)
        self.assertEqual(rc, 0)
        self.assertEqual(out.count("[type] 逐字输入"), 2, out)


if __name__ == "__main__":
    unittest.main()
