# 自动打字机 autotype.py（macOS）

> 你复制文本 → 点进网页输入框 → 按 **⌃⌥⌘N** → 脚本自己把文字逐字敲进去。

纯 macOS 系统接口实现，**不需要 pip 安装任何依赖**。

## 特点

- **⌃⌥⌘N 触发，不用抢时间点窗口**：复制文本后脚本只「待命」，等你把光标点进输入框、
  按 ⌃⌥⌘N 才真正开始输入（这一次按键被脚本接管，不是原生粘贴，所以不会出现两份内容）
- **快捷键避开了系统冲突**：不用 ⌘⌥N（那是 Finder 的「新建智能文件夹」），而是三修饰键
  组合 ⌃⌥⌘N，macOS 自身和常见 App 都没有占用它
- **默认「逐字输入」，完全不碰剪贴板**：靠合成键盘事件一个字符一个字符敲进去，所以对
  **禁用了粘贴的输入框**（如学习通答题框、某些考试系统）照样能输入；`--method paste`
  仍然保留，但需要显式指定
- **两种输入方式**
  - `type`（默认）：逐字敲键盘，速度可调、带随机抖动，像真人打字，可用 Esc 中止
  - `paste`：⌘V 粘贴，速度最快，但会被「禁止粘贴」的网站拦截（学习通就是这样）
- **自动处理中文输入法**：中文输入法（豆包/搜狗/系统拼音…）会把按键当拼音吞掉，
  脚本会在打字前**临时切到英文键盘布局 ABC**，打完自动切回原输入法
- **不会让 ⌘ 卡住**：粘贴时把 Command 当作真实按键按下再松开，避免系统残留「⌘ 一直按着」
- **换行策略可配**：Shift+回车（聊天框默认）/ 回车 / 空格 / 丢弃，避免把消息提前发出去
- 支持 `--click X,Y` 先点坐标再输入、`--file` 读文件、`--text` 直接指定、`--dry-run` 演练
- 自带环境自检与完整测试（44 项单元/集成测试 + 14 项真实按键端到端测试）

## 快速开始（3 步）

1. **授权**（只需一次）
   系统设置 → 隐私与安全性 → 辅助功能 → 打开你的终端 App（Terminal / iTerm / VS Code 等）。
   若仍不生效，再把 `python3` 可执行文件本身也加进去（路径可用 `which python3` 查看）。
2. **启动**

~~~bash
cd autotyper
python3 autotype.py
# 或者双击 start-autotype.command
# 也可以在终端里带参数：./start-autotype.command --hotkey cmd-v
~~~

3. **使用**：复制一段文字（⌘C）→ 用鼠标点进网页输入框 → 按 **⌃⌥⌘N** → 文字自己打进去。

其它自检/帮助：

~~~bash
python3 autotype.py --selftest   # 检查辅助功能权限、剪贴板、⌃⌥⌘N 监听、输入法状态
python3 autotype.py --help       # 全部参数
~~~

## 常用场景

| 场景 | 命令 |
|------|------|
| 聊天框/网页输入框（默认） | `python3 autotype.py` |
| 单行搜索框（不要回车提交） | `python3 autotype.py --newline space` |
| 直接输入一段文字 | `python3 autotype.py --text "你好，世界"` |
| 输入文件内容 | `python3 autotype.py --file note.txt` |
| 禁粘贴的输入框（学习通答题框等） | 默认即可，就是逐字输入 |
| 超长文本 / 复杂 emoji / 想最快 | `python3 autotype.py --method paste` |
| 长文本自动改用粘贴（如 ≥1000 字） | `python3 autotype.py --auto-paste-chars 1000` |
| 粘贴后想保留原剪贴板 | `--method paste --restore-clipboard` |
| 改用 ⌘⌥N / ⌘⇧V / ⌘V 作为开始信号 | `python3 autotype.py --hotkey cmd-opt-n` |
| 不想用快捷键，回到倒计时 | `python3 autotype.py --trigger delay --delay 3` |
| 复制完立刻输入（不等待） | `python3 autotype.py --trigger now` |
| 先点击屏幕坐标再输入 | `python3 autotype.py --click 640,420` |
| 启动时剪贴板里已有内容也要输入 | `python3 autotype.py --initial --once` |
| 相同内容允许重复输入 | `python3 autotype.py --repeat-ok` |
| 只演练、不动键盘 | `python3 autotype.py --dry-run --text "abc"` |
| 打字慢一点更像真人 | `python3 autotype.py --speed 12` |

