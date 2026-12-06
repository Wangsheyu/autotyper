#!/bin/bash
# 双击运行：自动打字机 v1.6.2
#   复制文本 → 用鼠标点进网页输入框 → 按 ⌃⌥⌘N 开始输入（这一次按键由脚本接管，不是粘贴）
#
# 也可以在终端里带参数运行，例如：
#   ./start-autotype.command --hotkey cmd-opt-n        # 改用 ⌘⌥N 作为开始信号
#   ./start-autotype.command --hotkey cmd-shift-v      # 改用 ⌘⇧V 作为开始信号
#   ./start-autotype.command --trigger delay --delay 3 # 回到倒计时方式
#   ./start-autotype.command --method paste            # 一律用粘贴，最快
#   ./start-autotype.command --newline space           # 单行搜索框：换行变空格
set -u
cd "$(dirname "${0}")" || exit 1

if [ ! -f autotype.py ]; then
  echo "找不到 autotype.py，请把本文件和 autotype.py 放在同一个文件夹里。"
  read -r -p "按回车键退出…" _
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "未找到 python3，请先安装 Python 3（https://www.python.org/downloads/）"
  read -r -p "按回车键退出…" _
  exit 1
fi

# ---- 根据传入参数决定提示文案（默认 ⌃⌥⌘N，和 autotype.py 的 --hotkey 保持一致）
hotkey_label="⌃⌥⌘N"
mode="hotkey"
prev=""
for arg in "$@"; do
  case "${prev}" in
    --hotkey)
      case "${arg}" in
        cmd-v) hotkey_label="⌘V" ;;
        cmd-shift-v) hotkey_label="⌘⇧V" ;;
        cmd-opt-n) hotkey_label="⌘⌥N" ;;
        ctrl-opt-cmd-n) hotkey_label="⌃⌥⌘N" ;;
      esac ;;
    --trigger) mode="${arg}" ;;
  esac
  case "${arg}" in
    --hotkey=*)
      case "${arg#*=}" in
        cmd-v) hotkey_label="⌘V" ;;
        cmd-shift-v) hotkey_label="⌘⇧V" ;;
        cmd-opt-n) hotkey_label="⌘⌥N" ;;
        ctrl-opt-cmd-n) hotkey_label="⌃⌥⌘N" ;;
      esac ;;
    --trigger=*) mode="${arg#*=}" ;;
  esac
  prev="${arg}"
done

echo "==================================================================="
echo " 自动打字机 v1.6.2"
case "${mode}" in
  delay) echo " 用法：复制文本 → 点进输入框 → 等倒计时结束自动开始输入" ;;
  now)   echo " 用法：复制文本 → 立刻输入到当前获得焦点的输入框" ;;
  *)     echo " 用法：复制文本 → 用鼠标点进输入框 → 按 ${hotkey_label} 开始输入"
         echo "       （逐字输入，不碰剪贴板；禁止粘贴的网页也拦不住）" ;;
esac
echo " Ctrl+C 退出 | 输入中按 Esc 中止 | 相同内容只输入一次"
echo "==================================================================="
echo "提示：如果按键没有反应，请到 系统设置 → 隐私与安全性 → 辅助功能 里勾选终端。"
echo

exec python3 autotype.py "$@"
