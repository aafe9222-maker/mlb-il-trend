"""擷取 MLB Stats API 的球員異動（transactions）與球季日期。

四件必做事：
  1. 節流：每次請求間隔 THROTTLE_SECONDS 秒
  2. 重試：失敗時指數退避重試 MAX_RETRIES 次
  3. 快取：每個月一個 JSON 檔，存在就不重抓（--refresh 強制重抓）
  4. 紀錄：logs/fetch.log 記下每次請求的網址、狀態碼、筆數、耗時
另產生 data/raw_manifest.csv（每個原始檔的 SHA-256 與筆數），供重現者比對。
"""
import argparse
import calendar
import csv
import hashlib
import json
import logging
import time
from datetime import date

import requests

from config import (API_BASE, FETCH_END, LOG_DIR, MAX_RETRIES, RAW_DIR, ROOT, SEASONS,
                    SPORT_ID, THROTTLE_SECONDS, TIMEOUT, USER_AGENT)

logging.basicConfig(
    filename=LOG_DIR / "fetch.log", level=logging.INFO, encoding="utf-8",
    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("fetch")

_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT
_last_call = 0.0


def get_json(url, params):
    """節流 + 重試的 GET。"""
    global _last_call
    for attempt in range(1, MAX_RETRIES + 1):
        wait = THROTTLE_SECONDS - (time.time() - _last_call)
        if wait > 0:
            time.sleep(wait)
        t0 = time.time()
        _last_call = t0
        try:
            r = _session.get(url, params=params, timeout=TIMEOUT)
            log.info("GET %s %s -> %s (%.2fs)", url, params, r.status_code, time.time() - t0)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"retryable status {r.status_code}")
            r.raise_for_status()
        except (requests.RequestException, ValueError) as e:
            backoff = 2 ** attempt
            log.warning("attempt %d failed: %s; sleep %ds", attempt, e, backoff)
            if attempt == MAX_RETRIES:
                raise
            time.sleep(backoff)


def fetch_season_meta(refresh=False):
    path = RAW_DIR / "seasons.json"
    if path.exists() and not refresh:
        return
    out = {}
    for y in SEASONS:
        s = get_json(f"{API_BASE}/seasons/{y}", {"sportId": SPORT_ID})["seasons"][0]
        out[str(y)] = s
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def fetch_transactions(refresh=False):
    cutoff = date.fromisoformat(FETCH_END)
    n_new = 0
    for y in SEASONS:
        for m in range(1, 13):
            start = date(y, m, 1)
            if start > cutoff:
                continue
            end = min(date(y, m, calendar.monthrange(y, m)[1]), cutoff)
            path = RAW_DIR / f"transactions_{y}_{m:02d}.json"
            if path.exists() and not refresh:
                continue
            data = get_json(f"{API_BASE}/transactions",
                            {"sportId": SPORT_ID, "startDate": start.isoformat(),
                             "endDate": end.isoformat()})
            tx = data.get("transactions", [])
            path.write_text(json.dumps(tx, ensure_ascii=False), encoding="utf-8")
            log.info("saved %s (%d records)", path.name, len(tx))
            print(f"  {path.name}: {len(tx)} 筆")
            n_new += 1
    print(f"新下載 {n_new} 個月份檔（其餘使用快取）")


def write_manifest():
    rows = []
    for p in sorted(RAW_DIR.glob("*.json")):
        b = p.read_bytes()
        data = json.loads(b)
        n = len(data) if isinstance(data, list) else len(data.keys())
        # content_sha256：把紀錄排序後再算雜湊。API 每次回傳的順序可能不同（實測 2020-09 就發生過），
        # 內容相同時位元組雜湊會不同，但 content_sha256 會相同
        records = data if isinstance(data, list) else [data]
        items = sorted(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in records)
        rows.append({"file": p.name, "sha256": hashlib.sha256(b).hexdigest(),
                     "content_sha256": hashlib.sha256("\n".join(items).encode("utf-8")).hexdigest(),
                     "bytes": len(b), "records": n})
    with open(ROOT / "data" / "raw_manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["file", "sha256", "content_sha256", "bytes", "records"])
        w.writeheader()
        w.writerows(rows)
    print(f"raw_manifest.csv：{len(rows)} 個檔、共 {sum(r['records'] for r in rows if r['file'] != 'seasons.json'):,} 筆異動")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="忽略快取，全部重抓")
    a = ap.parse_args()
    fetch_season_meta(a.refresh)
    fetch_transactions(a.refresh)
    write_manifest()
