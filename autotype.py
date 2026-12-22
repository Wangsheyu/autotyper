#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
autotype.py —— 自动打字机（v1.6.5，macOS + Windows）

把「你复制到剪贴板的文本」输入到当前获得焦点的输入框（网页、聊天框、任意 App）。

基本流程（没有倒计时）：
    1. 运行脚本：macOS  python3 autotype.py      Windows  双击 start-autotype.bat
    2. 复制一段文字（macOS ⌘C / Windows Ctrl+C）
    3. 用鼠标点一下网页输入框
    4. 按下快捷键 —— 这一次按键会被脚本接管，不是原生粘贴，而是由脚本把文字逐字敲进去
       macOS   默认 ⌃⌥⌘N，可用 --hotkey 换成 ⌘⌥N / ⌘⇧V / ⌘V
       Windows 默认 Ctrl+Alt+Shift+N，可用 --hotkey 换成 Ctrl+Alt+N

依赖：只用系统自带能力，无需 pip 安装任何东西。
    macOS    pbpaste / pbcopy + CoreGraphics + CoreFoundation
    Windows  user32（SendInput / RegisterHotKey / 剪贴板）+ kernel32

⚠️ macOS 首次运行需要给「终端」授予「辅助功能」权限，否则系统会静默丢弃模拟按键、
   也无法监听快捷键：
   系统设置 → 隐私与安全性 → 辅助功能 → 打开你的终端 App（Terminal / iTerm / VS Code 等）
   如果还是不行，再把 python3 可执行文件本身也加进去：
     /Library/Frameworks/Python.framework/Versions/3.14/bin/python3
   Windows 不需要额外授权；但如果目标窗口是「以管理员身份运行」的，普通进程无法向它注入
   按键（Windows 的 UIPI 限制），请让两边权限一致。
   运行 python3 autotype.py --selftest 可以检查环境是否就绪。

💡 关于中文输入法：macOS 逐字打字会「临时切到英文键盘布局(ABC) → 打字 → 切回原输入法」，
   避免按键被输入法当成拼音吞掉；Windows 用 KEYEVENTF_UNICODE 直接注入 Unicode 码元，
   与键盘布局和输入法都无关，不需要切换。

💡 关于输入方式：默认一律「逐字输入」（合成键盘事件，不碰剪贴板），所以对禁用了粘贴的
   输入框（如学习通答题框）也能照常输入。粘贴方式需要显式指定：--method paste，
   或 --auto-paste-chars N 让超长文本自动改用粘贴。

常用示例（macOS 用 python3，Windows 用 python 或 py）：
    autotype.py                          # 监听剪贴板（主用法）
    autotype.py --text "你好，世界"       # 直接输入指定文本（同样按快捷键开始）
    autotype.py --file note.txt          # 输入文件内容
    autotype.py --method paste           # 一律用「粘贴」
    autotype.py --trigger delay --delay 3  # 老行为：倒计时后输入
    autotype.py --hotkey ctrl-alt-n      # Windows 改用 Ctrl+Alt+N
    autotype.py --hotkey cmd-opt-n       # macOS 改用 ⌘⌥N
    autotype.py --trigger now            # 复制后立刻输入（不等待快捷键）
    autotype.py --newline enter          # 回车换行（单行输入框慎用，会触发提交）
    autotype.py --click 640,420          # 先点一下屏幕坐标再输入
    autotype.py --dry-run --text "abc"   # 只打印计划，不动键盘
    autotype.py --selftest               # 检查环境与权限

