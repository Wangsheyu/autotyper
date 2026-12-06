# 自动打字机 autotyper

> 复制一段文字 → 点进任意输入框 → 按一下快捷键，文字自己打进去。
> macOS `⌃⌥⌘N` ｜ Windows `Ctrl+Alt+Shift+N`

把剪贴板里的内容，自动「打」到当前光标所在的输入框里——网页表单、聊天框、文档、
笔记软件都行。macOS 与 Windows 都能用，同一个脚本，无需任何第三方依赖。

![platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey)
![python](https://img.shields.io/badge/python-3.9%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

**⬇️ [下载最新版](https://github.com/Wangsheyu/autotyper/releases/latest)** —— 解压即用，不用装任何依赖

---

## 它能做什么

| 你在做什么 | 它帮你省掉什么 |
|---|---|
| 把一大段答案填进网页答题框 | 手动重敲几百字 |
| 在聊天框里发一段长文字 | 反复复制粘贴、担心粘贴被禁 |
| 往笔记/文档里灌入整理好的内容 | 一个个字敲 |
| 输入中文、emoji、特殊符号 | 输入法来回切换、打出拼音 |

## 特点

- **一键开始，不用抢时间**
  复制之后脚本只是「待命」，等你把光标点进目标输入框、按下快捷键才真正开始，
  不会出现「倒计时结束但我还没点好」的尴尬。

- **逐字输入，不碰剪贴板**
  一个字一个字地「打」进去，网页看到的是真实的键盘输入。
  所以**即使网站禁止粘贴也能用**（很多答题系统、在线考试、银行/政务表单都会拦粘贴）。

- **不打扰你日常使用**
  快捷键平时几乎没人占用，`⌘V`/`Ctrl+V` 粘贴、`⌘C`/`Ctrl+C` 复制完全不受影响；
  输入结束监听立刻解除。Windows 更彻底——**不待命时根本不注册**这个快捷键。

- **中文、emoji 都不乱码**
  macOS 检测到中文输入法时临时切到英文键盘布局，打完切回来；
  Windows 直接注入 Unicode 码元，与输入法无关。

- **随时可以中止**
  打到一半发现不对，按 `Esc` 立即停下。

- **零依赖**
  只用系统自带能力（macOS 的 CoreGraphics / Windows 的 user32），不需要 `pip install` 任何东西。

## 两个平台的差异

| | macOS | Windows |
|---|---|---|
| 默认快捷键 | `⌃⌥⌘N` | `Ctrl+Alt+Shift+N` |
| 逐字输入靠什么 | CoreGraphics 合成 Unicode 键盘事件 | `SendInput` + `KEYEVENTF_UNICODE` |
| 快捷键怎么监听 | 全局事件监听（未待命时放行） | `RegisterHotKey`（未待命时不注册） |
| 中文输入法 | 打字时临时切 ABC，打完还原 | 不需要切换 |
| 额外授权 | 需要「辅助功能」权限 | 不需要 |
| 启动方式 | `python3 autotype.py` 或双击 `.command` | `python autotype.py` 或双击 `.bat` |

## 快速开始

### 1. 准备

- **macOS**：macOS 12 或更新版本；Python 3（系统自带即可）
- **Windows**：Windows 10 / 11；Python 3.9 或更新版本
  （[python.org 下载](https://www.python.org/downloads/)，安装时勾选 `Add python.exe to PATH`）

终端里输入 `python3 --version`（Windows：`python --version`）能看到版本号即可。

### 2. 下载

~~~bash
git clone https://github.com/Wangsheyu/autotyper.git
cd autotyper
~~~

（也可以点页面右上角 `Code` → `Download ZIP`，解压后进入文件夹。）

### 3. 授权（仅 macOS 需要）

系统设置 → 隐私与安全性 → **辅助功能** → 打开你用来运行脚本的终端 App
（Terminal / iTerm / VS Code 等）。

> 没有这一步，macOS 会静默丢弃所有模拟按键，表现为「脚本运行了但什么都没输入」。
> Windows 不需要任何授权，直接跳到下一步。

### 4. 启动

~~~bash
# macOS
python3 autotype.py
# Windows
python autotype.py
~~~

或者直接双击启动器：macOS 双击 `start-autotype.command`，Windows 双击 `start-autotype.bat`。

### 5. 使用

1. 复制一段文字（macOS `⌘C` / Windows `Ctrl+C`）
2. 用鼠标点进要输入的输入框
3. 按快捷键（macOS `⌃⌥⌘N` / Windows `Ctrl+Alt+Shift+N`）—— 文字自己打进去

想退出：终端里按 `Ctrl+C`。

## 操作指南

### 常用场景

下表以 macOS 的 `python3` 为例，Windows 把 `python3` 换成 `python` 即可。

| 我想…… | 命令 |
|---|---|
| 普通网页输入框 / 聊天框 | `python3 autotype.py` |
| 单行搜索框（怕回车直接提交） | `python3 autotype.py --newline space` |
| 直接输入指定文字 | `python3 autotype.py --text "你好，世界"` |
| 输入文件里的内容 | `python3 autotype.py --file note.txt` |
| 网址禁粘贴、逐字太慢 | `python3 autotype.py --method paste` |
| 打字速度太慢 | `python3 autotype.py --speed 50` |
| 先点一下屏幕某个位置再输入 | `python3 autotype.py --click 640,420` |
| 不想用快捷键，改成倒计时 | `python3 autotype.py --trigger delay --delay 5` |
| 复制完立刻输入 | `python3 autotype.py --trigger now` |
| 只想看看会发生什么 | `python3 autotype.py --dry-run --text "abc"` |

### 换一个快捷键

macOS 默认 `⌃⌥⌘N`：

~~~bash
python3 autotype.py --hotkey cmd-opt-n     # ⌘⌥N
python3 autotype.py --hotkey cmd-shift-v   # ⌘⇧V
python3 autotype.py --hotkey cmd-v         # ⌘V（不建议，会和粘贴抢）
~~~

Windows 默认 `Ctrl+Alt+Shift+N`：

~~~bat
python autotype.py --hotkey ctrl-alt-n     # Ctrl+Alt+N（更顺手，偶尔会撞其它软件）
python autotype.py --hotkey ctrl-alt-shift-n
~~~

### 参数速查

| 参数 | 默认 | 说明 |
|---|---|---|
| `--hotkey` | macOS `ctrl-opt-cmd-n`<br>Windows `ctrl-alt-shift-n` | 开始输入的快捷键 |
| `--trigger` | `hotkey` | 开始方式：快捷键 / 倒计时 / 立刻 |
| `--delay` | `3` | 倒计时秒数（仅 `--trigger delay`） |
| `--method` | `type` | `type` 逐字输入 / `paste` 粘贴 |
| `--auto-paste-chars` | `0`（关闭） | 文本超过 N 字时自动改用粘贴 |
| `--speed` | `25` | 打字速度（字/秒） |
| `--newline` | `shift-enter` | 换行方式：`shift-enter`/`enter`/`space`/`skip` |
| `--text` / `--file` | — | 直接指定文字 / 从文件读（自动识别 UTF-8、GBK，剥掉 BOM） |
| `--click` | — | 输入前先点击 `X,Y` |
| `--dry-run` | 关 | 只演练，不动键盘 |

完整参数见 `python3 autotype.py --help`（Windows：`python autotype.py --help`）。

## 常见问题

**Q：按了快捷键，什么都没发生？**

macOS 先检查终端 App 有没有拿到「辅助功能」权限（见上文第 3 步，权限变更后要重启终端）；
Windows 检查目标窗口是不是「以管理员身份运行」的（见下面那条）。
两个平台都要确认光标确实在输入框里——脚本只会把文字发给当前获得焦点的窗口。

另外可以运行自检：

~~~bash
python3 autotype.py --selftest    # Windows: python autotype.py --selftest
~~~

它会把权限、剪贴板、快捷键、输入方式逐项列出来。

**Q：网站禁止粘贴，还能用吗？**

能，而且**默认就是能用的**。脚本是模拟键盘一个字一个字敲进去，不是粘贴，
所以「禁用粘贴」的检测抓不到它。

**Q：为什么不用 ⌘V / Ctrl+V 触发？**

那是你最常用的粘贴，脚本待命时会把它截走，误触风险太高。
macOS 用 `⌃⌥⌘N`（避开 Finder 的 `⌥⌘N`），Windows 用 `Ctrl+Alt+Shift+N`（避开了系统热键）。

**Q：中文被打成拼音了？**

macOS：确认系统设置里启用了 `ABC` 或 `US` 键盘布局；或者改用 `--method paste`。
Windows 不会出现这个问题（Unicode 注入与输入法无关）。

**Q：几百字要打十几秒，太慢？**

逐字输入本质就是慢一些（默认 25 字/秒）。可以 `--speed 60` 提速；
目标网站允许粘贴的话，`--method paste` 是瞬间完成。

**Q：文字打一半，消息被发出去了？**

单行输入框里回车等于提交，改用 `--newline space`（换行变空格）。
脚本默认还会去掉复制内容末尾多余的换行，减少误发。

**Q：Windows 上 Ctrl+Alt+Shift+N 被别的软件占了？**

终端会提示注册失败并自动退回倒计时方式。改用 `--hotkey ctrl-alt-n`，
或者干脆 `--trigger delay --delay 3`（老式倒计时）。

**Q：Windows 上给「以管理员身份运行」的程序输入没反应？**

这是 Windows 的 UIPI 限制：普通权限的进程不能给高权限窗口注入按键。
解决方法是让脚本也用管理员权限运行（右键终端 → 以管理员身份运行），
或者目标程序不要用管理员权限启动。

**Q：密码框里没反应？**

macOS 对密码框启用「安全输入」禁止一切模拟按键；Windows 的部分安全控件同样会拦截。
这是系统级安全设计，任何工具都绕不过，请手动输入。

**Q：会不会读取我的隐私数据？**

脚本只读剪贴板里你复制的文字，不联网、不上传、不写日志。所有代码都在 `autotype.py` 里，可以自己看。

## 兼容性与限制

- 支持 **macOS 12+** 与 **Windows 10/11**
- macOS 需要**辅助功能**权限，没授权会静默失败（所以请先跑自检）
- Windows 下不能给管理员权限的窗口输入（UIPI 限制）
- 密码框等「安全输入」场景无法输入
- 文字只会进入**当前焦点**窗口，输入前请确认光标位置
- macOS 输入期间会临时切换输入法，结束后自动还原

---

想修改或自己跑测试，代码和测试都在本仓库：

| 文件 | 说明 |
|---|---|
| `autotype.py` | 主脚本（macOS + Windows 双后端） |
| `start-autotype.command` / `start-autotype.bat` | 双击启动（macOS / Windows） |
| `tests/test_autotype.py` | 纯逻辑单元测试（跨平台；`TestHotkeyTap` 仅 macOS 运行） |
| `tests/test_windows.py` | Windows 后端测试（假 Win32 层，任意平台可跑） |
| `tests/test_watch_integration.py` | 剪贴板监听集成测试 |
| `tests/e2e_mac.py` | macOS 真实按键端到端测试 |

### 跑测试

在仓库根目录（`autotype.py` 所在目录）执行，三个测试文件会自动被发现：

~~~bash
# macOS
python3 -m unittest discover -s tests -v
~~~

~~~bat
:: Windows
python -m unittest discover -s tests -v
:: 没有 python 就用 py（安装 Python 时自带的启动器）
py -m unittest discover -s tests -v
~~~

预期结果：**80 项全部通过**（Windows 上另有 16 项 macOS 专属用例自动跳过）。其中

- `tests/test_windows.py` 用「假 Win32 层」记录该发哪些按键，所以**在 macOS 上也能跑**，
  不需要真的动键盘
- Windows 上跳过 `TestHotkeyTap`（那是 macOS `CGEventTap` 的拦截逻辑，共 16 项）；
  Windows 侧的快捷键逻辑由 `TestWinHotkeyTap` 覆盖
- `tests/e2e_mac.py` 会真的操作键盘和 TextEdit，只在 macOS 上手动跑：
  `python3 tests/e2e_mac.py`（需先退出 TextEdit，且屏幕不能锁定）

### Windows 提示「没找到 Python」但明明装了

最常见的原因不是没装，而是 **PATH 没生效**，或者 `python` 被系统里的
「Microsoft Store 应用安装程序」占位符挡住了（它不是真的 Python，运行只会打印一句提示）。

先分辨是哪种情况：

~~~bat
where python
python -c "import sys; print(sys.version)"
py -0
~~~

- `python -c` 能打印版本号 → PATH 正常，直接用
- 提示找不到命令，但 `py -0` 能列出版本 → 用 `py` 代替 `python`
- `where python` 指向 `...\WindowsApps\python.exe` → 那是 Store 占位符，
  关掉它：**设置 → 应用 → 高级应用设置 → 应用执行别名**，把 `python.exe` / `python3.exe` 关掉

把 Python 加进 PATH（临时，只对当前窗口有效）：

~~~bat
set PATH=%LOCALAPPDATA%\Programs\Python\Python314;%LOCALAPPDATA%\Programs\Python\Python314\Scripts;%PATH%
~~~

永久生效（把版本号换成你自己的）：

1. `Win + R` → 输入 `sysdm.cpl` → 高级 → **环境变量**
2. 在「用户变量」里选中 `Path` → 编辑 → 新建，加入上面那两行路径
3. **关掉并重新打开**终端（旧窗口不会自动读取新 PATH）

或者直接重跑 Python 安装程序，勾选 `Add python.exe to PATH`。

`start-autotype.bat` 已经改成「真的试着运行一次 Python」来判断可用性，
遇到 Store 占位符会自动改试 `py`，两个都不行时才会报错并打印上面这份指引。

### `--dry-run` 里 emoji 显示成问号

不是注入坏了，是当前终端编码（简体中文 Windows 的 GBK/936）根本表示不了 emoji。
v1.6.3 起这一类字符改用转义显示：`😀` 会打印成 `\U0001f600`，
换行符在 GBK 下显示为 `\n`（UTF-8 终端仍是 `⏎`）。
**真正注入的内容一个字符都不会变**，用假 {BTSendInput}` 抓到的是完整的代理对。

### 从记事本另存的 txt 读不进来

v1.6.2 起 `--file` 先按 UTF-8 解，失败再按 GB18030（兼容简体中文 ANSI/GBK），
并自动剥掉记事本写入的 UTF-8 BOM；实在解不了的字节换成 `?` 也不会崩。
标准输入（`--file -`）同样固定按 UTF-8 解码，不再受控制台代码页影响；
管道里混进坏字节时，孤立的半个 emoji 会被换成 `?`，而不是打到一半抛异常。

### 写 Windows 端到端测试要知道的两件事

1. **注入的按键是异步投递的**：实测 `SendInput` 之后约 **0.5 秒**目标窗口才成批收到
   内容。写完立刻读回控件文本会得到空字符串——先「等够时间，且连续几次读到的内容
   一致」再断言。
2. **Esc 可能是瞬时点按**：`GetAsyncKeyState` 的 `0x8000` 位只表示「此刻正按住」，
   合成的快速点按会整个落在两次轮询之间。脚本现在同时看 `0x0001` 锁存位
   （自上次调用以来按下过），测试里就不必刻意按住 150 毫秒。

### 输出重定向到文件时崩溃（GBK 代码页）

简体中文 Windows 的控制台代码页是 936（GBK）。把输出接管道或写文件时，
Python 会退回 GBK 编码，遇到 `✓` `⌘` 这类符号以前会直接抛 `UnicodeEncodeError`。
v1.6.1 起标准流统一 `errors="replace"`，Windows 上的提示也改用 ASCII 标记
（`[OK]` / `[X]` / `[!]`），中文正文照常输出。
