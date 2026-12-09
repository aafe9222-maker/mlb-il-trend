"""一鍵重跑：python run_all.py

依序執行：擷取（有快取就跳過）→ 分類器 A → 分類器 B → A/B 比對 → 串傷兵期
→ 擷取出賽紀錄（有快取就跳過）→ 用出賽紀錄校正結束日 → 分析作圖 → 敏感度分析 → 自動檢查 → 抽樣表
"""
import os
import subprocess
import sys
import time
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
STEPS = ["fetch.py", "classify_a.py", "classify_b.py", "compare_classifiers.py",
         "build_stints.py", "fetch_gamelogs.py", "refine_stints.py",
         "analyze.py", "sensitivity.py", "checks.py", "sample_for_verification.py"]

env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONWARNINGS": "ignore"}
t0 = time.time()
for step in STEPS:
    print(f"\n=== {step} ===", flush=True)
    r = subprocess.run([sys.executable, step], cwd=SRC, env=env)
    if r.returncode != 0:
        sys.exit(f"步驟 {step} 失敗（代碼 {r.returncode}），已停止。")
print(f"\n全部完成，耗時 {time.time() - t0:.0f} 秒。關鍵數字見 outputs/key_numbers.json")
