"""自動檢查（四步查證中可以自動化的部分：數量／極端值／缺漏；抽樣核對由人工做）。

用法
  python src/checks.py          完整檢查，寫出 outputs/checks_report.md；有「硬性」錯誤時以代碼 1 結束
  python src/checks.py --hook   給 Claude Code Hook 用：資料還沒產生就安靜跳過，否則只印一行摘要
"""
import json
import sys

import pandas as pd

from config import INTERIM_DIR, N_TEAMS, OUT_DIR, ROOT


def run(hook=False):
    need = [INTERIM_DIR / "il_events_a.csv", INTERIM_DIR / "il_stints.csv", INTERIM_DIR / "il_stints_refined.csv"]
    if not all(p.exists() for p in need):
        if hook:
            return 0
        print("尚未產生中間資料，請先執行 python run_all.py")
        return 1
    ev = pd.read_csv(need[0])
    ss = pd.read_csv(need[1])
    st = pd.read_csv(need[2])
    seasons = json.loads((ROOT / "data" / "raw" / "seasons.json").read_text(encoding="utf-8"))
    slen = {int(y): (pd.Timestamp(s["regularSeasonEndDate"]) - pd.Timestamp(s["regularSeasonStartDate"])).days + 1
            for y, s in seasons.items()}

    hard, soft = [], []
    # 1. 數量
    manifest = pd.read_csv(ROOT / "data" / "raw_manifest.csv")
    n_months = (manifest["file"].str.startswith("transactions_")).sum()
    if n_months != 131:  # 2016-01 … 2026-11（截止日 FETCH_END）共 131 個月
        hard.append(f"原始月份檔應為 131 個，實際 {n_months}")
    ref_path = ROOT / "data" / "raw_manifest_reference.csv"   # 作者當初下載時的雜湊值
    if ref_path.exists():
        ref = pd.read_csv(ref_path).set_index("file")
        cur = manifest.set_index("file")
        col = "content_sha256" if "content_sha256" in ref.columns and "content_sha256" in cur.columns else "sha256"
        changed = [f for f in ref.index if f not in cur.index or cur.at[f, col] != ref.at[f, col]]
        reordered = [f for f in ref.index if f in cur.index and f not in changed and cur.at[f, "sha256"] != ref.at[f, "sha256"]]
        if changed:
            soft.append(f"有 {len(changed)} 個原始檔的內容與作者版本不同（MLB 可能事後修改了紀錄）："
                        + "、".join(changed[:12]) + "；關鍵數字可能略有差異")
        else:
            soft.append("所有原始檔內容與作者版本一致（content_sha256）"
                        + (f"；其中 {len(reordered)} 個檔只有紀錄順序不同" if reordered else ""))
    tg_path = INTERIM_DIR / "gamelog_targets.csv"
    if tg_path.exists():
        tg = pd.read_csv(tg_path)
        missing = [f"{r.person_id}_{r.year}" for r in tg.itertuples()
                   if not (ROOT / "data" / "raw" / "gamelogs" / f"{r.person_id}_{r.year}.json").exists()]
        if missing:
            hard.append(f"出賽紀錄缺 {len(missing)} 個球員-球季（例如 {missing[:3]}），請重跑 fetch_gamelogs.py")
    if ev["tx_id"].duplicated().any():
        hard.append(f"傷兵事件 tx_id 重複 {ev['tx_id'].duplicated().sum()} 筆")
    per_season = ss[ss["is_first_season"]].groupby("season").size()
    for y, n in per_season.items():
        per_team_100d = n / N_TEAMS / slen[y] * 100
        if not 1 <= per_team_100d <= 30:
            soft.append(f"{y} 季每隊每 100 日新傷兵期 {per_team_100d:.1f}，超出合理範圍 1–30")
    # 2. 極端值
    over = ss[ss["season_days_on_il"] > ss["season"].map(slen)]
    if len(over):
        hard.append(f"季內傷兵日數大於該季天數：{len(over)} 筆")
    neg = st[st["duration_days"] < 0]
    if len(neg):
        hard.append(f"傷兵期長度為負：{len(neg)} 筆")
    long_ = st[st["duration_days"] > 400]
    soft.append(f"傷兵期超過 400 天：{len(long_)} 筆（多為長期手術復健，或結束日是推定的；季內天數已截斷）")
    zero = st[st["duration_days"] == 0]
    soft.append(f"傷兵期 0 天（同日登錄又啟用）：{len(zero)} 筆")
    # 3. 缺漏
    unk = (ev["position_group"] == "UNKNOWN").sum()
    if unk:
        soft.append(f"位置無法辨識 {unk} 筆")
    no_person = ev["person_id"].isna().sum()
    if no_person > 10:
        hard.append(f"事件缺 person_id {no_person} 筆（無法串成傷兵期），超過容許上限 10")
    elif no_person:
        soft.append(f"事件缺 person_id {no_person} 筆：同名球員無法判斷是誰，未納入傷兵期"
                    "（見 data/interim/person_resolution.csv）")
    no_injury = (st["injury_text"].fillna("").str.strip() == "").mean()
    soft.append(f"傷兵期未註明傷病部位比例 {no_injury:.1%}")
    er = st["end_method"].value_counts(normalize=True)
    soft.append("傷兵期結束日來源（校正後）：" + "、".join(f"{k} {v:.1%}" for k, v in er.items()))

    summary = f"[checks] 事件 {len(ev):,}｜傷兵期 {len(st):,}｜硬性錯誤 {len(hard)}｜提醒 {len(soft)}"
    if hook:
        print(summary)
        return 1 if hard else 0
    lines = ["# 自動檢查報告", "", summary, "", "## 硬性錯誤（必須為 0）", ""]
    lines += [f"- ❌ {h}" for h in hard] or ["- 無"]
    lines += ["", "## 提醒（需人工判斷）", ""] + [f"- {s}" for s in soft]
    lines += ["", "## 各季新傷兵期數", "", per_season.rename("stints").to_frame().to_markdown()]
    lines += ["", "## 最長的 5 個傷兵期（請人工確認）", "",
              st.nlargest(5, "duration_days")[["person_name", "team_name", "start", "end", "end_method",
                                                "duration_days", "injury_text"]].to_markdown(index=False)]
    (OUT_DIR / "checks_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:12]))
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(run(hook="--hook" in sys.argv))
