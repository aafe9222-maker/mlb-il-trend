"""專案設定：所有路徑、年份範圍、擷取參數集中在這裡。改年份只要改 SEASONS。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"            # 原始 API 回應快取（不進版本控制）
INTERIM_DIR = ROOT / "data" / "interim"    # 中間產物（可重新產生）
SAMPLE_DIR = ROOT / "data" / "sample"
OUT_DIR = ROOT / "outputs"
LOG_DIR = ROOT / "logs"

# 近十年完整球季 + 2016（10 天傷兵名單制度上路前的對照季）
SEASONS = list(range(2016, 2027))

API_BASE = "https://statsapi.mlb.com/api/v1"
SPORT_ID = 1                 # 1 = MLB
N_TEAMS = 30
THROTTLE_SECONDS = 1.0       # 每次請求之間至少間隔 1 秒
MAX_RETRIES = 4
TIMEOUT = 30
USER_AGENT = "course-research-script/1.0 (academic, non-commercial)"

RANDOM_SEED = 42

# 擷取截止日：固定下來，重跑時才會抓到同一個區間
FETCH_END = "2026-11-27"

for d in (RAW_DIR, INTERIM_DIR, SAMPLE_DIR, OUT_DIR, LOG_DIR):
    d.mkdir(parents=True, exist_ok=True)
