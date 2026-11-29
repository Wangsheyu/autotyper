#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
真实端到端测试（会抢占屏幕焦点，工作时请勿运行）。

做法：打开一个 TextEdit 临时文档 → 启动 autotype.py →
      用「不带脚本标记的 ⌃⌥⌘N / ⌘V」模拟真实用户按键 → 通过辅助功能(AX)读取文档内容比对。

运行：python3 tests/e2e_mac.py
退出码：0 全部通过；1 失败；77 跳过（无权限 / TextEdit 正被使用 / 焦点被打断）。
"""

import ctypes
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import autotype as at  # noqa: E402

KEY_A = 0
KEY_C = 8
KEY_D = 2
KEY_DELETE = 51
KEY_W = 13

AUTOTYPE = os.path.join(ROOT, "autotype.py")
UTF8 = 0x08000100


class FocusLost(Exception):
    """焦点离开测试文档时抛出，立即跳过剩余用例（避免把字打到别的 App）。"""


# ---------------------------------------------------------------- 辅助功能读取

def _ax():
    at._Framework.load()
    cf, ax = at._Framework.cf, at._Framework.ax
    ax.AXUIElementCreateSystemWide.restype = ctypes.c_void_p
    ax.AXUIElementCreateApplication.restype = ctypes.c_void_p
    ax.AXUIElementCreateApplication.argtypes = [ctypes.c_int32]
    ax.AXUIElementCopyAttributeValue.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    ax.AXUIElementCopyAttributeValue.restype = ctypes.c_int32
    cf.CFGetTypeID.argtypes = [ctypes.c_void_p]
    cf.CFGetTypeID.restype = ctypes.c_ulong
    return cf, ax


def _cfstr(text):
    cf, _ = _ax()
    return cf.CFStringCreateWithCString(None, text.encode("utf-8"), UTF8)


def _attr(element, name):
    cf, ax = _ax()
    ref = ctypes.c_void_p()
    err = ax.AXUIElementCopyAttributeValue(element, _cfstr(name), ctypes.byref(ref))
    return (ref if err == 0 else None)


def _string(ref):
    if not ref or not ref.value:
        return None
    cf, _ = _ax()
    if cf.CFGetTypeID(ref) != cf.CFStringGetTypeID():
        return None
    length = cf.CFStringGetLength(ref)
    size = cf.CFStringGetMaximumSizeForEncoding(length, UTF8) + 1
    buf = ctypes.create_string_buffer(size)
    ok = cf.CFStringGetCString(ref, buf, size, UTF8)
    cf.CFRelease(ref)
    return buf.value.decode("utf-8", "replace") if ok else None


def textedit_pid():
    """TextEdit 进程号；没有则 None。"""
    out = subprocess.run(["pgrep", "-x", "TextEdit"], capture_output=True, text=True).stdout.split()
    return int(out[0]) if out else None


def focused_role(pid):
    _, ax = _ax()
    element = _attr(ax.AXUIElementCreateApplication(pid), "AXFocusedUIElement")
    return _string(_attr(element, "AXRole")) if element else None


def focused_value(pid):
    _, ax = _ax()
    element = _attr(ax.AXUIElementCreateApplication(pid), "AXFocusedUIElement")
    return _string(_attr(element, "AXValue")) if element else None


def clear_field() -> None:
    post(KEY_A, at.FLAG_CMD)
    time.sleep(0.2)
    post(KEY_DELETE)
    time.sleep(0.25)


# ---------------------------------------------------------------- 按键注入

def post(keycode, flags=0):
    at.Typer(esc_abort=False)._post_key(keycode, flags)


def hold_key(keycode, seconds):
    at._Framework.load()
    cg, cf = at._Framework.cg, at._Framework.cf
    down = cg.CGEventCreateKeyboardEvent(None, keycode, True)
    cg.CGEventPost(at.TAP_HID, down)
    cf.CFRelease(down)
    time.sleep(seconds)
    up = cg.CGEventCreateKeyboardEvent(None, keycode, False)
    cg.CGEventPost(at.TAP_HID, up)
    cf.CFRelease(up)


def _raw(keycode, down, flags=0):
    """发一个「不带脚本标记」的按键，等价于真人按键（脚本的快捷键监听会拦截它）。"""
    at._Framework.load()
    cg, cf = at._Framework.cg, at._Framework.cf
    ev = cg.CGEventCreateKeyboardEvent(None, keycode, down)
    if flags:
        cg.CGEventSetFlags(ev, flags)
    cg.CGEventPost(at.TAP_HID, ev)
    cf.CFRelease(ev)


MODIFIER_KEYCODES = (
    (at.FLAG_CTRL, at.KEY_CTRL),
    (at.FLAG_OPT, at.KEY_OPT),
    (at.FLAG_SHIFT, at.KEY_SHIFT),
    (at.FLAG_CMD, at.KEY_CMD),
)


def user_hotkey(hold=0.05, name=None):
    """
    模拟真人按脚本的开始快捷键（默认 ⌃⌥⌘N）。

    修饰键逐个按下（flags 逐级累加）→ 主键按下/松开 → 修饰键逆序松开，
    和真实手指顺序一致，不会给系统留下「修饰键一直按着」的状态。
    """
    name = name or at.DEFAULT_HOTKEY
    required = at.HOTKEY_FLAGS[name]
    keycode = at.HOTKEY_KEYCODES[name]
    held = []
    for flag, modifier in MODIFIER_KEYCODES:
        if required & flag:
            held.append((flag, modifier))
            _raw(modifier, True, at.cumulative_flag(required, flag))
    time.sleep(hold)
    _raw(keycode, True, required)
    time.sleep(hold)
    _raw(keycode, False, required)
    for _flag, modifier in reversed(held):
        _raw(modifier, False, 0)
    time.sleep(0.2)


def user_cmd_v(hold=0.06):
    """模拟真人按普通 ⌘V（原生粘贴，测试脚本不该拦截它）。"""
    _raw(at.KEY_CMD, True, at.FLAG_CMD)
    time.sleep(hold)
    _raw(at.KEY_V, True, at.FLAG_CMD)
    time.sleep(hold)
    _raw(at.KEY_V, False, at.FLAG_CMD)
    time.sleep(hold)
    _raw(at.KEY_CMD, False, 0)
    time.sleep(0.2)


# ---------------------------------------------------------------- 被测进程

def start(*args):
    return subprocess.Popen([sys.executable, AUTOTYPE, *args],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def finish(proc, timeout=40):
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, _ = proc.communicate()
    return proc.returncode, out


PROBE = "∎"      # 探针字符：用来确认按键真的会落进本文档，随后立即删掉


def ensure_target(pid, where, doc_path=""):
    """
    确认「模拟按键确实会落进这个 TextEdit 文档」，并清空内容。

    AX 里的焦点不等于键盘焦点（窗口可能被别的窗口挡住），所以用一个只有本文档
    才会出现的探针字符做真实验证；验证失败就重新激活 TextEdit 再试。
    """
    for _ in range(6):
        if textedit_pid() != pid:
            raise FocusLost(f"{where}: TextEdit 已退出")
        if focused_role(pid) == "AXTextArea" and focused_value(pid) is not None:
            at.Typer(speed=0, jitter=False, esc_abort=False).type_text(PROBE)
            time.sleep(0.35)
            value = focused_value(pid) or ""
            if value.endswith(PROBE):
                post(KEY_DELETE)
                time.sleep(0.2)
                post(KEY_A, at.FLAG_CMD)       # 清空整篇
                time.sleep(0.15)
                post(KEY_DELETE)
                time.sleep(0.25)
                return True
        if doc_path:
            subprocess.run(["open", "-a", "TextEdit", doc_path], check=False)
        time.sleep(0.8)
    raise FocusLost(f"{where}: 模拟按键没有落进 TextEdit（窗口未获得键盘焦点）")


def main() -> int:
    if at.is_accessibility_trusted() is not True:
        print("SKIP: 当前进程没有辅助功能权限，无法进行真实按键测试")
        return 77
    if textedit_pid() is not None:
        print("SKIP: 检测到 TextEdit 正在运行（可能有你的文档），为避免打扰跳过测试")
        return 77

    original_clipboard = at.read_clipboard()
    input_source_before = at._InputSource.current_id()
    fd, doc_path = tempfile.mkstemp(suffix=".txt", prefix="autotype_e2e_")
    os.close(fd)
    checks: list[tuple[str, bool, str]] = []
    skipped = False
    pid = None

    try:
        subprocess.run(["open", "-a", "TextEdit", doc_path], check=False)
        pid = None
        for _ in range(40):
            time.sleep(0.4)
            pid = textedit_pid()
            if pid and focused_role(pid) == "AXTextArea":
                break
        if not pid or focused_role(pid) != "AXTextArea":
            print("SKIP: TextEdit 文本区没有拿到焦点，跳过测试")
            return 77
        print(f"目标窗口就绪：TextEdit pid={pid}")

        # ---------- A. 逐字输入 + ⌃⌥⌘N 触发 ----------
        ensure_target(pid, "A", doc_path)
        at.write_clipboard("原生粘贴不应出现")
        typed = "⌃⌥⌘N 触发 type 测试 123\n第二行 line2"
        proc = start("--text", typed, "--speed", "80", "--no-jitter", "--newline", "enter")
        time.sleep(1.6)
        user_hotkey()
        rc, out = finish(proc)
        time.sleep(0.5)
        got = at.normalize_newlines(focused_value(pid) or "")
        checks.append(("A ⌃⌥⌘N 触发逐字输入（中文/数字/换行）", got == typed, f"期望 {typed!r} / 实际 {got!r}"))
        checks.append(("A 触发用的快捷键被接管，没有额外原生粘贴", "原生粘贴不应出现" not in got, got))
        checks.append(("A 退出码为 0", rc == 0, out[-300:]))

        # ---------- B. 超长文本自动改用粘贴 ----------
        ensure_target(pid, "B", doc_path)

        long_text = "超长文本自动粘贴测试。" * 40          # 440 字，显式打开 400 字阈值
        proc = start("--text", long_text, "--speed", "50", "--auto-paste-chars", "400")
        time.sleep(1.6)
        user_hotkey()
        rc, out = finish(proc, timeout=60)
        time.sleep(0.5)
        got = focused_value(pid) or ""
        checks.append(("B 超长文本自动切换粘贴", "自动改用粘贴" in out, out[-300:]))
        checks.append(("B 超长文本内容完整", got == long_text, f"len={len(got)} / {len(long_text)}"))
        checks.append(("B 退出码为 0", rc == 0, out[-200:]))

        # ---------- C. 剪贴板监听 + ⌃⌥⌘N ----------
        ensure_target(pid, "C", doc_path)

        watch_text = "监听模式 watch 测试"
        proc = start("--once", "--speed", "80", "--no-jitter", "--poll", "0.1")
        time.sleep(1.5)
        at.write_clipboard(watch_text)
        time.sleep(1.0)
        ensure_target(pid, "C-before-v", doc_path)   # 按快捷键前立刻再确认一次焦点
        user_hotkey()
        rc, out = finish(proc)
        time.sleep(0.4)
        got = at.normalize_newlines(focused_value(pid) or "")
        checks.append(("C 监听剪贴板后按 ⌃⌥⌘N 输入", got == watch_text, f"期望 {watch_text!r} / 实际 {got!r}"))
        checks.append(("C --once 处理一次后退出", rc == 0, f"rc={rc} out={out.strip()[-300:]}"))

        # ---------- D. 没有待输入内容时，普通 ⌘V 必须照常原生粘贴 ----------
        ensure_target(pid, "D", doc_path)

        native = "原生粘贴应当生效"
        at.write_clipboard(native)
        proc = start("--once", "--poll", "5")        # 轮询很慢：脚本还没捕获到这次复制
        time.sleep(1.2)
        user_cmd_v()
        time.sleep(0.6)
        got = focused_value(pid) or ""
        checks.append(("D 未武装时 ⌘V 照常原生粘贴（快捷键监听不误伤）", got == native,
                       f"期望 {native!r} / 实际 {got!r}"))
        proc.kill()
        finish(proc, timeout=5)

        # ---------- G. 待命中普通 ⌘V 不被拦截，⌘⇧V 才触发 ----------
        ensure_target(pid, "G", doc_path)
        pasted = "原生粘贴照旧"
        triggered_text = "再按快捷键输入"
        at.write_clipboard(pasted)
        proc = start("--text", triggered_text, "--speed", "80", "--no-jitter")
        time.sleep(1.6)
        user_cmd_v()                       # 普通 ⌘V：应当原生粘贴
        time.sleep(0.7)
        after_native = at.normalize_newlines(focused_value(pid) or "")
        still_waiting = proc.poll() is None
        user_hotkey()                      # ⌘⇧V：现在才触发脚本
        rc, out = finish(proc)
        time.sleep(0.4)
        final = at.normalize_newlines(focused_value(pid) or "")
        checks.append(("G 待命中普通 ⌘V 仍原生粘贴", after_native == pasted,
                       f"期望 {pasted!r} / 实际 {after_native!r}"))
        checks.append(("G 普通 ⌘V 不会误触发起始信号", still_waiting, "脚本被普通 ⌘V 提前触发了"))
        checks.append(("G ⌃⌥⌘N 才触发输入，内容接在粘贴后", final == pasted + triggered_text,
                       f"期望 {pasted + triggered_text!r} / 实际 {final!r}"))

        # ---------- E. 倒计时触发（旧行为仍可用） ----------
        ensure_target(pid, "E", doc_path)

        text_e = "倒计时模式仍然可用"
        proc = start("--text", text_e, "--trigger", "delay", "--delay", "1",
                     "--speed", "80", "--no-jitter")
        rc, out = finish(proc, timeout=40)
        time.sleep(0.4)
        got = at.normalize_newlines(focused_value(pid) or "")
        checks.append(("E --trigger delay 倒计时方式", got == text_e, f"期望 {text_e!r} / 实际 {got!r}"))

        # ---------- F. Esc 中止 ----------
        ensure_target(pid, "F", doc_path)

        proc = start("--text", "x" * 200, "--speed", "3")
        time.sleep(1.5)
        user_hotkey()
        time.sleep(1.0)
        hold_key(at.KEY_ESC, 0.8)
        rc, out = finish(proc, timeout=25)
        checks.append(("F Esc 可中止输入", "已按 Esc" in out, out[-300:]))
    except FocusLost as exc:
        print(f"SKIP: {exc}")
        skipped = True
    except Exception as exc:
        checks.append(("测试脚本异常", False, repr(exc)))
    finally:
        try:
            post(KEY_W, at.FLAG_CMD)
            time.sleep(0.8)
            post(KEY_D, at.FLAG_CMD)
            time.sleep(0.4)
        except Exception:
            pass
        subprocess.run(["pkill", "-x", "TextEdit"], check=False)
        at.write_clipboard(original_clipboard)
        after = at._InputSource.current_id()
        print(f"输入法：{input_source_before} -> {after}"
              + ("" if input_source_before == after else "  ⚠️ 未恢复"))
        try:
            os.unlink(doc_path)
        except OSError:
            pass

    print("\n== 端到端测试结果 ==")
    failed = 0
    for name, ok, detail in checks:
        print(f"{'✓' if ok else '✗'} {name}" + ("" if ok else f"  —— {detail}"))
        failed += 0 if ok else 1
    if skipped:
        print("结论：测试被跳过（焦点被打断），未发现失败项")
        return 77
    print(f"结论：{'全部通过' if failed == 0 else f'{failed} 项失败'}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
