"""分類器 A（規則式）：從異動說明文字辨識 MLB 傷兵名單事件。

步驟
  1. 讀取所有月份快取，依 id 去重（同一筆異動會出現在多個月份檔）
  2. 再依（球員、生效日、說明文字）去重：API 偶有內容完全相同但 id 不同的重複紀錄
  3. 只保留說明中含「N-day injured/disabled list」字樣者
     （不能只搜尋 "DL"：有一位球員叫 DL Hall，會被誤判）
  4. 以動詞判斷事件：placed→PLACE；activated/reinstated→ACTIVATE；transferred→TRANSFER
  5. 從球員名字前面的守備位置縮寫取得位置，歸為 P/C/IF/OF/DH/TWP
輸出 data/interim/il_events_a.csv
"""
import json
import re
import unicodedata

import pandas as pd

from config import INTERIM_DIR, RAW_DIR

LIST_RE = r"(\d+)[- ]day (?:injured|disabled) list"
POS_GROUP = {
    "RHP": "P", "LHP": "P", "SHP": "P", "P": "P",
    "C": "C",
    "1B": "IF", "2B": "IF", "3B": "IF", "SS": "IF", "IF": "IF",
    "LF": "OF", "CF": "OF", "RF": "OF", "OF": "OF",
    "DH": "DH", "TWP": "TWP",
}
VERB_RE = re.compile(
    r"\b(placed|activated|reinstated|transferred)\s+(?P<pos>[A-Z0-9]{1,3})\s+(?P<name>.+?)\s+"
    r"(?:on|from|to)\s+the\s+\d+[- ]day", re.I)


def load_raw():
    # 同一個 id 會出現好幾份（同一個月份檔內、或跨月份檔），有些份沒有 person 物件。
    # API 每次回傳的順序不同，所以不能只留「第一份」：曾因此讓一筆「activated」變成沒有球員，
    # 傷兵期少了結束紀錄（2026-12 全新環境重跑時發現，見 docs/04 第 ⑥ 節）。
    # 規則：優先保留有 person 物件的那一份；都有或都沒有時，留內容排序最前的一份，結果與順序無關。
    best = {}
    for p in sorted(RAW_DIR.glob("transactions_*.json")):
        for t in json.loads(p.read_text(encoding="utf-8")):
            key = (t.get("person") is None, json.dumps(t, sort_keys=True, ensure_ascii=False))
            if t["id"] not in best or key < best[t["id"]][0]:
                best[t["id"]] = (key, t)
    rows = []
    for tx_id in sorted(best):
        t = best[tx_id][1]
        rows.append({
                "tx_id": t["id"],
                "person_id": (t.get("person") or {}).get("id"),
                "person_name": (t.get("person") or {}).get("fullName"),
                "name_slug": (t.get("person") or {}).get("nameSlug"),
                "team_id": (t.get("toTeam") or {}).get("id"),
                "team_name": (t.get("toTeam") or {}).get("name"),
                "date": t.get("date"),
                "effective_date": t.get("effectiveDate") or t.get("date"),
                "type_code": t.get("typeCode"),
                "description": (t.get("description") or "").strip(),
            })
    return pd.DataFrame(rows)


def classify(desc):
    lists = [int(x) for x in re.findall(LIST_RE, desc, re.I)]
    if not lists:
        return None
    m = VERB_RE.search(desc)
    verb = m.group(1).lower() if m else None
    pos = m.group("pos").upper() if m else None
    if verb == "placed":
        ev, frm, to = "PLACE", None, lists[0]
    elif verb in ("activated", "reinstated"):
        ev, frm, to = "ACTIVATE", lists[0], None
    elif verb == "transferred" and len(lists) >= 2:
        ev, frm, to = "TRANSFER", lists[0], lists[1]
    elif re.search(r"\bplaced on the \d+[- ]day", desc, re.I):
        # 例：「recalled RHP X from ... Placed on the 60-day injured list.」
        ev, frm, to = "PLACE", None, lists[0]
        pm = re.search(r"\b(" + "|".join(POS_GROUP) + r")\b\s+[A-Z]", desc)
        pos = pm.group(1) if pm else None
    else:
        ev, frm, to = "UNCLASSIFIED", None, None
    # 傷病說明：placed/transferred 句子之後的文字
    injury = ""
    tail = re.split(LIST_RE, desc, flags=re.I)
    if len(tail) > 1:
        injury = re.sub(r"^\s*(retroactive to [A-Za-z]+ \d+, \d{4})?\s*\.?\s*", "", tail[-1]).strip(" .")
    retro = re.search(r"retroactive to ([A-Za-z]+ \d+, \d{4})", desc)
    return {"event": ev, "from_list": frm, "to_list": to, "position_raw": pos,
            "position_group": POS_GROUP.get(pos, "UNKNOWN") if pos else "UNKNOWN",
            "injury_text": injury, "retroactive": bool(retro),
            "name_in_text": m.group("name").strip() if m else None}