## 参数速查

| 参数 | 默认 | 说明 |
|------|------|------|
| `--hotkey {ctrl-opt-cmd-n,cmd-opt-n,cmd-shift-v,cmd-v}` | `ctrl-opt-cmd-n` | 开始输入的快捷键（⌃⌥⌘N / ⌘⌥N / ⌘⇧V / ⌘V） |
| `--trigger {hotkey,delay,now}` | `hotkey` | 开始信号：按快捷键 / 倒计时 / 立即（旧写法 `cmd-v` 仍兼容） |
| `--delay 秒` | `3` | 仅 `--trigger delay` 使用：倒计时秒数 |
| `--auto-paste-chars N` | `0` | 文本 ≥ N 字自动改用粘贴；默认 `0` = 关闭，始终逐字输入 |
| `--method {type,paste}` | `type` | 逐字敲（禁粘贴的框也能用）/ 一键粘贴（会被网站拦） |
| `--speed 字/秒` | `25` | 逐字打字速度，0 表示不等待 |
| `--newline {shift-enter,enter,space,skip}` | `shift-enter` | 换行处理方式 |
| `--poll 秒` | `0.3` | 剪贴板轮询间隔 |
| `--text` / `--file` | - | 直接指定文本 / 从文件读取（`-` 表示 stdin） |
| `--click X,Y` | - | 输入前先点击屏幕坐标 |
| `--once` | 关 | 处理一次剪贴板变化后退出 |
| `--initial` | 关 | 启动时先输入剪贴板已有内容 |
| `--repeat-ok` | 关 | 允许重复输入相同文本 |
| `--no-strip` | 关 | 保留结尾换行/空格（默认去掉，防止误发送） |
| `--restore-clipboard` | 关 | paste 完成后恢复原剪贴板 |
| `--no-jitter` / `--no-esc-abort` | 关 | 关闭速度抖动 / Esc 中止 |
| `--no-switch-layout` | 关 | 不临时切换输入法（中文输入法下可能丢字） |
| `--dry-run` | 关 | 只打印按键计划，不真正输入（也不会抢快捷键） |
| `--selftest` | - | 环境/权限自检 |

退出方式：终端里 `Ctrl+C`；输入过程中按 `Esc` 立即中止。

## 工作原理

1. `pbpaste` 每 0.3 秒读一次剪贴板，内容变化即进入「待命」（相同内容默认只输入一次）
2. **待命时**脚本用 `CGEventTapCreate` 装一个会话级键盘监听：
   - 看到你按 ⌃⌥⌘N（修饰键需正好匹配，少一个或多一个都不算）→ 吞掉这次按键（`triggered`），
     由脚本自己输入文本，避免「原生粘贴 + 脚本输入」两份内容
   - 普通 ⌘V、或没在待命时 → 监听放行，就是普通的系统粘贴
   - 脚本自己发出的按键带内部标记（`EVENT_MAGIC`），监听会直接放行，不会自己吞自己
3. 触发后：
   - `type`（默认）：通过 CoreGraphics `CGEventCreateKeyboardEvent + CGEventKeyboardSetUnicodeString`
     逐字发送 Unicode 键盘事件（中文/emoji 不依赖输入法；换行按 `--newline` 策略转成 Shift+回车等）。
     因为是「假装键盘打字」而不是粘贴，**被禁止粘贴的输入框也拦不住它**
   - `paste`：`pbcopy` 写入文本后发送 ⌘V（⌘ 按下/松开成对发送，不会残留修饰键），可自动恢复原剪贴板
   - 只有显式设了 `--auto-paste-chars N` 且文本长度 ≥ N 时，才会自动改用粘贴
4. 打字前用 HIToolbox `TISSelectInputSource` 把输入源临时切到 ABC，结束后恢复原输入法；
   若当前本来就是英文键盘布局则完全不动
5. 打字期间按 Esc 会立即停止

## 常见问题

**Q：完全没有反应？**
先跑 `python3 autotype.py --selftest`。多半是没给终端「辅助功能」权限
（macOS 会静默丢弃模拟按键，快捷键监听也装不上）。授权后建议重启终端。
若自检里「快捷键触发器」是 ✗，脚本会自动退回倒计时方式并提示。

