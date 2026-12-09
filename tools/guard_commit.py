"""Claude Code PreToolUse Hook：阻擋把原始資料或 .env 加進版本控制。

Claude Code 會把即將執行的工具呼叫以 JSON 從 stdin 傳進來；
若是 Bash 指令且含有 `git add` 加上 data/raw、data/interim 或 .env，就以代碼 2 結束（= 阻擋），
並在 stderr 說明原因（Claude 會看到這段訊息）。
"""
import json
import re
import sys

try:
    payload = json.load(sys.stdin)
except ValueError:
    sys.exit(0)
cmd = (payload.get("tool_input") or {}).get("command", "")
if re.search(r"\bgit\s+add\b", cmd):
    if re.search(r"(^|\s|/)(data/raw|data/interim|\.env)(\s|/|$)", cmd) or re.search(r"\s(-A|--all|\.)(\s|$)", cmd):
        print("已阻擋：不可把 data/raw、data/interim 或 .env 加進版本控制；"
              "也請不要用 git add -A／git add .，改為逐一指定檔案。", file=sys.stderr)
        sys.exit(2)
sys.exit(0)
