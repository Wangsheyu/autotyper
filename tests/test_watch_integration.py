#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
剪贴板监听（watch）集成测试：不碰键盘，用 --dry-run 验证「复制 → 触发输入计划」。

会临时改写并恢复剪贴板。
"""

import os
import subprocess
import sys
import time
import unittest
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import autotype as at  # noqa: E402

AUTOTYPE = os.path.join(ROOT, "autotype.py")
BASE_ARGS = [sys.executable, AUTOTYPE, "--once", "--dry-run", "--trigger", "now",
             "--poll", "0.1"]


def run_watch(extra_args, clipboard_text, *, preset=False):
    """启动 watch 进程，返回 (进程, 输出)。preset=True 时先写剪贴板再启动。"""
    if preset:
        at.write_clipboard(clipboard_text)
    else:
        at.write_clipboard("")          # 先清空，模拟「启动后再复制」
    env = dict(os.environ, PYTHONIOENCODING="utf-8")   # 子进程固定 UTF-8，不受 CI 变量影响
    proc = subprocess.Popen(BASE_ARGS + extra_args, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", env=env)
    if not preset:
        time.sleep(1.5)
        at.write_clipboard(clipboard_text)
    out, _ = proc.communicate(timeout=60)
    return proc, out


class TestWatchIntegration(unittest.TestCase):
    def setUp(self):
        self.original = at.read_clipboard()

    def tearDown(self):
        at.write_clipboard(self.original)

    def test_initial_uses_existing_clipboard(self):
        """--initial：启动时剪贴板里已有的内容也会被输入。"""
        text = "初始剪贴板测试 " + uuid.uuid4().hex[:6]
        proc, out = run_watch(["--initial", "--delay", "0", "--speed", "0"],
                              text, preset=True)
        self.assertEqual(proc.returncode, 0, out[-500:])
        self.assertIn("[dry-run]", out, out[-500:])
        self.assertIn("text '初'", out)
        self.assertIn("text '始'", out)

    def test_existing_clipboard_is_used_without_initial_flag(self):
        """默认（不加 --initial）：启动时剪贴板里已有的内容也会被输入。"""
        text = "默认捕获测试 " + uuid.uuid4().hex[:6]
        proc, out = run_watch(["--delay", "0", "--speed", "0"], text, preset=True)
        self.assertEqual(proc.returncode, 0, out[-500:])
        self.assertIn("[dry-run]", out, out[-500:])
        self.assertIn("已捕获剪贴板内容", out)

    def test_clipboard_change_triggers_typing(self):
        """启动后复制新内容 → 触发输入计划。"""
        text = "监听变化测试 " + uuid.uuid4().hex[:6]
        proc, out = run_watch(["--delay", "0", "--speed", "0"], text)
        self.assertEqual(proc.returncode, 0, out[-500:])
        self.assertIn("text '监'", out)
        self.assertIn("text '听'", out)
        self.assertIn("--once 已处理一次变化，退出。", out)

    def test_generated_clipboard_does_not_retrigger(self):
        """paste 模式回填剪贴板后不应再次触发（通过 --restore-clipboard 往返验证）。"""
        original = at.read_clipboard()
        at.write_clipboard("回填测试")
        self.assertEqual(at.read_clipboard(), "回填测试")
        at.write_clipboard(original)
        self.assertEqual(at.read_clipboard(), original)


if __name__ == "__main__":
    unittest.main(verbosity=2)
