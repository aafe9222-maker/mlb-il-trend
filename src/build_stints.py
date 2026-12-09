"""把傷兵名單「事件」串成「傷兵期（stint）」。

一個 stint = 一次進入傷兵名單，到被啟用（activated）為止。
規則（每一條都會影響數字，所以全部寫出來）：
  R1 依球員、生效日（effective_date，已反映 retroactive 回溯日）、tx_id 排序
  R2 沒有未結束的 stint 時遇到 PLACE → 開一個新 stint
  R3 已有未結束 stint 時遇到 TRANSFER，或遇到 PLACE 且名單天數比目前長
     （例如 2021 年常寫成「placed on the 60-day」而非「transferred」）→ 視為升級，不算新 stint
  R4 已有未結束 stint 時遇到 PLACE 且名單天數相同或更短：
       - 與上一筆 PLACE 相隔 ≤ 3 天 → 視為重複紀錄，忽略
       - 否則 → 推定漏了啟用紀錄：舊 stint 在新 PLACE 當天結束（標記 end_reason=implied），再開新 stint
  R5 ACTIVATE → 結束目前 stint；若沒有未結束的 stint → 記為「孤兒啟用」，不產生 stint
  R6 一直沒有結束紀錄 → 不設結束日（end_reason=open），季內天數算到該季例行賽最後一天
  R7 很多啟用紀錄只寫「activated 3B X.」而沒寫是從哪個名單，或球員直接被釋出、下放。
     所以 stint 還沒結束時，若遇到該球員之後（不同天）的其他名冊異動（RETURN 事件：
     activated／roster status changed／optioned／recalled／selected／designated／released／
     elected free agency／retired／placed on 其他名單……），就在那天結束，end_reason=inferred。
     不會結束 stint 的異動：復健指派（rehab assignment）、交易、被讓渡、簽約、背號變更。
  R7b R7 結束之後、同一年內又出現明確的「從傷兵名單啟用」或「轉名單」紀錄 → R7 結束得太早，
     重新打開那個 stint，改用明確紀錄（人工抽樣核對 Matthew Boyd 2022 時發現，見 docs/04）。
球季歸屬：stint 開始那一年的例行賽（見 R8）；與該季例行賽區間 [開幕日, 最後一天] 沒有重疊者
  （例如季後賽期間才登錄）不計入；季內天數 = 與該季例行賽重疊的天數。
輸出 data/interim/il_stints.csv
"""
import json
from datetime import date, timedelta

import pandas as pd

from config import INTERIM_DIR, RAW_DIR, SEASONS

DUP_WINDOW_DAYS = 3
IL_TEXT = r"\d+[- ]day (?:injured|disabled) list"
NOT_RETURN = (r"rehab assignment|\btraded\b|claimed|assigned to|\bsigned\b|invited|"
              r"number change|changed (?:his )?(?:uniform )?number")
EVENT_ORDER = {"PLACE": 0, "TRANSFER": 1, "ACTIVATE": 2, "RETURN": 3}


def return_events(il_events):
    """從所有異動中挑出 RETURN 事件（見 R7）。只看有傷兵紀錄的球員。"""
    tx = pd.read_csv(INTERIM_DIR / "transactions_dedup.csv")
    tx = tx[tx["person_id"].isin(il_events["person_id"].unique())]
    tx = tx[~tx["description"].str.contains(IL_TEXT, case=False, regex=True)]
    tx = tx[~tx["description"].str.contains(NOT_RETURN, case=False, regex=True)]
    tx = tx[~tx["tx_id"].isin(il_events["tx_id"])]
    return tx.assign(event="RETURN")[["tx_id", "person_id", "effective_date", "event", "description"]]


def season_windows():
    meta = json.loads((RAW_DIR / "seasons.json").read_text(encoding="utf-8"))
    return {int(y): (date.fromisoformat(s["regularSeasonStartDate"]),
                     date.fromisoformat(s["regularSeasonEndDate"]))
            for y, s in meta.items()}