def norm_name(s):
    """去掉重音與大小寫差異：Jarlín García 與 Jarlin Garcia 視為同一個名字。"""
    if not isinstance(s, str):
        return None
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).lower().replace(".", "").strip()


def resolve_missing_person(df, raw):
    """實體解析：有些紀錄（多在 2020–2021）沒有 person 物件，只有說明文字。
    用文字中的球員名字，對照「其他紀錄裡 名字→person_id」的對照表補回；
    同名對到多個 id 的不補（避免張冠李戴），全部記錄在 data/interim/person_resolution.csv。"""
    known = raw.dropna(subset=["person_id"]).copy()
    known["key"] = known["person_name"].map(norm_name)
    name_map = known.groupby("key")["person_id"].agg(lambda s: sorted(set(s)))
    meta = known.drop_duplicates("person_id").set_index("person_id")[["name_slug"]]
    miss = df["person_id"].isna()
    log = []
    for i in df.index[miss]:
        name = df.at[i, "name_in_text"]
        ids = name_map.get(norm_name(name), []) if isinstance(name, str) else []
        status = "resolved" if len(ids) == 1 else ("ambiguous" if ids else "not_found")
        if status == "resolved":
            df.at[i, "person_id"] = ids[0]
            df.at[i, "person_name"] = name
            df.at[i, "name_slug"] = meta.at[ids[0], "name_slug"]
        log.append({"tx_id": df.at[i, "tx_id"], "name_in_text": name, "status": status,
                    "candidate_ids": ";".join(str(int(x)) for x in ids)})
    pd.DataFrame(log).to_csv(INTERIM_DIR / "person_resolution.csv", index=False, encoding="utf-8")
    if log:
        lg = pd.DataFrame(log)
        print(f"缺 person 的事件 {len(lg)} 筆：", lg["status"].value_counts().to_dict())
    df["person_id"] = df["person_id"].astype("Int64")
    return df


def main():
    raw = load_raw()
    n_raw = len(raw)
    # 內容相同、id 不同的重複紀錄：依 tx_id 排序後保留最小的 id，結果與 API 回傳順序無關
    raw = raw.sort_values("tx_id").drop_duplicates(["person_id", "effective_date", "description"])
    n_dedup = len(raw)
    raw.to_csv(INTERIM_DIR / "transactions_dedup.csv", index=False, encoding="utf-8")
    out = []
    for r in raw.itertuples(index=False):
        # 明星賽隊伍（American/National League All-Stars）的名冊紀錄不是球隊傷兵異動
        # （此規則是與分類器 B 比對後才補上的，見 docs/04_查證紀錄.md）
        if isinstance(r.team_name, str) and "All-Stars" in r.team_name:
            continue
        c = classify(r.description)
        if c:
            out.append({**r._asdict(), **c})
    df = pd.DataFrame(out)
    df = resolve_missing_person(df, raw)
    df["from_list"] = df["from_list"].astype("Int64")
    df["to_list"] = df["to_list"].astype("Int64")
    df = df.sort_values(["effective_date", "tx_id"]).reset_index(drop=True)
    df.to_csv(INTERIM_DIR / "il_events_a.csv", index=False, encoding="utf-8")
    print(f"去重後異動 {n_dedup:,} 筆（依 id 去重 {n_raw:,} 筆，內容重複移除 {n_raw - n_dedup:,} 筆）")
    print(f"傷兵名單事件 {len(df):,} 筆：", df["event"].value_counts().to_dict())
    unk = df[df["position_group"] == "UNKNOWN"]
    print(f"位置無法辨識 {len(unk)} 筆", unk["description"].head(5).tolist())


if __name__ == "__main__":
    main()
