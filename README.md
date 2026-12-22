# 自动打字机 autotyper

> 复制一段文字 → 点进任意输入框 → 按一下快捷键，文字自己打进去。

**macOS `⌃⌥⌘N`** ｜ **Windows `Ctrl+Alt+Shift+N`**

![platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey)
![python](https://img.shields.io/badge/python-3.9%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![license](https://img.shields.io/badge/license-MIT-green)

**⬇️ [下载最新版](https://github.com/Wangsheyu/autotyper/releases/latest)** —— 解压即用，不用装任何依赖

---

## 三十秒上手

**1. 下载解压** —— 点上面那个下载链接，解压到任意文件夹。

**2. 启动**

| 系统 | 最省事的启动方式 |
|---|---|
| macOS | 双击 `start-autotype.command` |
| Windows | 双击 `start-autotype.bat` |

也可以用终端：`python3 autotype.py`（Windows 换成 `python autotype.py`）。

**3. 使用** —— 就三步：

1. 复制要输入的文字（`⌘C` / `Ctrl+C`）
2. 用鼠标点进要填的输入框
3. 按快捷键（`⌃⌥⌘N` / `Ctrl+Alt+Shift+N`）—— 文字自己打进去

> 打到一半想停下：按 `Esc`。想退出程序：终端里按 `Ctrl+C`。
> macOS 第一次用必须先授权，见下面的[安装](#安装)。

## 它能做什么

| 你在做什么 | 它帮你省掉什么 |
|---|---|
| 把一大段答案填进网页答题框 | 手动重敲几百字 |
| 在聊天框里发一段长文字 | 反复复制粘贴、担心粘贴被禁 |
| 往笔记/文档里灌入整理好的内容 | 一个个字敲 |
| 输入中文、emoji、特殊符号 | 输入法来回切换 |

## 为什么用它

- **逐字输入，不碰剪贴板** —— 一个字一个字地「打」进去，网页看到的是真实键盘输入。
  所以**禁粘贴的网站也能用**（在线考试、答题系统、银行/政务表单常常拦粘贴）。
- **一键开始，不用抢时间** —— 复制后脚本只是待命，等你点好输入框、按下快捷键才动，
  不会出现「倒计时结束但我还没点好」的尴尬。
- **不打扰你日常使用** —— 平时不占用 `⌘V`/`Ctrl+V`；输入结束监听立刻解除；
  Windows 上更彻底，**不待命时根本不注册**这个快捷键。
- **中文、emoji 不乱码** —— macOS 打字时临时切到英文布局，打完还原；
  Windows 直接注入 Unicode 码元，与输入法无关。
- **随时中止** —— 发现打错了，按 `Esc` 立即停下。
- **零依赖、不联网** —— 只用系统自带能力，不需要 `pip install`；
  只读你复制的文字，不上传、不写日志，全部代码就在 `autotype.py` 一个文件里。

## 安装

### macOS

1. **系统要求**：macOS 12 或更新，Python 3 系统自带，无需安装。
2. **授予权限**（必做，否则脚本运行了却一个字都打不出来）：
   系统设置 → 隐私与安全性 → **辅助功能** → 勾选你用来运行脚本的终端 App
   （Terminal / iTerm / VS Code 等）。
   改完权限**要重启终端**才生效。
3. 双击 `start-autotype.command` 启动。
   （如果 macOS 提示「无法打开，因为来自身份不明的开发者」，右键该文件 → 打开 → 打开。）

### Windows

1. **系统要求**：Windows 10 / 11，Python 3.9 或更新版本。
   从 [python.org](https://www.python.org/downloads/) 下载安装，**安装时勾选
   `Add python.exe to PATH`**。
2. 双击 `start-autotype.bat` 启动。
3. 不需要任何额外授权。

> 提示「没找到 Python」？大概率不是没装，见 [FAQ](#常见问题)。

## 用法

### 常用场景

下表以 macOS 的 `python3` 为例，Windows 把 `python3` 换成 `python` 即可。

| 我想…… | 命令 |
|---|---|
| 普通网页输入框 / 聊天框 | `python3 autotype.py` |
| 单行搜索框（怕回车直接提交） | `python3 autotype.py --newline space` |
| 直接输入指定文字 | `python3 autotype.py --text "你好，世界"` |
| 输入文件里的内容 | `python3 autotype.py --file note.txt` |
| 网址禁粘贴、但这段只想要快 | `python3 autotype.py --method paste` |
| 打字速度太慢 | `python3 autotype.py --speed 50` |
| 先点一下屏幕某个位置再输入 | `python3 autotype.py --click 640,420` |
| 不想用快捷键，改成倒计时 | `python3 autotype.py --trigger delay --delay 5` |
| 复制完立刻输入 | `python3 autotype.py --trigger now` |
| 只想看看会发生什么 | `python3 autotype.py --dry-run --text "abc"` |
| 环境有没有配好 | `python3 autotype.py --selftest` |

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
| `--no-initial` | 关 | 启动时忽略剪贴板里已有的内容（默认会直接用） |

完整参数见 `python3 autotype.py --help`（Windows：`python autotype.py --help`）。

## 常见问题

**Q：按了快捷键，什么都没发生？**

先确认一件事：**先复制再启动、还是启动后再复制，都可以**——脚本启动时会把剪贴板里
已有的内容当成待输入文本（想忽略可加 `--no-initial`）；按快捷键时剪贴板里若没有文字，
终端会直接提示，不会毫无反应。

再跑一次自检，它会逐项列出权限、剪贴板、快捷键、输入方式：

~~~bash
python3 autotype.py --selftest     # Windows: python autotype.py --selftest
~~~

- **macOS**：多半是终端 App 没拿到「辅助功能」权限（见[安装](#macos)），权限变更后要重启终端。
- **Windows**：检查目标窗口是不是「以管理员身份运行」的（见下面那条）。
- 两个平台都请确认光标确实在输入框里——文字只会进当前获得焦点的窗口。

**Q：网站禁止粘贴，还能用吗？**

能，而且**默认就是能用的**。脚本是模拟键盘一个字一个字敲，不是粘贴，所以「禁止粘贴」
的检测抓不到它。只有你显式加了 `--method paste` 才会走粘贴。

**Q：几百字要打十几秒，太慢？**

逐字输入本质就慢（默认 25 字/秒）。可以 `--speed 60` 提速；目标网站允许粘贴的话，
`--method paste` 瞬间完成。

**Q：文字打一半，消息被发出去了？**

单行输入框里回车等于提交。改用 `--newline space`（换行变空格）。脚本默认还会去掉
复制内容末尾多余的换行，减少误发。

**Q：为什么不用 `⌘V` / `Ctrl+V` 触发？**

那是你最常用的粘贴，脚本待命时会把它截走，误触风险太高。macOS 用 `⌃⌥⌘N`
（避开 Finder 的 `⌥⌘N`），Windows 用 `Ctrl+Alt+Shift+N`（避开系统热键）。

**Q：中文被打成拼音了？**（macOS）

确认系统设置里启用了 `ABC` 或 `US` 键盘布局；或者改用 `--method paste`。
Windows 不会有这个问题（Unicode 注入与输入法无关）。

**Q：Windows 提示「没找到 Python」但明明装了？**

最常见的是 PATH 没生效，或者 `python` 被「Microsoft Store 应用安装程序」的占位符挡住了。
先分辨是哪种情况：

~~~bat
where python
python -c "import sys; print(sys.version)"
py -0
~~~

- `python -c` 能打印版本号 → PATH 正常，直接用
- 提示找不到命令但 `py -0` 有输出 → 把命令里的 `python` 换成 `py`
- `where python` 指向 `...\WindowsApps\python.exe` → 那是商店占位符，
  在 **设置 → 应用 → 高级应用设置 → 应用执行别名** 里关掉 `python.exe` / `python3.exe`

启动器本身已经会自动探测并退回 `py`，两个都不行时才会报错。

**Q：Windows 上 `Ctrl+Alt+Shift+N` 被别的软件占了？**

终端会提示注册失败并自动退回倒计时方式。改用 `--hotkey ctrl-alt-n`，
或者 `--trigger delay --delay 3`。

**Q：Windows 上给「以管理员身份运行」的程序输入没反应？**

这是 Windows 的 UIPI 限制：普通权限的进程不能给高权限窗口注入按键。让脚本也用管理员
权限运行（右键终端 → 以管理员身份运行），或者目标程序别用管理员权限启动。

**Q：密码框里没反应？**

macOS 的「安全输入」和 Windows 的安全控件会拦截一切模拟按键，这是系统级安全设计，
任何工具都绕不过，请手动输入。

**Q：会不会读取我的隐私数据？**

不会。脚本只读剪贴板里你复制的文字，不联网、不上传、不写日志。

**Q：`--dry-run` 里 emoji 显示成 `?` 或 `\U0001f600`？**

是终端编码显示的问题，不是内容坏了。简体中文 Windows 的控制台代码页是 GBK(936)，
表示不了 emoji，脚本会改用转义写法显示（`\U0001f600`）；**实际注入的字符完全正确**。

## 兼容性与限制

- 支持 **macOS 12+** 与 **Windows 10/11**
- macOS 需要**辅助功能**权限，没授权会静默失败（请先跑 `--selftest`）
- Windows 下不能给管理员权限的窗口输入（UIPI 限制）
- 密码框等「安全输入」场景无法输入
- 文字只会进入**当前焦点**窗口，输入前请确认光标位置
- macOS 输入期间会临时切换输入法，结束后自动还原

## 许可证

[MIT](LICENSE) © 2026 Wangsheyu

想改代码或跑测试，见 [开发与测试说明](docs/开发与测试.md)。
