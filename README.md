# 自动打字机 autotyper

> 复制一段文字 → 点进任意输入框 → 按 `⌃⌥⌘N`，文字自己打进去。

一个 macOS 小工具：把你复制到剪贴板的内容，自动「打」到当前光标所在的输入框里——
网页表单、聊天框、文档、笔记软件都行。

![platform](https://img.shields.io/badge/platform-macOS-lightgrey)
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
  复制之后脚本只是「待命」，等你把光标点进目标输入框、按下 `⌃⌥⌘N` 才真正开始，
  不会出现「倒计时结束但我还没点好」的尴尬。

- **逐字输入，不碰剪贴板**
  一个字一个字地「打」进去，网页看到的是真实的键盘输入。
  所以**即使网站禁止粘贴也能用**（很多答题系统、在线考试、银行/政务表单都会拦粘贴）。

- **不打扰你日常使用**
  `⌃⌥⌘N` 这组快捷键 macOS 和常见软件都没占用，平时 `⌘V` 粘贴、`⌘C`
  复制完全不受影响；输入结束监听立刻解除。

- **中文、emoji 都不乱码**
  检测到中文输入法时会临时切到英文键盘布局，打完自动切回来，不会打成一串拼音。

- **随时可以中止**
  打到一半发现不对，按 `Esc` 立即停下。

- **零依赖**
  只用 macOS 自带能力，不需要 `pip install` 任何东西。

## 快速开始

### 1. 准备

- macOS 12 或更新版本
- Python 3（系统自带即可；终端里输入 `python3 --version` 能看到版本号就行）

### 2. 下载

~~~bash
git clone https://github.com/Wangsheyu/autotyper.git
cd autotyper
~~~

（也可以点页面右上角 `Code` → `Download ZIP`，解压后进入文件夹。）

### 3. 授权（只需一次）

系统设置 → 隐私与安全性 → **辅助功能** → 打开你用来运行脚本的终端 App
（Terminal / iTerm / VS Code 等）。

> 没有这一步，macOS 会静默丢弃所有模拟按键，表现为「脚本运行了但什么都没输入」。

### 4. 启动

~~~bash
python3 autotype.py
~~~

或者直接**双击** `start-autotype.command`。

### 5. 使用

1. 复制一段文字（`⌘C`）
2. 用鼠标点进要输入的输入框
3. 按 `⌃⌥⌘N` —— 文字自己打进去

想退出：终端里按 `Ctrl+C`。

## 操作指南

### 常用场景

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

默认 `⌃⌥⌘N`。想换：

~~~bash
python3 autotype.py --hotkey cmd-opt-n     # ⌘⌥N
python3 autotype.py --hotkey cmd-shift-v   # ⌘⇧V
python3 autotype.py --hotkey cmd-v         # ⌘V（不建议，会和粘贴抢）
~~~

### 参数速查

| 参数 | 默认 | 说明 |
|---|---|---|
| `--hotkey` | `ctrl-opt-cmd-n` | 开始输入的快捷键 |
| `--trigger` | `hotkey` | 开始方式：快捷键 / 倒计时 / 立刻 |
| `--delay` | `3` | 倒计时秒数（仅 `--trigger delay`） |
| `--method` | `type` | `type` 逐字输入 / `paste` 粘贴 |
| `--speed` | `25` | 打字速度（字/秒） |
| `--newline` | `shift-enter` | 换行方式：`shift-enter`/`enter`/`space`/`skip` |
| `--text` / `--file` | — | 直接指定文字 / 从文件读 |
| `--click` | — | 输入前先点击 `X,Y` |
| `--dry-run` | 关 | 只演练，不动键盘 |

完整参数见 `python3 autotype.py --help`。

## 常见问题

**Q：按了快捷键，什么都没发生？**

先检查两件事：终端 App 有没有拿到「辅助功能」权限（见上文第 3 步，权限变更后要重启终端）；
以及光标确实在输入框里——脚本只会把文字发给当前获得焦点的窗口。

另外可以运行自检：

~~~bash
python3 autotype.py --selftest
~~~

它会把权限、剪贴板、快捷键监听、输入法状态逐项列出来。

**Q：网站禁止粘贴，还能用吗？**

能，而且**默认就是能用的**。脚本是模拟键盘一个字一个字敲进去，不是粘贴，
所以「禁用粘贴」的检测抓不到它。

**Q：为什么不用 ⌘V 触发？**

`⌘V` 是你最常用的粘贴，脚本待命时会把它截走，误触风险太高。
`⌃⌥⌘N` 平时几乎没人用，不会冲突。

**Q：中文被打成拼音了？**

说明输入法切换没生效。确认系统设置里启用了 `ABC` 或 `US` 键盘布局；
或者改用 `--method paste`。

**Q：几百字要打十几秒，太慢？**

逐字输入本质就是慢一些（默认 25 字/秒）。可以 `--speed 60` 提速；
目标网站允许粘贴的话，`--method paste` 是瞬间完成。

**Q：文字打一半，消息被发出去了？**

单行输入框里回车等于提交，改用 `--newline space`（换行变空格）。
脚本默认还会去掉复制内容末尾多余的换行，减少误发。

**Q：密码框里没反应？**

macOS 对密码框启用「安全输入」，禁止一切模拟按键——这是系统级安全设计，任何工具都绕不过，请手动输入。

**Q：会不会读取我的隐私数据？**

脚本只读剪贴板里你复制的文字，不联网、不上传、不写日志。所有代码都在 `autotype.py` 里，可以自己看。

## 兼容性与限制

- 仅支持 **macOS**（使用系统级键盘事件与输入法接口）
- 需要**辅助功能**权限；没授权时会静默失败（所以请先跑自检）
- 密码框等「安全输入」场景无法输入
- 文字只会进入**当前焦点**窗口，输入前请确认光标位置
- 输入期间会临时切换输入法，结束后自动还原

---

想修改或自己跑测试，代码和测试都在本仓库：
`autotype.py`（主脚本）、`tests/`（单元测试与真实按键端到端测试）。
