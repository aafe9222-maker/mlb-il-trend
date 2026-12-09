"""把專案資料夾打包成繳交用的 zip。

用法（在專案資料夾裡執行）：
    python tools/make_submission_zip.py

輸出：專案資料夾「旁邊」的 <資料夾名稱>.zip，例如 ../M1234567_10_mlb_il.zip。
先把資料夾名稱改成自己的學號再執行，zip 會跟著用新名稱。

排除的東西：
- 虛擬環境、快取：.venv/、__pycache__/、*.pyc
- 原始資料（MLB 版權，不重新散布）：data/raw/、data/interim/
- 執行紀錄：logs/
- 不需要繳交的簡報附件：簡報素材包（給其他 AI 用的）、舊版的上台理解手冊_完整版.docx
- Office 開檔時產生的暫存檔：~$ 開頭的檔案
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXCLUDE_DIRS = {
    ".venv",
    "__pycache__",
    "data/raw",
    "data/interim",
    "logs",
    "簡報/簡報素材包",
}
EXCLUDE_FILES = {
    "簡報/簡報素材包.zip",
    "簡報/簡報素材包_完整版.zip",
    "簡報/上台理解手冊_完整版.docx",
}


def excluded(rel: str) -> bool:
    parts = rel.split("/")
    for i in range(1, len(parts) + 1):
        if "/".join(parts[:i]) in EXCLUDE_DIRS or parts[i - 1] == "__pycache__":
            return True
    name = parts[-1]
    return rel in EXCLUDE_FILES or name.endswith(".pyc") or name.startswith("~$")


def main() -> None:
    out = ROOT.parent / f"{ROOT.name}.zip"
    if out.exists():
        print(f"{out} 已經存在，請先刪掉或改名再執行。")
        sys.exit(1)
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(ROOT.rglob("*")):
            rel = p.relative_to(ROOT).as_posix()
            if p.is_file() and not excluded(rel):
                z.write(p, f"{ROOT.name}/{rel}")
                n += 1
    print(f"完成：{out}（{n} 個檔案，{out.stat().st_size / 1e6:.1f} MB）")


if __name__ == "__main__":
    main()