按 Ctrl+C 可退出；打字过程中按 Esc 可立即中止。
"""

from __future__ import annotations

import argparse
import ctypes
import random
import subprocess
import sys
import time

# ---------------------------------------------------------------- 常量

IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform == "win32"

# Windows 下把输出重定向到文件/管道时，Python 会退回系统代码页（简体中文 = GBK），
# ⌘ ✓ ⚠ 这类符号编不出来会直接抛 UnicodeEncodeError。这里统一兜底：
# 编不了的字符替换成 ? 而不是崩，另外下面的提示改用 ASCII 标记。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors="replace")
    except (AttributeError, ValueError, OSError):
        pass

OK_MARK = "✓" if not IS_WIN else "[OK]"
BAD_MARK = "✗" if not IS_WIN else "[X]"
WARN_MARK = "⚠️" if not IS_WIN else "[!]"

# Windows 虚拟键/修饰键常量（纯整数，放在这里让两台平台共用同一份快捷键表结构）
VK_RETURN = 0x0D
VK_TAB = 0x09
VK_ESCAPE = 0x1B
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12          # Alt
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_V = 0x56
VK_N = 0x4E
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

KEY_RETURN = 36
KEY_TAB = 48
KEY_V = 9
KEY_N = 45                  # 字母 N
KEY_ESC = 53
KEY_CMD = 55                   # 左 Command
KEY_SHIFT = 56                 # 左 Shift
KEY_OPT = 58                   # 左 Option
KEY_CTRL = 59                  # 左 Control
MODIFIER_KEYS = (KEY_CMD, KEY_SHIFT, KEY_OPT, KEY_CTRL)

FLAG_SHIFT = 0x00020000
FLAG_CTRL = 0x00040000
FLAG_OPT = 0x00080000
FLAG_CMD = 0x00100000
MODIFIER_FLAGS = FLAG_SHIFT | FLAG_CTRL | FLAG_OPT | FLAG_CMD


def cumulative_flag(required: int, up_to: int) -> int:
    """
    按下修饰键时的 flags 值：包含 required 里排在 up_to 之前（含自身）的所有修饰键。

    真实键盘上先按下的修饰键不可能带上后面才按下的修饰键，合成事件也照这个来，
    免得某些 App 把「一上来就带全套 flags 的 ⌘」识别成异常输入。
    """
    order = (FLAG_CTRL, FLAG_OPT, FLAG_SHIFT, FLAG_CMD)
    total = 0
    for flag in order:
        if required & flag:
            total |= flag
        if flag == up_to:
            break
    return total

TAP_HID = 0                    # kCGHIDEventTap
SRC_HID_STATE = 1              # kCGEventSourceStateHIDSystemState

MOUSE_MOVE = 5                 # kCGEventMouseMoved
MOUSE_DOWN = 1                 # kCGEventLeftMouseDown
MOUSE_UP = 2                   # kCGEventLeftMouseUp
MOUSE_BUTTON_LEFT = 0

EVENT_KEYDOWN = 10             # kCGEventKeyDown
EVENT_KEYUP = 11               # kCGEventKeyUp
EVENT_TAP_DISABLED = (0xFFFFFFFE, 0xFFFFFFFF)   # kCGEventTapDisabledByTimeout / ByUserInput

FIELD_KEYCODE = 9              # kCGKeyboardEventKeycode
FIELD_USER_DATA = 42           # kCGEventSourceUserData：给自己的合成事件打标记

TAP_SESSION = 1                # kCGSessionEventTap
TAP_HEAD = 0                   # kCGHeadInsertEventTap
TAP_OPTION_DEFAULT = 0         # kCGEventTapOptionDefault（可拦截、可修改）

EVENT_MAGIC = 0x4155544F       # "AUTO"：脚本自己发出的事件，监听时直接放行

NEWLINE_CHOICES = ("shift-enter", "enter", "space", "skip")
NEWLINE_HELP = {
    "shift-enter": "Shift+回车 换行（网页聊天框推荐，默认）",
    "enter": "回车换行（<textarea> 可用；单行输入框会提交表单）",
    "space": "把换行变成空格",
    "skip": "丢弃换行（所有内容连成一行）",
}

# 名称 -> (显示名, 需要的修饰键, 按键 keycode)
# macOS 用 CGEvent 的修饰键标志，Windows 用 RegisterHotKey 的 MOD_* 常量
MAC_HOTKEYS = {
    # 默认用三修饰键：⌃⌥⌘N。⌥⌘N 在 Finder 里是「新建智能文件夹」，会和系统撞车
    "ctrl-opt-cmd-n": ("⌃⌥⌘N", FLAG_CTRL | FLAG_OPT | FLAG_CMD, KEY_N),
    "cmd-opt-n":   ("⌘⌥N", FLAG_CMD | FLAG_OPT, KEY_N),
    "cmd-shift-v": ("⌘⇧V", FLAG_CMD | FLAG_SHIFT, KEY_V),
    "cmd-v":       ("⌘V", FLAG_CMD, KEY_V),
}
WIN_HOTKEYS = {
    # Ctrl+Alt+Shift+N：Windows 自身和常见软件都不占用，也不会和 Ctrl+V 粘贴冲突
    "ctrl-alt-shift-n": ("Ctrl+Alt+Shift+N", MOD_CONTROL | MOD_ALT | MOD_SHIFT, VK_N),
    "ctrl-alt-n":       ("Ctrl+Alt+N", MOD_CONTROL | MOD_ALT, VK_N),
}

DEFAULT_MAC_HOTKEY = "ctrl-opt-cmd-n"
DEFAULT_WIN_HOTKEY = "ctrl-alt-shift-n"
HOTKEYS = WIN_HOTKEYS if IS_WIN else MAC_HOTKEYS
DEFAULT_HOTKEY = WIN_HOTKEYS_DEFAULT = DEFAULT_WIN_HOTKEY if IS_WIN else DEFAULT_MAC_HOTKEY
HOTKEY_CHOICES = tuple(HOTKEYS)
HOTKEY_LABELS = {name: spec[0] for name, spec in HOTKEYS.items()}
DEFAULT_LABEL = HOTKEY_LABELS[DEFAULT_HOTKEY]
PASTE_LABEL = "⌘V" if IS_MAC else "Ctrl+V"          # 粘贴键的显示写法
RUN_HINT = "python3 autotype.py" if IS_MAC else "python autotype.py"
HOTKEY_FLAGS = {name: spec[1] for name, spec in HOTKEYS.items()}
HOTKEY_KEYCODES = {name: spec[2] for name, spec in HOTKEYS.items()}

TRIGGER_CHOICES = ("hotkey", "delay", "now")
# 兼容旧写法：--trigger cmd-v / cmd-shift-v 等价于 --trigger hotkey
TRIGGER_ALIASES = {name: "hotkey" for name in HOTKEYS}
TRIGGER_HELP = {
    "hotkey": f"复制后按快捷键开始输入（默认 {DEFAULT_LABEL}；这一次按键由脚本接管）",
    "delay": "复制后倒计时 --delay 秒自动开始（旧行为）",
    "now": "复制后立即输入，不等待任何操作",
}

DEFAULT_AUTO_PASTE_CHARS = 0     # 0 = 关闭自动切换：默认始终逐字输入，不碰剪贴板

# 打字前优先切换到的英文键盘布局（避免中文输入法吞掉按键）
ASCII_LAYOUT_IDS = ("com.apple.keylayout.ABC", "com.apple.keylayout.US",
                    "com.apple.keylayout.USExtended")


# ---------------------------------------------------------------- 文本处理（纯函数，方便测试）

def normalize_newlines(text: str) -> str:
    """把 \r\n / \r 统一成 \n。"""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def sanitize_text(text: str) -> str:
    """
    把孤立代理字符换成 ?。

    Python 字符串里的 emoji 是单个码点（U+1F600），所以凡是落在 D800–DFFF 的
    一定是「配对失败」的半截代理——通常来自管道里读到的坏 UTF-8（surrogateescape）。
    这种字符无法编码成 UTF-16，注入阶段会直接抛 UnicodeEncodeError 打到一半崩，
    所以宁可用 ? 顶上。
    """
    if any("\ud800" <= ch <= "\udfff" for ch in text):
        text = "".join("?" if "\ud800" <= ch <= "\udfff" else ch for ch in text)
    return text


def clean_text(text: str, strip: bool = True) -> str:
    """清理文本：统一换行、剔除孤立代理；默认去掉结尾多余换行（避免多敲一个回车把消息发出去）。"""
    text = sanitize_text(text)
    text = normalize_newlines(text)
    if strip:
        text = text.rstrip("\n ")
    return text


def choose_method(method: str, text: str, threshold: int) -> str:
    """决定实际输入方式：极长文本自动改用 paste（threshold<=0 表示不自动切换）。"""
    if method == "paste":
        return "paste"
    if threshold and len(text) >= threshold:
        return "paste"
    return "type"


def plan_tokens(text: str, newline: str = "shift-enter") -> list[tuple]:
    """
    把文本翻译成按键序列（token）。

    token 形式：
        ("text", "字")            —— 用 Unicode 键盘事件输入一个字
        ("key", keycode, flags)   —— 输入一个功能键（回车/Shift+回车等）
    """
    if newline not in NEWLINE_CHOICES:
        raise ValueError(f"未知的换行模式: {newline!r}")
    tokens: list[tuple] = []
    for ch in normalize_newlines(text):
        if ch == "\n":
            if newline == "shift-enter":
                tokens.append(("key", KEY_RETURN, FLAG_SHIFT))
            elif newline == "enter":
                tokens.append(("key", KEY_RETURN, 0))
            elif newline == "space":
                tokens.append(("text", " "))
            # skip: 什么都不加
        elif ch == "\t":
            tokens.extend([("text", " ")] * 4)  # Tab 在网页里会切换焦点，统一换成 4 个空格
        else:
            tokens.append(("text", ch))
    return tokens


def print_plan(tokens) -> None:
    """打印按键计划（--dry-run 用），两个平台的 Typer 共用。"""
    print(f"[dry-run] 共 {len(tokens)} 个按键动作：")
    for tok in tokens:
        if tok[0] == "text":
            print(f"  text {safe_display(repr(tok[1]))}")
        else:
            print(f"  key  keycode={tok[1]} flags=0x{tok[2]:x}")


def estimate_seconds(text: str, newline: str, speed: float) -> float:
    """粗略估计逐字输入耗时（含随机抖动）。"""
    if speed <= 0:
        return 0.0
    return len(plan_tokens(text, newline)) / speed * 1.15


def stdout_encoding() -> str:
    """当前标准输出的编码；拿不到时按 UTF-8 处理。"""
    return getattr(sys.stdout, "encoding", None) or "utf-8"


def safe_display(text: str) -> str:
    """
    把当前终端编码表示不了的字符换成 Unicode 转义写法（反斜杠 + u/U + 码位）。

    GBK 控制台下 emoji 会被写成 ?，看起来像「内容已经坏了」——但注入本身是好的，
    只是显示不出来。换成转义写法后，既看得懂又不骗人。
    """
    encoding = stdout_encoding()
    try:
        text.encode(encoding)
        return text
    except (UnicodeEncodeError, LookupError):
        out = []
        for ch in text:
            try:
                ch.encode(encoding)
                out.append(ch)
            except (UnicodeEncodeError, LookupError):
                out.append(ch.encode("unicode_escape").decode("ascii"))
        return "".join(out)


def preview(text: str, width: int = 32) -> str:
    """生成一行摘要，用于终端提示（不在这里转义，交给 safe_display）。"""
    marker = "⏎"
    try:
        marker.encode(stdout_encoding())
    except (UnicodeEncodeError, LookupError):
        marker = "\\n"          # GBK 没有 ⏎，退回 \n 的写法
    flat = text.replace("\n", marker)
    return flat if len(flat) <= width else flat[:width] + "…"


# ---------------------------------------------------------------- macOS 系统接口

class _Framework:
    """懒加载 CoreGraphics / ApplicationServices / CoreFoundation。"""

    cg = None
    ax = None
    cf = None
    _default_mode = None

    @classmethod
    def load(cls):
        if cls.cg is not None:
            return
        if sys.platform != "darwin":
            raise SystemExit("autotype.py 只支持 macOS。")
        cls.cg = ctypes.CDLL(
            "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
        )
        cls.cf = ctypes.CDLL(
            "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
        )
        cls.ax = ctypes.CDLL(
            "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
        )
        cls._declare()

    @classmethod
    def _declare(cls):
        cg, ax, cf = cls.cg, cls.ax, cls.cf

        cg.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
        cg.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
        cg.CGEventKeyboardSetUnicodeString.argtypes = [
            ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_uint16)
        ]
        cg.CGEventKeyboardSetUnicodeString.restype = None
        cg.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        cg.CGEventSetFlags.restype = None
        cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
        cg.CGEventPost.restype = None
        cg.CGEventSourceKeyState.argtypes = [ctypes.c_int32, ctypes.c_uint16]
        cg.CGEventSourceKeyState.restype = ctypes.c_bool
        cg.CGEventCreateMouseEvent.restype = ctypes.c_void_p
        cg.CGEventCreateMouseEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                                               ctypes.c_void_p, ctypes.c_uint32]
        cg.CGEventGetIntegerValueField.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        cg.CGEventGetIntegerValueField.restype = ctypes.c_int64
        cg.CGEventSetIntegerValueField.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int64]
        cg.CGEventSetIntegerValueField.restype = None
        cg.CGEventGetFlags.argtypes = [ctypes.c_void_p]
        cg.CGEventGetFlags.restype = ctypes.c_uint64
        cg.CGEventTapCreate.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
                                        ctypes.c_uint64, ctypes.c_void_p, ctypes.c_void_p]
        cg.CGEventTapCreate.restype = ctypes.c_void_p
        cg.CGEventTapEnable.argtypes = [ctypes.c_void_p, ctypes.c_bool]
        cg.CGEventTapEnable.restype = None
        cg.CGEventTapIsEnabled.argtypes = [ctypes.c_void_p]
        cg.CGEventTapIsEnabled.restype = ctypes.c_bool

        cf.CFRelease.argtypes = [ctypes.c_void_p]
        cf.CFRelease.restype = None
        cf.CFRetain.argtypes = [ctypes.c_void_p]
        cf.CFRetain.restype = ctypes.c_void_p
        cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
        cf.CFStringCreateWithCString.restype = ctypes.c_void_p
        cf.CFStringGetLength.argtypes = [ctypes.c_void_p]
        cf.CFStringGetLength.restype = ctypes.c_long
        cf.CFStringGetMaximumSizeForEncoding.argtypes = [ctypes.c_long, ctypes.c_uint32]
        cf.CFStringGetMaximumSizeForEncoding.restype = ctypes.c_long
        cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p,
                                          ctypes.c_long, ctypes.c_uint32]
        cf.CFStringGetCString.restype = ctypes.c_bool
        cf.CFArrayGetCount.argtypes = [ctypes.c_void_p]
        cf.CFArrayGetCount.restype = ctypes.c_long
        cf.CFArrayGetValueAtIndex.argtypes = [ctypes.c_void_p, ctypes.c_long]
        cf.CFArrayGetValueAtIndex.restype = ctypes.c_void_p
        cf.CFMachPortCreateRunLoopSource.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long]
        cf.CFMachPortCreateRunLoopSource.restype = ctypes.c_void_p
        cf.CFMachPortInvalidate.argtypes = [ctypes.c_void_p]
        cf.CFMachPortInvalidate.restype = None
        cf.CFRunLoopGetCurrent.restype = ctypes.c_void_p
        cf.CFRunLoopAddSource.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        cf.CFRunLoopAddSource.restype = None
        cf.CFRunLoopRemoveSource.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        cf.CFRunLoopRemoveSource.restype = None
        cf.CFRunLoopRunInMode.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_bool]
        cf.CFRunLoopRunInMode.restype = ctypes.c_int32

        try:
            ax.AXIsProcessTrusted.restype = ctypes.c_bool
            ax.AXIsProcessTrusted.argtypes = []
        except AttributeError:      # 异常情况：权限状态未知
            ax.AXIsProcessTrusted = None

    @classmethod
    def default_mode(cls):
        """kCFRunLoopDefaultMode（CFStringRef）。"""
        if cls._default_mode is None:
            cls.load()
            try:
                cls._default_mode = ctypes.c_void_p.in_dll(cls.cf, "kCFRunLoopDefaultMode").value
            except ValueError:
                cls._default_mode = cls.cf.CFStringCreateWithCString(
                    None, b"kCFRunLoopDefaultMode", 0x08000100)
        return cls._default_mode


class CGPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


def is_accessibility_trusted() -> bool | None:
    """返回当前进程是否已获得「辅助功能」授权；None 表示无法判断。"""
    try:
        _Framework.load()
    except (SystemExit, OSError):
        return None
    fn = _Framework.ax.AXIsProcessTrusted
    if fn is None:
        return None
    try:
        return bool(fn())
    except Exception:
        return None


def read_clipboard() -> str:
    """读取文本剪贴板（macOS pbpaste）。"""
    for cmd in (["pbpaste", "-Prefer", "txt"], ["pbpaste"]):
        try:
            out = subprocess.run(cmd, capture_output=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            continue
        if out.returncode == 0:
            return out.stdout.decode("utf-8", errors="replace")
    return ""


def write_clipboard(text: str) -> bool:
    """写入文本剪贴板（macOS pbcopy）。"""
    try:
        subprocess.run(["pbcopy"], input=text.encode("utf-8"), timeout=5, check=True)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


# ---------------------------------------------------------------- 输入法(输入源)管理

class _InputSource:
    """封装 HIToolbox 的输入源查询/切换（用于打字前临时避开中文输入法）。"""

    HITOOLBOX = ("/System/Library/Frameworks/Carbon.framework/Frameworks/"
                 "HIToolbox.framework/HIToolbox")
    UTF8 = 0x08000100

    _lib = None
    _id_key = None

    @classmethod
    def load(cls) -> bool:
        if cls._lib is not None:
            return True
        try:
            _Framework.load()
            lib = ctypes.CDLL(cls.HITOOLBOX)
        except OSError:
            return False
        lib.TISCreateInputSourceList.argtypes = [ctypes.c_void_p, ctypes.c_bool]
        lib.TISCreateInputSourceList.restype = ctypes.c_void_p
        lib.TISGetInputSourceProperty.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        lib.TISGetInputSourceProperty.restype = ctypes.c_void_p
        lib.TISCopyCurrentKeyboardInputSource.restype = ctypes.c_void_p
        lib.TISSelectInputSource.argtypes = [ctypes.c_void_p]
        lib.TISSelectInputSource.restype = ctypes.c_int32
        cls._lib = lib
        try:
            cls._id_key = ctypes.c_void_p.in_dll(lib, "kTISPropertyInputSourceID").value
        except ValueError:
            return False
        return True

    @classmethod
    def cfstr(cls, text: str):
        return _Framework.cf.CFStringCreateWithCString(None, text.encode("utf-8"), cls.UTF8)

    @classmethod
    def cfstr_to_py(cls, ref) -> str | None:
        if not ref:
            return None
        cf = _Framework.cf
        length = cf.CFStringGetLength(ref)
        size = cf.CFStringGetMaximumSizeForEncoding(length, cls.UTF8) + 1
        buf = ctypes.create_string_buffer(size)
        ok = cf.CFStringGetCString(ref, buf, size, cls.UTF8)
        return buf.value.decode("utf-8", "replace") if ok else None

    @classmethod
    def source_id(cls, source) -> str | None:
        if not source:
            return None
        prop = cls._lib.TISGetInputSourceProperty(source, cls._id_key)
        return cls.cfstr_to_py(prop)

    @classmethod
    def current(cls):
        """当前键盘输入源（+1 引用，调用方负责 CFRelease）。"""
        return cls._lib.TISCopyCurrentKeyboardInputSource()

    @classmethod
    def find(cls, wanted_ids):
        """在已安装的输入源里找第一个匹配的；返回 +1 引用的 TISInputSourceRef。"""
        cf, lib = _Framework.cf, cls._lib
        array = lib.TISCreateInputSourceList(None, True)
        if not array:
            return None
        found = None
        try:
            for i in range(cf.CFArrayGetCount(array)):
                src = cf.CFArrayGetValueAtIndex(array, i)
                if cls.source_id(src) in wanted_ids:
                    found = cf.CFRetain(src)
                    break
        finally:
            cf.CFRelease(array)
        return found

    @classmethod
    def select(cls, source) -> bool:
        try:
            return cls._lib.TISSelectInputSource(source) == 0
        except Exception:
            return False

    @classmethod
    def current_id(cls) -> str | None:
        if not cls.load():
            return None
        src = cls.current()
        try:
            return cls.source_id(src)
        finally:
            if src:
                _Framework.cf.CFRelease(src)

    @classmethod
    def ascii_layout_id(cls) -> str | None:
        """返回一个可用的英文键盘布局 ID（没有则 None）。"""
        if not cls.load():
            return None
        for want in ASCII_LAYOUT_IDS:
            src = cls.find([want])
            if src:
                _Framework.cf.CFRelease(src)
                return want
        return None


class InputSourceGuard:
    """
    打字前：如果当前是中文输入法，临时切到英文键盘布局；
    打字后（包括异常/中断）：切回用户原来的输入法。
    """

    def __init__(self, enabled: bool = True, verbose: bool = True):
        self.enabled = enabled
        self.verbose = verbose
        self._original = None
        self.switched = False

    def __enter__(self):
        if not self.enabled or sys.platform != "darwin":
            return self
        if not _InputSource.load():
            return self
        original = None
        target = None
        try:
            original = _InputSource.current()
            current_id = _InputSource.source_id(original)
            if not current_id or current_id.startswith("com.apple.keylayout."):
                # 本来就是英文/其他键盘布局（不是输入法），不用切
                self._original = original
                return self
            target = _InputSource.find(ASCII_LAYOUT_IDS)
            if not target:
                if self.verbose:
                    print("⚠️ 未找到可用的英文键盘布局(ABC/US)，中文按键可能被输入法吞掉，"
                          "建议改用 --method paste")
                return self
            if not _InputSource.select(target):
                if self.verbose:
                    print("⚠️ 切换输入法失败，中文按键可能被输入法吞掉，建议改用 --method paste")
                return self
            time.sleep(0.15)
            now_id = _InputSource.current_id()
            if now_id and now_id.startswith("com.apple.keylayout."):
                self._original = original
                self.switched = True
                if self.verbose:
                    print(f"（输入法 {current_id} → {now_id}，打字结束后自动切回）")
            elif self.verbose:
                print("⚠️ 输入法切换未生效，中文按键可能被输入法吞掉，建议改用 --method paste")
        except Exception as exc:  # 任何异常都不影响打字流程
            if self.verbose:
                print(f"⚠️ 输入法处理异常（忽略）: {exc}")
        finally:
            if target:
                _Framework.cf.CFRelease(target)
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.switched and self._original:
            try:
                _InputSource.select(self._original)
            except Exception:
                pass
        if self._original:
            try:
                _Framework.cf.CFRelease(self._original)
            except Exception:
                pass
        return False


# ---------------------------------------------------------------- 快捷键触发器

class HotkeyTap:
    """
    全局监听快捷键（默认 ⌘⌥N）：命中且处于「待输入」状态时，吞掉这一次按键，
    交给脚本自己把文本输入进去（避免原生粘贴 + 脚本输入 = 两份内容）。

    默认选 ⌘⌥N 而不是 ⌘V：⌘V 是最常用的粘贴，被拦截太危险；⌘⌥N 平时几乎用不到，
    而且和脚本自己用来粘贴的 ⌘V 完全不会撞车。想换可以用 --hotkey。
    """

    def __init__(self, verbose: bool = True, hotkey: str = DEFAULT_MAC_HOTKEY):
        if hotkey not in MAC_HOTKEYS:
            raise ValueError(f"未知快捷键：{hotkey}")
        self.verbose = verbose
        self.hotkey = hotkey
        self.label = HOTKEY_LABELS[hotkey]
        self.required_flags = HOTKEY_FLAGS[hotkey]
        self.keycode = HOTKEY_KEYCODES[hotkey]
        self.available = False
        self.armed = False          # 只有为 True 时才拦截快捷键
        self.busy = False           # 正在注入按键时不拦截
        self.triggered = False
        self._tap = None
        self._source = None
        self._callback = None
        self._swallow_up = False

    # ---- 生命周期

    def start(self) -> bool:
        _Framework.load()
        cg, cf = _Framework.cg, _Framework.cf
        callback_type = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p,
                                         ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p)

        def handler(proxy, event_type, event, user_info):
            try:
                return self._handle(event_type, event)
            except Exception:       # 回调里绝不能抛异常，否则事件可能被丢弃
                return event

        self._callback = callback_type(handler)
        mask = (1 << EVENT_KEYDOWN) | (1 << EVENT_KEYUP)
        tap = cg.CGEventTapCreate(TAP_SESSION, TAP_HEAD, TAP_OPTION_DEFAULT,
                                  mask, self._callback, None)
        if not tap:
            return False
        source = cf.CFMachPortCreateRunLoopSource(None, tap, 0)
        if not source:
            cf.CFRelease(tap)
            return False
        cf.CFRunLoopAddSource(cf.CFRunLoopGetCurrent(), source, _Framework.default_mode())
        cg.CGEventTapEnable(tap, True)
        self._tap, self._source = tap, source
        self.available = True
        return True

    def pump(self, seconds: float = 0.2) -> None:
        """让事件监听真正工作一段时间（同时把控制权交还 Python，便于 Ctrl+C）。"""
        if not self.available:
            time.sleep(seconds)
            return
        try:
            _Framework.cf.CFRunLoopRunInMode(_Framework.default_mode(), seconds, False)
        except Exception:
            time.sleep(seconds)

    def stop(self) -> None:
        if not self._tap:
            return
        cg, cf = _Framework.cg, _Framework.cf
        try:
            cg.CGEventTapEnable(self._tap, False)
            if self._source:
                cf.CFRunLoopRemoveSource(cf.CFRunLoopGetCurrent(), self._source,
                                         _Framework.default_mode())
                cf.CFRelease(self._source)
            cf.CFMachPortInvalidate(self._tap)
            cf.CFRelease(self._tap)
        except Exception:
            pass
        finally:
            self._tap = None
            self._source = None
            self.available = False

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.stop()
        return False

    # ---- 事件处理

    def matches(self, flags: int) -> bool:
        """修饰键必须正好匹配（多按任何一个都不算命中），避免误触发。"""
        return (flags & MODIFIER_FLAGS) == self.required_flags

    def _handle(self, event_type, event):
        cg = _Framework.cg
        if not event:
            return event
        # 系统因超时禁用了监听：立刻重新启用
        if event_type in EVENT_TAP_DISABLED:
            if self._tap:
                cg.CGEventTapEnable(self._tap, True)
            return event
        keycode = int(cg.CGEventGetIntegerValueField(event, FIELD_KEYCODE))
        if event_type == EVENT_KEYDOWN and keycode == self.keycode:
            if int(cg.CGEventGetIntegerValueField(event, FIELD_USER_DATA)) == EVENT_MAGIC:
                return event                      # 脚本自己发出的 ⌘V 粘贴，放行
            flags = int(cg.CGEventGetFlags(event))
            if self.armed and not self.busy and self.matches(flags):
                self.triggered = True
                self._swallow_up = True
                return None                       # 吞掉这次快捷键
        elif event_type == EVENT_KEYUP and keycode == self.keycode and self._swallow_up:
            self._swallow_up = False
            return None                           # 配套的 keyUp 也一并吞掉
        return event


# ---------------------------------------------------------------- 输入引擎

class Typer:
    """逐字输入（Unicode 键盘事件）或一键粘贴。"""

    def __init__(self, speed: float = 25.0, newline: str = "shift-enter",
                 jitter: bool = True, esc_abort: bool = True,
                 switch_layout: bool = True, pump=None):
        self.speed = speed
        self.newline = newline
        self.jitter = jitter
        self.esc_abort = esc_abort
        self.switch_layout = switch_layout
        # 有快捷键监听时，等待期间必须继续跑事件循环，否则注入的按键会被监听挡住
        self._pump = pump
        self._cg = None
        self._cf = None

    def _wait(self, seconds: float) -> None:
        if seconds <= 0:
            return
        if self._pump is not None:
            self._pump(seconds)
        else:
            time.sleep(seconds)

    # ---- 底层事件

    def _ensure(self):
        if self._cg is None:
            _Framework.load()
            self._cg, self._cf = _Framework.cg, _Framework.cf

    @staticmethod
    def _mark(event) -> None:
        """给自己的合成事件打标记，避免被自己的快捷键监听当成用户按键。"""
        try:
            _Framework.cg.CGEventSetIntegerValueField(event, FIELD_USER_DATA, EVENT_MAGIC)
        except Exception:
            pass

    def _post_unicode(self, ch: str) -> None:
        self._ensure()
        units_le = ch.encode("utf-16-le")
        n = len(units_le) // 2
        buf = (ctypes.c_uint16 * n).from_buffer_copy(units_le)
        for down in (True, False):
            ev = self._cg.CGEventCreateKeyboardEvent(None, 0, down)
            if not ev:
                continue
            self._cg.CGEventKeyboardSetUnicodeString(ev, n, buf)
            self._mark(ev)
            self._cg.CGEventPost(TAP_HID, ev)
            self._cf.CFRelease(ev)

    def _post(self, keycode: int, down: bool, flags: int = 0) -> None:
        self._ensure()
        ev = self._cg.CGEventCreateKeyboardEvent(None, keycode, down)
        if not ev:
            return
        if flags:
            self._cg.CGEventSetFlags(ev, flags)
        self._mark(ev)
        self._cg.CGEventPost(TAP_HID, ev)
        self._cf.CFRelease(ev)

    def _post_key(self, keycode: int, flags: int = 0) -> None:
        self._post(keycode, True, flags)
        self._post(keycode, False, flags)

    def post_cmd_combo(self, keycode: int) -> None:
        """
        发送 ⌘+某键。

        注意：不能只给按键事件加 Command 标记，那样系统里 Command 会一直保持「按下」，
        之后的普通打字会被当成 ⌘+字母 快捷键（实测会把后续输入全部吞掉）。
        这里把 Command 当成真实按键按下再松开，保证状态干净。
        """
        self._post(KEY_CMD, True, FLAG_CMD)
        self._wait(0.02)
        self._post(keycode, True, FLAG_CMD)
        self._wait(0.02)
        self._post(keycode, False, FLAG_CMD)
        self._wait(0.02)
        self._post(KEY_CMD, False, 0)
        self._wait(0.04)

    def reset_modifiers(self) -> None:
        """把 ⌘⇧⌥⌃ 各按一次再松开，清掉可能残留的「修饰键被按住」状态。"""
        for keycode in MODIFIER_KEYS:
            self._post(keycode, True, 0)
            self._wait(0.02)
            self._post(keycode, False, 0)
            self._wait(0.02)

    def esc_pressed(self) -> bool:
        if not self.esc_abort:
            return False
        try:
            self._ensure()
            return bool(self._cg.CGEventSourceKeyState(SRC_HID_STATE, KEY_ESC))
        except Exception:
            return False

    # ---- 打字

    def type_text(self, text: str, dry_run: bool = False) -> bool:
        """输入文本；返回 True 表示完整输入，False 表示被 Esc 中止。"""
        tokens = plan_tokens(text, self.newline)
        if dry_run:
            self._print_plan(tokens)
            return True
        if not tokens:
            return True
        self.reset_modifiers()
        with InputSourceGuard(self.switch_layout):
            base = 1.0 / self.speed if self.speed > 0 else 0.0
            for i, tok in enumerate(tokens):
                if self.esc_pressed():
                    sys.stdout.write("\n已按 Esc，中止输入。\n")
                    sys.stdout.flush()
                    return False
                if tok[0] == "text":
                    self._post_unicode(tok[1])
                else:
                    self._post_key(tok[1], tok[2])
                if base:
                    delay = base
                    if self.jitter:
                        delay *= random.uniform(0.65, 1.35)
                        if i and i % 50 == 0:
                            delay += random.uniform(0.05, 0.15)
                    self._wait(delay)
        return True

    @staticmethod
    def _print_plan(tokens) -> None:
        print(f"[dry-run] 共 {len(tokens)} 个按键动作：")
        for tok in tokens:
            if tok[0] == "text":
                print(f"  text {safe_display(repr(tok[1]))}")
            else:
                print(f"  key  keycode={tok[1]} flags=0x{tok[2]:x}")

    # ---- 粘贴

    def paste_text(self, text: str, restore_clipboard: bool = True) -> bool:
        """把文本放进剪贴板，然后 ⌘V（快、对中文/emoji/长文本最稳）。"""
        original = read_clipboard() if restore_clipboard else ""
        if not write_clipboard(text):
            print("写入剪贴板失败（pbcopy 不可用）。", file=sys.stderr)
            return False
        self._wait(0.12)
        self.post_cmd_combo(KEY_V)
        if restore_clipboard:
            self._wait(0.3)
            write_clipboard(original)
        return True


def click_at(x: int, y: int) -> None:
    """在屏幕坐标 (x, y) 处点击左键。"""
    _Framework.load()
    cg, cf = _Framework.cg, _Framework.cf
    pt = CGPoint(x, y)
    for etype in (MOUSE_MOVE, MOUSE_DOWN, MOUSE_UP):
        ev = cg.CGEventCreateMouseEvent(None, etype, ctypes.byref(pt), MOUSE_BUTTON_LEFT)
        if ev:
            cg.CGEventPost(TAP_HID, ev)
            cf.CFRelease(ev)
        time.sleep(0.03)


# ================================================================ Windows 后端
#
# 与 macOS 后端一一对应，但机制完全不同：
#   输入    CoreGraphics Unicode 事件  →  SendInput + KEYEVENTF_UNICODE
#   触发    CGEventTap 全局监听        →  RegisterHotKey + 消息泵
#   剪贴板  pbpaste / pbcopy           →  Win32 剪贴板 API
#   输入法  TISSelectInputSource       →  不需要（UNICODE 注入绕过输入法）
#   权限    AXIsProcessTrusted         →  不需要

# ---- Windows 事件/剪贴板常量
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
WM_HOTKEY = 0x0312
PM_REMOVE = 0x0001
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

# INPUT 结构里的 ULONG_PTR：64 位进程是 8 字节，32 位是 4 字节
ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_uint16), ("wScan", ctypes.c_uint16),
                ("dwFlags", ctypes.c_uint32), ("time", ctypes.c_uint32),
                ("dwExtraInfo", ULONG_PTR)]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_int32), ("dy", ctypes.c_int32),
                ("mouseData", ctypes.c_uint32), ("dwFlags", ctypes.c_uint32),
                ("time", ctypes.c_uint32), ("dwExtraInfo", ULONG_PTR)]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", ctypes.c_uint32), ("wParamL", ctypes.c_uint16),
                ("wParamH", ctypes.c_uint16)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("mi", _MOUSEINPUT), ("hi", _HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", ctypes.c_uint32), ("u", _INPUTUNION)]


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int32), ("y", ctypes.c_int32)]


class _MSG(ctypes.Structure):
    _fields_ = [("hWnd", ctypes.c_void_p), ("message", ctypes.c_uint32),
                ("wParam", ULONG_PTR), ("lParam", ULONG_PTR),
                ("time", ctypes.c_uint32), ("pt", _POINT)]


class _Win32:
    """
    薄薄一层 Win32 封装：所有 ctypes 调用集中在这里，测试时整个替换掉即可。
    （对应 macOS 侧的 _Framework，但不做框架匹配，Windows 只有一套 API。）
    """

    def __init__(self):
        self.user32 = None
        self.kernel32 = None
        self.shcore = None
        self._hotkey_id = 0

    # ---- 初始化

    def load(self) -> bool:
        if self.user32 is not None:
            return True
        if not IS_WIN:
            return False
        try:
            self.user32 = ctypes.WinDLL("user32", use_last_error=True)
            self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        except (OSError, AttributeError):
            self.user32 = self.kernel32 = None
            return False
        try:
            self.shcore = ctypes.WinDLL("shcore")
        except (OSError, AttributeError):
            self.shcore = None
        self._declare()
        return True

    def _declare(self) -> None:
        u, k = self.user32, self.kernel32
        u.SendInput.argtypes = [ctypes.c_uint32, ctypes.POINTER(INPUT), ctypes.c_int]
        u.SendInput.restype = ctypes.c_uint32
        u.GetAsyncKeyState.argtypes = [ctypes.c_int]
        u.GetAsyncKeyState.restype = ctypes.c_int16
        u.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        u.SetCursorPos.restype = ctypes.c_bool
        u.RegisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32, ctypes.c_uint32]
        u.RegisterHotKey.restype = ctypes.c_bool
        u.UnregisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.UnregisterHotKey.restype = ctypes.c_bool
        u.PeekMessageW.argtypes = [ctypes.POINTER(_MSG), ctypes.c_void_p,
                                   ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32]
        u.PeekMessageW.restype = ctypes.c_bool
        u.OpenClipboard.argtypes = [ctypes.c_void_p]
        u.OpenClipboard.restype = ctypes.c_bool
        u.CloseClipboard.argtypes = []
        u.CloseClipboard.restype = ctypes.c_bool
        u.EmptyClipboard.argtypes = []
        u.EmptyClipboard.restype = ctypes.c_bool
        u.GetClipboardData.argtypes = [ctypes.c_uint32]
        u.GetClipboardData.restype = ctypes.c_void_p
        u.SetClipboardData.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
        u.SetClipboardData.restype = ctypes.c_void_p
        u.SetProcessDPIAware.argtypes = []
        u.SetProcessDPIAware.restype = ctypes.c_bool
        k.GlobalAlloc.argtypes = [ctypes.c_uint32, ctypes.c_size_t]
        k.GlobalAlloc.restype = ctypes.c_void_p
        k.GlobalLock.argtypes = [ctypes.c_void_p]
        k.GlobalLock.restype = ctypes.c_void_p
        k.GlobalUnlock.argtypes = [ctypes.c_void_p]
        k.GlobalUnlock.restype = ctypes.c_bool
        k.GlobalFree.argtypes = [ctypes.c_void_p]
        k.GlobalFree.restype = ctypes.c_void_p

    # ---- 键盘注入

    def _key_input(self, vk: int = 0, scan: int = 0, flags: int = 0) -> INPUT:
        item = INPUT(type=INPUT_KEYBOARD)
        item.ki = _KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
        return item

    def send(self, inputs: list) -> int:
        """一次 SendInput 送出多个事件（保持顺序、减少系统调用）。"""
        if not inputs or not self.load():
            return 0
        if not all(isinstance(item, INPUT) for item in inputs):
            return 0            # 调用方传错类型时静默返回，不把底层 TypeError 抛给用户
        array = (INPUT * len(inputs))(*inputs)
        return int(self.user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT)))

    def send_unicode(self, text: str) -> int:
        """
        逐字注入 Unicode。

        KEYEVENTF_UNICODE 直接送 UTF-16 码元，和键盘布局、输入法都无关，
        中文/emoji 都能原样进到输入框；非 BMP 字符（emoji）按代理对拆成两个码元。
        """
        text = sanitize_text(text)      # 孤立代理无法编码成 UTF-16，先换成 ?
        events = []
        for ch in text:
            units = ch.encode("utf-16-le")
            for i in range(0, len(units), 2):
                unit = int.from_bytes(units[i:i + 2], "little")
                events.append(self._key_input(scan=unit, flags=KEYEVENTF_UNICODE))
                events.append(self._key_input(scan=unit, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))
        return self.send(events)

    def send_key(self, vk: int, shift: bool = False, ctrl: bool = False) -> int:
        """按一个键（可选先按住 Shift / Ctrl）。修饰键必须真实按下再松开。"""
        events = []
        if ctrl:
            events.append(self._key_input(vk=VK_CONTROL))
        if shift:
            events.append(self._key_input(vk=VK_SHIFT))
        events.append(self._key_input(vk=vk))
        events.append(self._key_input(vk=vk, flags=KEYEVENTF_KEYUP))
        if shift:
            events.append(self._key_input(vk=VK_SHIFT, flags=KEYEVENTF_KEYUP))
        if ctrl:
            events.append(self._key_input(vk=VK_CONTROL, flags=KEYEVENTF_KEYUP))
        return self.send(events)

    def reset_modifiers(self) -> None:
        """把常见修饰键各松一次，避免残留「按住」状态。"""
        events = []
        for vk in (VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN):
            events.append(self._key_input(vk=vk, flags=KEYEVENTF_KEYUP))
        self.send(events)

    def is_pressed(self, vk: int) -> bool:
        if not self.load():
            return False
        state = self.user32.GetAsyncKeyState(vk)
        # 0x8000 = 此刻正按住；0x0001 = 自上次调用以来按下过。
        # 只看 0x8000 会漏掉快速轻点（合成点按尤其明显），锁存位补上这个窗口。
        return bool(state & 0x8000) or bool(state & 0x0001)

    # ---- 鼠标

    def click(self, x: int, y: int) -> None:
        if not self.load():
            return
        self.user32.SetCursorPos(int(x), int(y))
        time.sleep(0.05)
        down = INPUT(type=INPUT_MOUSE)
        down.mi = _MOUSEINPUT(dwFlags=MOUSEEVENTF_LEFTDOWN)
        up = INPUT(type=INPUT_MOUSE)
        up.mi = _MOUSEINPUT(dwFlags=MOUSEEVENTF_LEFTUP)
        self.send([down, up])

    # ---- 剪贴板

    def _open(self, tries: int = 12) -> bool:
        for _ in range(tries):
            if self.user32.OpenClipboard(None):
                return True
            time.sleep(0.02)
        return False

    def read_clipboard(self) -> str:
        if not self.load() or not self._open():
            return ""
        try:
            handle = self.user32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return ""
            ptr = self.kernel32.GlobalLock(handle)
            if not ptr:
                return ""
            try:
                return ctypes.cast(ptr, ctypes.c_wchar_p).value or ""
            finally:
                self.kernel32.GlobalUnlock(handle)
        finally:
            self.user32.CloseClipboard()

    def write_clipboard(self, text: str) -> bool:
        if not self.load():
            return False
        data = text.encode("utf-16-le") + b"\x00\x00"
        handle = self.kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not handle:
            return False
        ptr = self.kernel32.GlobalLock(handle)
        if not ptr:
            self.kernel32.GlobalFree(handle)
            return False
        ctypes.memmove(ptr, data, len(data))
        self.kernel32.GlobalUnlock(handle)
        if not self._open():
            self.kernel32.GlobalFree(handle)
            return False
        try:
            self.user32.EmptyClipboard()
            # SetClipboardData 成功后内存所有权归系统，不能再 GlobalFree
            return bool(self.user32.SetClipboardData(CF_UNICODETEXT, handle))
        finally:
            self.user32.CloseClipboard()

    # ---- 快捷键

    def register_hotkey(self, hotkey_id: int, mods: int, vk: int) -> bool:
        if not self.load():
            return False
        return bool(self.user32.RegisterHotKey(None, hotkey_id, mods | MOD_NOREPEAT, vk))

    def unregister_hotkey(self, hotkey_id: int) -> bool:
        if not self.load():
            return False
        return bool(self.user32.UnregisterHotKey(None, hotkey_id))

    def pump(self, seconds: float) -> int:
        """
        在给定时长里跑消息泵，返回收到的 WM_HOTKEY 次数。

        没有窗口也必须跑消息泵：RegisterHotKey(None, ...) 是把
        WM_HOTKEY 投递到「当前线程的消息队列」。
        """
        if not self.load():
            time.sleep(max(0.0, seconds))
            return 0
        hits = 0
        deadline = time.monotonic() + max(0.0, seconds)
        msg = _MSG()
        while True:
            while self.user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_REMOVE):
                if msg.message == WM_HOTKEY:
                    hits += 1
            if time.monotonic() >= deadline:
                return hits
            time.sleep(0.01)

    # ---- 杂项

    def dpi_aware(self) -> None:
        """让 --click 的坐标按物理像素解释（避免 Retina/缩放下点歪）。"""
        if not self.load():
            return
        try:
            if self.shcore is not None:
                self.shcore.SetProcessDpiAwareness(2)
                return
        except Exception:
            pass
        try:
            self.user32.SetProcessDPIAware()
        except Exception:
            pass


_winapi = _Win32()


def win_is_accessibility_trusted() -> bool | None:
    """Windows 没有「辅助功能」开关，直接返回已就绪。"""
    return True


def win_read_clipboard() -> str:
    return _winapi.read_clipboard()


def win_write_clipboard(text: str) -> bool:
    return _winapi.write_clipboard(text)


def win_click_at(x: int, y: int) -> None:
    _winapi.dpi_aware()
    _winapi.click(x, y)


# macOS 的 keycode/flags 到 Windows 虚拟键的映射（plan_tokens 产出的 token 共用一套）
WIN_KEY_MAP = {
    KEY_RETURN: VK_RETURN,
    KEY_TAB: VK_TAB,
    KEY_ESC: VK_ESCAPE,
}


class WinTyper:
    """Windows 逐字输入（SendInput）或一键粘贴（Ctrl+V）。"""

    def __init__(self, speed: float = 25.0, newline: str = "shift-enter",
                 jitter: bool = True, esc_abort: bool = True,
                 switch_layout: bool = True, pump=None):
        self.speed = speed
        self.newline = newline
        self.jitter = jitter
        self.esc_abort = esc_abort
        self.switch_layout = switch_layout      # Windows 不需要切输入法，保留参数兼容
        self._pump = pump

    def _wait(self, seconds: float) -> None:
        if seconds <= 0:
            return
        if self._pump is not None:
            self._pump(seconds)
        else:
            time.sleep(seconds)

    def reset_modifiers(self) -> None:
        _winapi.reset_modifiers()

    def esc_pressed(self) -> bool:
        return bool(self.esc_abort and _winapi.is_pressed(VK_ESCAPE))

    def type_text(self, text: str, dry_run: bool = False) -> bool:
        tokens = plan_tokens(text, self.newline)
        if dry_run:
            print_plan(tokens)
            return True
        if not tokens:
            return True
        _winapi.reset_modifiers()
        base = 1.0 / self.speed if self.speed > 0 else 0.0
        for i, tok in enumerate(tokens):
            if self.esc_pressed():
                sys.stdout.write("\n已按 Esc，中止输入。\n")
                sys.stdout.flush()
                return False
            if tok[0] == "text":
                _winapi.send_unicode(tok[1])
            else:
                vk = WIN_KEY_MAP.get(tok[1])
                if vk is None:
                    continue
                _winapi.send_key(vk, shift=bool(tok[2] & FLAG_SHIFT))
            if base:
                delay = base
                if self.jitter:
                    delay *= random.uniform(0.65, 1.35)
                    if i and i % 50 == 0:
                        delay += random.uniform(0.05, 0.15)
                self._wait(delay)
        return True

    def paste_text(self, text: str, restore_clipboard: bool = True) -> bool:
        original = _winapi.read_clipboard() if restore_clipboard else ""
        if not _winapi.write_clipboard(text):
            print("写入剪贴板失败。", file=sys.stderr)
            return False
        self._wait(0.15)
        _winapi.send_key(VK_V, ctrl=True)      # Ctrl 按下 → V → V 松开 → Ctrl 松开
        self._wait(0.35)
        if restore_clipboard:
            _winapi.write_clipboard(original)
        return True


class WinHotkeyTap:
    """
    Windows 全局快捷键（RegisterHotKey）。

    只有在「待输入」状态下才注册快捷键：注册期间该组合会被系统独吞，
    不注册就完全不影响其它程序 —— 对应 macOS 版的「未武装则放行」。
    """

    _next_id = 0xB100

    def __init__(self, verbose: bool = True, hotkey: str = DEFAULT_WIN_HOTKEY):
        if hotkey not in WIN_HOTKEYS:
            raise ValueError(f"未知快捷键：{hotkey}")
        self.verbose = verbose
        self.hotkey = hotkey
        self.label, self.mods, self.vk = WIN_HOTKEYS[hotkey]
        WinHotkeyTap._next_id += 1
        self.hotkey_id = WinHotkeyTap._next_id
        self.available = False
        self.busy = False
        self.triggered = False
        self._armed = False
        self._registered = False
        self._disabled = False

    # ---- 武装状态：变化时注册/注销，做到「不待命就完全不影响系统快捷键」

    @property
    def armed(self) -> bool:
        return self._armed

    @armed.setter
    def armed(self, value: bool) -> None:
        value = bool(value)
        if value == self._armed:
            return
        self._armed = value
        if not value:
            self._unregister()
        elif not self._disabled:
            if not self._register():
                self._disabled = True
                if self.verbose:
                    print(f"{WARN_MARK} 无法注册快捷键 {self.label}（可能已被别的程序占用），"
                          "之后不会再拦截它")

    def _register(self) -> bool:
        if self._registered:
            return True
        self._registered = _winapi.register_hotkey(self.hotkey_id, self.mods, self.vk)
        return self._registered

    def _unregister(self) -> None:
        if self._registered:
            _winapi.unregister_hotkey(self.hotkey_id)
            self._registered = False

    # ---- 生命周期

    def start(self) -> bool:
        """探测能否注册（临时注册一次再注销），失败则让调用方退回倒计时。"""
        if not _winapi.load():
            return False
        ok = _winapi.register_hotkey(self.hotkey_id, self.mods, self.vk)
        if ok:
            _winapi.unregister_hotkey(self.hotkey_id)
        self.available = ok
        return ok

    def pump(self, seconds: float) -> bool:
        hits = _winapi.pump(seconds)
        if hits and self._armed and not self.busy and not self._disabled:
            self.triggered = True
        return self.triggered

    def stop(self) -> None:
        self._armed = False
        self._unregister()


def selftest_windows() -> int:
    """Windows 环境自检。"""
    ok = True
    cb = read_clipboard()
    print(f"剪贴板读取    : {OK_MARK} （当前 {len(cb)} 字符）")

    if not _winapi.load():
        print(f"Win32 API     : {BAD_MARK} 无法加载 user32/kernel32")
        return 1
    print(f"Win32 API     : {OK_MARK} SendInput / 剪贴板 / RegisterHotKey 已就绪")

    tap = WinHotkeyTap(verbose=False)
    if tap.start():
        print(f"快捷键触发器  : {OK_MARK} 可注册（按 {tap.label} 触发输入；不待命时不占用）")
    else:
        print(f"快捷键触发器  : {BAD_MARK} {tap.label} 注册失败（已被别的程序占用？）,"
              "将自动退回倒计时方式")
        ok = False

    print("输入法        : 无需切换（KEYEVENTF_UNICODE 注入，中文/emoji 直接进输入框）")

    if DEFAULT_AUTO_PASTE_CHARS:
        print(f"自动粘贴阈值  : {DEFAULT_AUTO_PASTE_CHARS} 字（超过则改用粘贴）")
    else:
        print("输入方式      : 逐字输入（默认，不碰剪贴板；禁用粘贴的输入框也能用）")

    sample = "第一行\n第二行\tTab"
    tokens = plan_tokens(sample, "shift-enter")
    print(f"按键计划      : {len(tokens)} 个动作，示例 {sample!r}")
    if tokens[0] != ("text", "第"):
        print(f"{BAD_MARK} 按键计划异常")
        ok = False
    est = estimate_seconds(sample, "shift-enter", 25)
    print(f"耗时估计      : 约 {est:.2f} 秒（2 行示例，25 字/秒）")
    print("结论          :", f"环境就绪，可以开始使用 {OK_MARK}" if ok
          else f"请先处理上面标记 {BAD_MARK} 的项")
    return 0 if ok else 2


# ---- 平台分派：命令行/流程代码只认这两个名字

if IS_WIN:
    Typer = WinTyper
    HotkeyTap = WinHotkeyTap
    read_clipboard = win_read_clipboard
    write_clipboard = win_write_clipboard
    click_at = win_click_at
    is_accessibility_trusted = win_is_accessibility_trusted


# ---------------------------------------------------------------- 命令行

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="autotype.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(f"{'macOS' if IS_MAC else 'Windows'} 自动打字机：把你复制的文本逐字"
                     f"输入到当前焦点处的输入框（按 {DEFAULT_LABEL} 开始）。"),
        epilog=(
            "示例:\n"
            f"  {RUN_HINT:<42}监听剪贴板，复制后按 {DEFAULT_LABEL} 输入\n"
            f"  {RUN_HINT} autotype.py --text '你好'          直接输入指定文本\n"
            f"  {RUN_HINT} autotype.py --file note.txt       输入文件内容\n"
            f"  {RUN_HINT} autotype.py --trigger delay       老行为：倒计时后自动输入\n"
            f"  {RUN_HINT} autotype.py --method paste        一律用粘贴（最快）\n"
            f"  {RUN_HINT} autotype.py --dry-run --text x    只看计划不输入\n"
            f"  {RUN_HINT} autotype.py --selftest            环境/权限自检\n"
            "\n触发方式:\n"
            + "\n".join(f"  {k:<12}{v}" for k, v in TRIGGER_HELP.items())
            + "\n\n换行模式:\n"
            + "\n".join(f"  {k:<12}{v}" for k, v in NEWLINE_HELP.items())
        ),
    )
    p.add_argument("--text", help="直接指定要输入的文本（不进入剪贴板监听模式）")
    p.add_argument("--file", help="从文件读取要输入的文本；用 - 表示从标准输入读取")
    p.add_argument("--method", choices=("type", "paste"), default="type",
                   help=f"type=逐字敲（默认，不碰剪贴板，禁粘贴的输入框也能用）；"
                        f"paste={PASTE_LABEL} 粘贴（快，但可能被网站拦）")
    p.add_argument("--auto-paste-chars", type=non_negative_int,
                   default=DEFAULT_AUTO_PASTE_CHARS,
                   metavar="N",
                   help="文本达到 N 个字符时自动改用粘贴（默认 0 = 关闭，始终逐字输入）")
    p.add_argument("--hotkey", choices=HOTKEY_CHOICES, default=DEFAULT_HOTKEY,
                   help=f"开始输入的快捷键（默认 {HOTKEY_LABELS[DEFAULT_HOTKEY]}）")
    p.add_argument("--trigger", choices=TRIGGER_CHOICES + tuple(TRIGGER_ALIASES),
                   default="hotkey",
                   help="开始输入的方式（默认 hotkey：按 --hotkey 指定的快捷键开始）")
    p.add_argument("--delay", type=non_negative_float, default=3.0,
                   help="--trigger delay 时的等待秒数（默认 3）")
    p.add_argument("--speed", default=25.0,
                   type=non_negative_float,
                   help="打字速度，字/秒（默认 25；0 表示不等待）")
    p.add_argument("--newline", choices=NEWLINE_CHOICES, default="shift-enter",
                   help="换行的处理方式（默认 shift-enter）")
    p.add_argument("--poll", type=float, default=0.3,
                   help="剪贴板轮询间隔秒数（默认 0.3）")
    p.add_argument("--click", metavar="X,Y",
                   help="输入前先点击屏幕坐标，例如 --click 640,420")
    p.add_argument("--once", action="store_true", help="只处理一次剪贴板变化后退出")
    p.add_argument("--initial", action="store_true",
                   help="保留参数：启动时剪贴板里已有的内容现在默认就会输入")
    p.add_argument("--no-initial", action="store_true",
                   help="启动时忽略剪贴板里已有的内容，只输入之后新复制的")
    p.add_argument("--repeat-ok", action="store_true",
                   help="自动捕获时允许重复输入相同文本（默认相同内容只输入一次；按快捷键不受限）")
    p.add_argument("--no-strip", action="store_true",
                   help="保留文本结尾的换行（默认会去掉，避免误发送）")
    p.add_argument("--restore-clipboard", action="store_true",
                   help="paste 模式输入完成后恢复原剪贴板内容")
    p.add_argument("--no-jitter", action="store_true", help="关闭打字速度的随机抖动")
    p.add_argument("--no-esc-abort", action="store_true", help="关闭「Esc 中止输入」")
    p.add_argument("--no-switch-layout", action="store_true",
                   help="逐字打字时不要临时切换到英文键盘布局（中文输入法下可能丢字）")
    p.add_argument("--dry-run", action="store_true", help="只打印按键计划，不真正输入")
    p.add_argument("--selftest", action="store_true", help="检查环境、剪贴板与辅助功能权限")
    p.add_argument("--version", action="version", version="autotype.py 1.6.5")
    return p


def parse_click(value: str) -> tuple[int, int]:
    try:
        x_str, y_str = value.split(",", 1)
        return int(float(x_str.strip())), int(float(y_str.strip()))
    except (ValueError, AttributeError):
        raise SystemExit(f"--click 参数格式应为 X,Y，例如 640,420（收到 {value!r}）")


def decode_text_bytes(raw: bytes) -> str:
    """
    解码外部文本：剥 UTF-8 BOM，先按 UTF-8、再按 GB18030（兼容简体中文 ANSI/GBK），
    都不行就替换非法字节。中文 Windows 上记事本默认存 ANSI，固定按 UTF-8 读会直接抛
    UnicodeDecodeError，用户只能看到一段裸 traceback。
    """
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    for encoding in ("utf-8", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def load_text(args) -> str | None:
    """返回要输入的文本；None 表示进入剪贴板监听模式。"""
    if args.text is not None:
        return args.text
    if args.file is not None:
        if args.file == "-":
            # 标准输入同样按 UTF-8 解：sys.stdin.read() 会用控制台代码页（GBK）
            # 并且带 surrogateescape，管道里的 UTF-8 会变成乱码甚至孤立代理。
            stream = getattr(sys.stdin, "buffer", None)
            if stream is None:
                return sys.stdin.read()
            return decode_text_bytes(stream.read())
        try:
            with open(args.file, "rb") as f:
                return decode_text_bytes(f.read())
        except OSError as exc:
            raise SystemExit(f"读取文件失败: {exc}")
    return None


def print_countdown(seconds: float) -> None:
    if seconds <= 0:
        return
    for remaining in range(int(round(seconds)), 0, -1):
        sys.stdout.write(f"\r{remaining} 秒后开始输入，请把光标点进输入框… ")
        sys.stdout.flush()
        time.sleep(1.0)
    sys.stdout.write("\r" + " " * 40 + "\r")
    sys.stdout.flush()


def non_negative_int(value: str) -> int:
    """argparse 类型：拒绝负数（--auto-paste-chars 为负会让一切输入都走粘贴）。"""
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("不能是负数")
    return number


def non_negative_float(value: str) -> float:
    """argparse 类型：拒绝负数速度。"""
    number = float(value)
    if number < 0:
        raise argparse.ArgumentTypeError("不能是负数")
    return number


def _prepare(text: str, args) -> str:
    text = clean_text(text, strip=not args.no_strip)
    if text and args.click:
        x, y = parse_click(args.click)
        click_at(x, y)
        time.sleep(0.2)
    return text


def inject_text(text: str, args, typer: Typer, tap: "HotkeyTap | None" = None) -> None:
    """按策略输入文本（默认逐字输入；可选超长自动粘贴、输入法切换、注入期放行）。"""
    method = choose_method(args.method, text, args.auto_paste_chars)
    if method != args.method:
        print(f"（文本 {len(text)} 字 ≥ 阈值 {args.auto_paste_chars}，自动改用粘贴方式）")
    busy = tap is not None
    if busy:
        tap.busy = True
    try:
        if method == "paste":
            if args.dry_run:
                print(f"[dry-run] 将用 {PASTE_LABEL} 粘贴 {len(text)} 个字符："
                      f"{safe_display(repr(preview(text, 60)))}")
                return
            print(f"[paste] 粘贴 {len(text)} 个字符…")
            typer.paste_text(text, restore_clipboard=args.restore_clipboard)
        else:
            est = estimate_seconds(text, args.newline, args.speed)
            print(f"[type] 逐字输入 {len(text)} 个字符（约 {est:.1f} 秒，Esc 中止）…")
            typer.type_text(text, dry_run=args.dry_run)
    finally:
        if busy:
            # 让注入的按键先全部派发完，再恢复拦截
            (tap.pump if tap is not None else time.sleep)(0.15)
            tap.busy = False
    if not args.dry_run:
        print("完成。\n")


def await_trigger(args, tap: "HotkeyTap | None") -> None:
    """等待开始信号：快捷键（默认见 DEFAULT_LABEL）/ 倒计时 / 立即。"""
    if args.dry_run or args.trigger == "now":
        return
    if args.trigger == "hotkey" and tap is not None and tap.available:
        print(f"按 {tap.label} 开始输入…（这一次 {tap.label} 由脚本接管，不会原生粘贴）")
        sys.stdout.flush()
        tap.armed = True
        try:
            while not tap.triggered:
                tap.pump(0.1)
        finally:
            tap.armed = False
            tap.triggered = False
        return
    print_countdown(args.delay)


def watch(args, typer: Typer, tap: "HotkeyTap | None") -> int:
    print("=" * 64)
    print(" 自动打字机已启动")
    if args.trigger == "hotkey" and tap is not None and tap.available:
        print(f" 用法：复制文本 → 点进网页输入框 → 按 {tap.label}（这一次按键由脚本接管）")
    elif args.trigger == "delay":
        print(f" 用法：复制文本 → 在 {args.delay:g} 秒倒计时内点进网页输入框")
    else:
        print(" 用法：复制文本 → 立即输入到当前焦点输入框")
    print(" Ctrl+C 退出 | 输入过程中按 Esc 中止 | 随时复制新内容，按快捷键即输入")
    print("=" * 64)
    trusted = is_accessibility_trusted()
    if trusted is False:
        print(f"{WARN_MARK} 当前进程没有「辅助功能」权限，模拟按键与快捷键监听都会失效！")
        print("   系统设置 → 隐私与安全性 → 辅助功能 → 勾选你的终端 App")
        print("   设置后通常需要重启终端；可运行 --selftest 复查。\n")

    # 启动时剪贴板里已有的内容也当成待输入文本（--no-initial 可以关掉）
    last = read_clipboard()
    pending: str | None = None
    seen: set[int] = set()
    if not args.no_initial:
        text = clean_text(last, strip=not args.no_strip)
        if text.strip():
            pending = text
            print(f"已捕获剪贴板内容 {len(text)} 个字符：{safe_display(preview(text))}")
            if args.trigger == "hotkey" and tap is not None and tap.available:
                print(f"  → 把光标点进输入框后按 {tap.label}")

    try:
        while True:
            if tap is not None:
                # 始终待命：即使还没有待输入文本，按下快捷键也能立刻给出提示
                tap.armed = args.trigger == "hotkey" and not tap.busy
                tap.pump(max(0.05, args.poll))
            else:
                time.sleep(max(0.05, args.poll))

            current = read_clipboard()
            if current != last:
                last = current
                text = clean_text(current, strip=not args.no_strip)
                if text.strip():
                    key = hash(text)
                    if key in seen and not args.repeat_ok:
                        print("（相同内容已输入过，跳过；加 --repeat-ok 可强制重复）")
                    else:
                        seen.add(key)
                        pending = text
                        print(f"已捕获 {len(text)} 个字符：{safe_display(preview(text))}")
                        if args.trigger == "hotkey" and tap is not None and tap.available:
                            print(f"  → 把光标点进输入框后按 {tap.label}")
                        sys.stdout.flush()

            pressed = False
            if pending is None:
                # 没有待输入文本时按下快捷键：直接取「此刻」剪贴板里的内容
                if args.trigger == "hotkey" and tap is not None and tap.triggered:
                    tap.triggered = False
                    current = read_clipboard()
                    text = clean_text(current, strip=not args.no_strip)
                    if text.strip():
                        last = current
                        pending = text
                        pressed = True
                        print(f"已捕获当前剪贴板 {len(text)} 个字符：{safe_display(preview(text))}")
                        sys.stdout.flush()
                    else:
                        print(f"剪贴板里没有文字：请先复制要输入的内容，再按 {tap.label}")
                        sys.stdout.flush()
                        continue
                else:
                    continue

            go = False
            if args.trigger == "hotkey":
                go = pressed or (tap is not None and tap.triggered)
            elif args.trigger == "now":
                go = True
            elif args.trigger == "delay":
                print_countdown(args.delay)
                go = True

            if not go:
                continue

            if tap is not None:
                tap.armed = False
                tap.triggered = False
            text = _prepare(pending, args)
            pending = None
            if text:
                inject_text(text, args, typer, tap)
            last = read_clipboard()          # 避免 restore-clipboard 再次触发
            if args.once:
                print("--once 已处理一次变化，退出。")
                return 0
    except KeyboardInterrupt:
        print("\n已退出。")
        return 0


def selftest() -> int:
    print("== autotype.py 自检 ==")
    ok = True
    print(f"平台          : {sys.platform} / {sys.version.split()[0]}")
    if IS_WIN:
        return selftest_windows()
    if not IS_MAC:
        print("✗ 只支持 macOS 与 Windows")
        return 1

    cb = read_clipboard()
    print(f"剪贴板读取    : ✓ （当前 {len(cb)} 字符）")

    try:
        _Framework.load()
        print("CoreGraphics  : ✓ 事件接口加载成功")
    except (OSError, SystemExit) as exc:
        print(f"CoreGraphics  : ✗ {exc}")
        return 1

    trusted = is_accessibility_trusted()
    if trusted is True:
        print(f"辅助功能权限  : ✓ 已授权，可以模拟按键、监听 {HOTKEY_LABELS[DEFAULT_HOTKEY]}")
    elif trusted is False:
        print("辅助功能权限  : ✗ 未授权 —— 模拟按键与快捷键监听都会被系统丢弃")
        print("               系统设置 → 隐私与安全性 → 辅助功能 → 勾选你的终端 App")
        print("               （若仍不行，把 python3 可执行文件本身也加进去）")
        ok = False
    else:
        print("辅助功能权限  : ? 无法判断（AXIsProcessTrusted 不可用）")

    tap = HotkeyTap(hotkey=DEFAULT_HOTKEY)
    if tap.start():
        tap.pump(0.05)
        tap.stop()
        print(f"快捷键触发器  : ✓ 事件监听创建成功（按 {tap.label} 触发输入）")
    else:
        print("快捷键触发器  : ✗ 无法创建事件监听，将自动退回倒计时方式")
        ok = False

    cur_id = _InputSource.current_id()
    if cur_id is None:
        print("输入法状态    : ? 无法读取（HIToolbox 不可用）")
    elif cur_id.startswith("com.apple.keylayout."):
        print(f"输入法状态    : {cur_id}（英文键盘布局，逐字打字无需切换）")
    else:
        ascii_id = _InputSource.ascii_layout_id()
        if ascii_id:
            print(f"输入法状态    : {cur_id}（中文输入法；打字时临时切到 {ascii_id} 再切回）")
        else:
            print(f"输入法状态    : {cur_id}（中文输入法，且找不到 ABC/US 布局！"
                  "请用 --method paste）")
            ok = False

    if DEFAULT_AUTO_PASTE_CHARS:
        print(f"自动粘贴阈值  : {DEFAULT_AUTO_PASTE_CHARS} 字（超过则改用粘贴，--auto-paste-chars 可调）")
    else:
        print("输入方式      : 逐字输入（默认，不碰剪贴板；禁用粘贴的输入框也能用）")

    sample = "第一行\n第二行\tTab"
    tokens = plan_tokens(sample, "shift-enter")
    print(f"按键计划      : {len(tokens)} 个动作，示例 {sample!r}")
    if tokens[0] != ("text", "第"):
        print("✗ 按键计划异常")
        ok = False
    est = estimate_seconds(sample, "shift-enter", 25)
    print(f"耗时估计      : 约 {est:.2f} 秒（2 行示例，25 字/秒）")
    print("结论          :", "环境就绪，可以开始使用 ✓" if ok else "请先处理上面标记 ✗ 的项")
    return 0 if ok else 2


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.click:                                # 先校验，别等捕获到文本才在监听中途退出
        try:
            parse_click(args.click)
        except SystemExit as exc:                 # parse_click 用 SystemExit 报错
            print(str(exc), file=sys.stderr)
            return 2

    if args.selftest:
        return selftest()

    if args.trigger in TRIGGER_ALIASES:                  # 兼容 --trigger cmd-v 旧写法
        args.trigger = TRIGGER_ALIASES[args.trigger]

    tap = None
    if args.trigger == "hotkey" and not args.dry_run:    # 演练模式不抢快捷键
        tap = HotkeyTap(hotkey=args.hotkey)
        if not tap.start():
            hint = "快捷键被别的程序占用？" if IS_WIN else "辅助功能权限不足？"
            print(f"{WARN_MARK} 无法监听 {HOTKEY_LABELS[args.hotkey]}（{hint}），自动改用倒计时方式")
            tap = None
            args.trigger = "delay"

    typer = Typer(
        speed=args.speed,
        newline=args.newline,
        jitter=not args.no_jitter,
        esc_abort=not args.no_esc_abort,
        switch_layout=not args.no_switch_layout,
        pump=tap.pump if tap is not None else None,
    )

    try:
        text = load_text(args)
        if text is None:
            return watch(args, typer, tap)

        text = _prepare(clean_text(text, strip=not args.no_strip), args)
        if not text:
            print("没有可输入的文本。", file=sys.stderr)
            return 1
        if args.trigger == "hotkey" and tap is not None and tap.available:
            print("请把光标点进要输入的网页输入框…")
        await_trigger(args, tap)
        inject_text(text, args, typer, tap)
        return 0
    finally:
        if tap is not None:
            tap.stop()


if __name__ == "__main__":
    sys.exit(main())