def build(events):
    stints, orphans, ignored = [], [], []
    events = events.assign(_ord=events["event"].map(EVENT_ORDER))
    events = events.sort_values(["person_id", "effective_date", "_ord", "tx_id"])
    for pid, g in events.groupby("person_id", sort=False):
        cur = None
        last_inferred = None  # 最近一個以 R7 推定結束的 stint（供 R7b 重新打開）
        for e in g.itertuples(index=False):
            d = date.fromisoformat(e.effective_date)
            if e.event == "RETURN":
                if cur is not None and d > cur["start"]:
                    cur.update(end=d, end_reason="inferred", end_tx_id=e.tx_id)
                    stints.append(cur)
                    last_inferred = cur
                    cur = None
                continue
            # R7b 推定結束之後、同一年內又出現「從傷兵名單啟用」或「轉名單」：代表球員其實還在名單上，
            #     R7 結束得太早（例：在傷兵名單上被交易，交易當天的「reassigned to the minor leagues」
            #     被當成離開名單）。把那個 stint 重新打開，交給這筆明確紀錄處理。
            if (e.event in ("ACTIVATE", "TRANSFER") and cur is None and last_inferred is not None
                    and d.year == last_inferred["start"].year and d > last_inferred["end"]):
                stints.remove(last_inferred)
                cur = last_inferred
                cur.update(end=None, end_reason=None, end_tx_id=None, reopened=True)
                last_inferred = None
            if e.event == "PLACE":
                last_inferred = None
                if cur is None:
                    cur = new_stint(e, d)
                elif e.to_list > cur["max_list"]:
                    cur["max_list"] = int(e.to_list)
                    cur["n_upgrades"] += 1
                elif (d - cur["last_place"]).days <= DUP_WINDOW_DAYS:
                    ignored.append(e.tx_id)
                else:
                    cur.update(end=d, end_reason="implied", end_tx_id=None)
                    stints.append(cur)
                    cur = new_stint(e, d)
            elif e.event == "TRANSFER":
                if cur is None:  # 轉名單但前面沒有 PLACE（例如資料起點之前就受傷）
                    cur = new_stint(e, d)
                    cur["start_reason"] = "transfer_without_place"
                cur["max_list"] = max(cur["max_list"], int(e.to_list))
                cur["n_upgrades"] += 1
            elif e.event == "ACTIVATE":
                if cur is None:
                    orphans.append(e.tx_id)
                else:
                    cur.update(end=d, end_reason="activated", end_tx_id=e.tx_id)
                    stints.append(cur)
                    cur = None
        if cur is not None:
            cur.update(end=None, end_reason="open", end_tx_id=None)
            stints.append(cur)
    return pd.DataFrame(stints), orphans, ignored


def new_stint(e, d):
    lst = int(e.to_list)
    return {"start_tx_id": e.tx_id, "person_id": e.person_id, "person_name": e.person_name,
            "name_slug": e.name_slug, "team_id": e.team_id, "team_name": e.team_name,
            "position_raw": e.position_raw, "position_group": e.position_group,
            "start": d, "first_list": lst, "max_list": lst, "n_upgrades": 0,
            "injury_text": e.injury_text if isinstance(e.injury_text, str) else "",
            "retroactive": e.retroactive, "start_reason": "place", "last_place": d, "reopened": False}


def assign_seasons(st, windows):
    """一個 stint 可能跨季（例如 60 天名單從九月待到隔年四月），逐季展開。"""
    rows = []
    for s in st.itertuples(index=False):
        if s.end is not None:
            end_excl = s.end
        elif s.start.year in windows:  # 沒有結束紀錄：只算到開始那一年的例行賽最後一天
            end_excl = windows[s.start.year][1] + timedelta(days=1)
        else:
            continue
        # R8 只算開始那一年的例行賽：MLB 在世界大賽後會把傷兵名單上的球員全部移回 40 人名冊，
        #    傷兵期不會跨過休賽季。若推定的結束日落在隔年以後（例如 2013 年登錄、2018 年才有下一筆異動），
        #    多半是中間漏了紀錄，不能把中間幾季都算成在傷兵名單上。
        y = s.start.year
        if y not in windows:
            continue
        a, b = windows[y]
        days = (min(end_excl, b + timedelta(days=1)) - max(s.start, a)).days
        if days > 0:
            rows.append({**s._asdict(), "season": y, "season_days_on_il": days,
                         "is_first_season": True,
                         "crosses_offseason": end_excl > date(y + 1, 1, 1)})
    return pd.DataFrame(rows)


def main():
    ev = pd.read_csv(INTERIM_DIR / "il_events_a.csv", dtype={"injury_text": str})
    st, orphans, ignored = build(pd.concat([ev, return_events(ev)], ignore_index=True))
    st["duration_days"] = [(e - s).days if e is not None else None for s, e in zip(st["start"], st["end"])]
    st = st.drop(columns=["last_place"])
    windows = {y: w for y, w in season_windows().items() if y in SEASONS}
    ss = assign_seasons(st, windows)
    st.to_csv(INTERIM_DIR / "il_stints_raw.csv", index=False, encoding="utf-8")
    # 未校正版本；refine_stints.py 會用出賽紀錄校正結束日，另寫出最終的 il_stints.csv
    ss.to_csv(INTERIM_DIR / "il_stints_unrefined.csv", index=False, encoding="utf-8")
    print(f"stint 共 {len(st):,} 個；結束方式：{st['end_reason'].value_counts().to_dict()}")
    print(f"孤兒啟用 {len(orphans)} 筆、重複 PLACE 忽略 {len(ignored)} 筆")
    print(f"計入球季的 stint {len(ss):,} 個；結束日落在隔年以後（已截斷）{int(ss["crosses_offseason"].sum())} 個")
    pd.Series(orphans, name="tx_id").to_csv(INTERIM_DIR / "orphan_activations.csv", index=False)
    pd.Series(ignored, name="tx_id").to_csv(INTERIM_DIR / "ignored_duplicate_places.csv", index=False)


if __name__ == "__main__":
    main()