**Q：为什么用 ⌃⌥⌘N？**
三修饰键组合不会被 macOS 和常见 App 占用，也和脚本可能用到的 ⌘V 完全不重叠。
之前的 ⌘⌥N 会和 **Finder 的「新建智能文件夹」（⌥⌘N）** 撞车，所以换掉了。
想换：`--hotkey cmd-opt-n` / `--hotkey cmd-shift-v` / `--hotkey cmd-v`。

**Q：按 ⌃⌥⌘N 之后没有粘贴原文，而是逐字打字？**
这是设计行为：待命状态下这次 ⌃⌥⌘N 被脚本接管，用来「开始输入」，内容由脚本一个字一个字敲进去。
输入完成后快捷键立即恢复正常。

**Q：网站禁止粘贴（学习通答题框就是这样）怎么办？**
用默认的逐字输入即可，不需要任何额外参数。脚本发的是**合成键盘事件**，网页只看到
「一个字符一个字符被敲进来」，没有任何粘贴动作，所以「禁止粘贴」的检测抓不到它。
别加 `--method paste`（那才会走 ⌘V，会被拦）。

**Q：怎么开始/结束一轮？**
复制 → 点进输入框 → 按 ⌃⌥⌘N 开始 → 打完（或按 Esc 中止）后监听自动解除，
这段时间之外所有快捷键都是系统自己的行为。

**Q：中文被输入成拼音 / 丢字？**
说明输入法切换没生效。检查系统设置里是否启用了 `ABC` 或 `US` 键盘布局；
`--no-switch-layout` 只建议在本来就是英文输入时使用。逐字输入长文本较慢（默认 25 字/秒，
可用 `--speed` 调快），中途按 Esc 可中止。

**Q：消息还没写完就发出去了？**
单行输入框里回车会提交表单，改用 `--newline space`；默认已去掉复制内容结尾多余的换行。

**Q：长文本逐字打太慢？**
不用管：≥ 400 字会自动改用粘贴（`--auto-paste-chars` 可调阈值）；也可以直接 `--method paste`。

**Q：剪贴板被改掉了？**
`paste` 模式默认会用你的文本覆盖剪贴板；加 `--restore-clipboard` 结束后恢复。

**Q：密码框/安全输入框没反应？**
macOS 的 Secure Input 会禁止合成按键，这是系统安全设计，任何脚本都绕不过，请手动输入。

**Q：字打到别的窗口里去了？**
合成按键永远发给「当前焦点窗口」。按 ⌃⌥⌘N 之前确认光标已经在目标输入框里；
也可以用 `--click` 先把光标点到指定位置。

**Q：复制同样的内容第二次没输入？**
默认相同内容只输入一次（防止误触发），加 `--repeat-ok` 即可。

## 测试

~~~bash
cd autotyper
python3 -m unittest discover -s tests -p 'test_*.py'   # 44 项，约 2 秒，不动键盘
python3 tests/e2e_mac.py                               # 真实按键端到端（会抢占屏幕焦点，工作时勿跑）
~~~

`tests/e2e_mac.py` 会在 TextEdit 里验证：⌃⌥⌘N 触发逐字输入（中文/数字/换行）、
触发用的快捷键不会重复原生粘贴、超长文本（显式开阈值时）自动改用粘贴、剪贴板监听 + ⌃⌥⌘N、
**待命时普通 ⌘V 仍照常粘贴且不会误触发**、未待命时 ⌘V 原生粘贴、倒计时方式、Esc 中止；
若焦点被其他窗口抢走会自动跳过（不会乱打字）。

## 文件说明

| 文件 | 说明 |
|------|------|
| `autotype.py` | 主脚本（单文件，无依赖） |
| `start-autotype.command` | 双击启动（监听剪贴板，按 ⌃⌥⌘N 输入；可带参数，如 `--hotkey cmd-v`） |
| `tests/test_autotype.py` | 文本处理/按键计划/快捷键拦截逻辑/CLI 单元测试 |
| `tests/test_watch_integration.py` | 剪贴板监听集成测试（dry-run，不动键盘） |
| `tests/e2e_mac.py` | 真实按键端到端测试（TextEdit） |

## 已知限制

- 仅支持 macOS（依赖 CoreGraphics / HIToolbox / pbpaste）
- 快捷键监听需要「辅助功能」权限；权限不足会自动退回倒计时
- 合成按键无法输入到 Secure Input 密码框
- 输入时会占用键盘焦点，请在按快捷键前确认光标位置
- 不修改任何系统设置；输入法切换在每次打字结束后立即恢复
