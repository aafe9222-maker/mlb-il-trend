"""擷取球員例行賽出賽紀錄（game log），用來校正推定的傷兵期結束日（見 refine_stints.py）。

要抓哪些球員-球季：
  A. 需要校正的：結束方式不是 activated 的傷兵期（inferred／implied／open），取開始那一年
  B. 驗證用：從有明確啟用紀錄的傷兵期中，以固定種子抽 400 個球員-球季，
     用來量「啟用日 → 復出後第一場比賽」通常差幾天
端點：/api/v1/people/{id}/stats?stats=gameLog&season=YYYY&group=hitting,pitching&gameType=R&sportId=1
四件必做事沿用 fetch.py：節流 1 秒、重試、快取（data/raw/gamelogs/{球員}_{年}.json）、紀錄（logs/fetch.log）
輸出 data/interim/gamelog_targets.csv（清單與用途）、data/gamelog_manifest.csv（雜湊）
"""
import csv
import hashlib
import json

import pandas as pd

from config import API_BASE, INTERIM_DIR, RANDOM_SEED, RAW_DIR, ROOT, SEASONS
from fetch import get_json, log

GL_DIR = RAW_DIR / "gamelogs"
GL_DIR.mkdir(parents=True, exist_ok=True)
N_VALIDATION = 400


def targets():
    st = pd.read_csv(INTERIM_DIR / "il_stints_raw.csv")
    st["year"] = st["start"].str[:4].astype(int)
    st = st[st["year"].isin(SEASONS)]
    need = st[st["end_reason"] != "activated"][["person_id", "year"]].drop_duplicates()
    need["purpose"] = "refine"
    pool = st[st["end_reason"] == "activated"][["person_id", "year"]].drop_duplicates()
    pool = pool.merge(need[["person_id", "year"]], how="left", indicator=True)
    pool = pool[pool["_merge"] == "left_only"].drop(columns="_merge")
    val = pool.sample(min(N_VALIDATION, len(pool)), random_state=RANDOM_SEED).assign(purpose="validate")
    t = pd.concat([need, val], ignore_index=True)
    t["person_id"] = t["person_id"].astype(int)
    t.to_csv(INTERIM_DIR / "gamelog_targets.csv", index=False)
    return t


def main():
    t = targets()
    todo = [r for r in t.itertuples(index=False) if not (GL_DIR / f"{r.person_id}_{r.year}.json").exists()]
    print(f"出賽紀錄目標 {len(t):,} 個球員-球季（校正 {(t.purpose == 'refine').sum():,}、驗證 {(t.purpose == 'validate').sum():,}）；"
          f"需下載 {len(todo):,} 個，約 {len(todo) / 60:.0f} 分鐘")
    for i, r in enumerate(todo, 1):
        data = get_json(f"{API_BASE}/people/{r.person_id}/stats",
                        {"stats": "gameLog", "season": r.year, "group": "hitting,pitching",
                         "gameType": "R", "sportId": 1})
        dates = sorted({s.get("date") for g in data.get("stats", []) for s in g.get("splits", []) if s.get("date")})
        (GL_DIR / f"{r.person_id}_{r.year}.json").write_text(
            json.dumps({"person_id": r.person_id, "season": r.year, "game_dates": dates}), encoding="utf-8")
        if i % 100 == 0:
            print(f"  {i:,}/{len(todo):,}", flush=True)
            log.info("gamelogs progress %d/%d", i, len(todo))
    rows = []
    for p in sorted(GL_DIR.glob("*.json")):
        b = p.read_bytes()
        rows.append({"file": p.name, "sha256": hashlib.sha256(b).hexdigest(),
                     "games": len(json.loads(b)["game_dates"])})
    with open(ROOT / "data" / "gamelog_manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["file", "sha256", "games"])
        w.writeheader()
        w.writerows(rows)
    print(f"gamelog_manifest.csv：{len(rows):,} 個檔")


if __name__ == "__main__":
    main()
