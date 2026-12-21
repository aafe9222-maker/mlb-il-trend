"""把 outputs/ 的分析結果整理成成果網頁用的資料檔 assets/site_data.js。

用法（在專案資料夾執行，先跑過 run_all.py）：
    python tools/build_site_data.py

成果網頁 guide.html 內嵌同一份資料（本程式會自動同步），數字全部直接來自 outputs/，
網頁只做除法（換算成每隊每天、每隊每季）和線性迴歸，不另外加工。
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"


# 中文隊名（台灣常用譯名），用 API 的隊名縮寫對應
ZH = {"AZ": "響尾蛇", "ATL": "勇士", "BAL": "金鶯", "BOS": "紅襪", "CHC": "小熊", "CWS": "白襪", "CIN": "紅人",
      "CLE": "守護者", "COL": "洛磯", "DET": "老虎", "HOU": "太空人", "KC": "皇家", "LAA": "天使", "LAD": "道奇",
      "MIA": "馬林魚", "MIL": "釀酒人", "MIN": "雙城", "NYM": "大都會", "NYY": "洋基", "ATH": "運動家", "PHI": "費城人",
      "PIT": "海盜", "SD": "教士", "SF": "巨人", "SEA": "水手", "STL": "紅雀", "TB": "光芒", "TEX": "遊騎兵",
      "TOR": "藍鳥", "WSH": "國民"}
LEAGUE = {"American League": "美聯", "National League": "國聯"}
DIVISION = {"East": "東區", "Central": "中區", "West": "西區"}


def team_data(seasons):
    """各隊每季的傷兵數字。需要 data/interim/il_stints.csv（run_all.py 產生）和 data/raw/teams_2026.json。

    teams_2026.json 不存在時，從 MLB Stats API 抓一次（/api/v1/teams?sportId=1&season=2026）並快取。
    傷兵期算在「登錄傷兵的那一隊」；在傷兵名單上被交易的球員，仍算在原來那一隊。
    """
    cache = ROOT / "data" / "raw" / "teams_2026.json"
    if not cache.exists():
        import requests
        r = requests.get("https://statsapi.mlb.com/api/v1/teams", params={"sportId": 1, "season": 2026}, timeout=30)
        r.raise_for_status()
        cache.write_text(r.text, encoding="utf-8")
    teams = json.loads(cache.read_text(encoding="utf-8"))["teams"]
    st = pd.read_csv(ROOT / "data" / "interim" / "il_stints.csv")
    st["grp"] = st["position_group"].map(lambda g: "P" if g == "P" else "nonP")
    st["il60"] = (st["max_list"] == 60).astype(int)

    def agg(df):
        g = df.groupby(["team_id", "season"])
        return pd.DataFrame({"players": g["person_id"].nunique(), "stints": g.size(),
                             "days": g["season_days_on_il"].sum(), "il60": g["il60"].sum()})

    parts = {"all": agg(st), "P": agg(st[st["grp"] == "P"]), "nonP": agg(st[st["grp"] == "nonP"])}
    out = []
    for t in sorted(teams, key=lambda t: (t["league"]["name"], t["division"]["name"], t["name"])):
        tid = t["id"]
        row = {"id": tid, "abbr": t["abbreviation"], "name": t["name"], "zh": ZH[t["abbreviation"]],
               "league": LEAGUE[t["league"]["name"]],
               "division": DIVISION[t["division"]["name"].split()[-1]]}
        for grp, df in parts.items():
            row[grp] = {m: [int(df.loc[(tid, s), m]) if (tid, s) in df.index else 0 for s in seasons]
                        for m in ("players", "stints", "days", "il60")}
        out.append(row)
    # 檢查：各隊加總要等於聯盟總數
    summ = pd.read_csv(OUT / "season_summary.csv", encoding="utf-8-sig").set_index("season")
    for i, s in enumerate(seasons):
        assert sum(t["all"]["days"][i] for t in out) == summ.loc[s, "il_days_all"], s
        assert sum(t["all"]["stints"][i] for t in out) == summ.loc[s, "stints_all"], s
        assert sum(t["all"]["il60"][i] for t in out) == summ.loc[s, "il60_all"], s
    return out


def tactic_data(seasons, parts):
    """戰術分析頁：每隊 × 位置 × 球季的次數與天數、部位次數、第一次登錄的名單天數。

    位置分 P、IF、OF、C、DH（DH 含二刀流 TWP）；部位用 src/analyze.py 同一套關鍵字（探索性）。
    全聯盟數字由網頁把 30 隊加總，下面用 season_summary.csv 檢查加總一致。
    """
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from analyze import label_body
    st = pd.read_csv(ROOT / "data" / "interim" / "il_stints.csv")
    st["g"] = st["position_group"].replace({"TWP": "DH"})
    st["pn"] = st["g"].where(st["g"] == "P", "nonP")
    st["body"] = st["injury_text"].map(label_body)
    st["to60"] = ((st["max_list"] == 60) & (st["first_list"] != 60)).astype(int)
    teams = {}
    for tid, d in st.groupby("team_id"):
        cnt = lambda df: [int((df["season"] == s).sum()) for s in seasons]
        row = {"pos": {g: {"stints": cnt(d[d["g"] == g]),
                           "days": [int(d[(d["g"] == g) & (d["season"] == s)]["season_days_on_il"].sum()) for s in seasons]}
                       for g in ("P", "IF", "OF", "C", "DH")},
               "body": {}, "list": {}}
        for pn in ("P", "nonP"):
            x = d[d["pn"] == pn]
            t = x.groupby(["season", "body"]).size().unstack(fill_value=0).reindex(index=seasons, columns=parts, fill_value=0)
            row["body"][pn] = t.astype(int).values.tolist()
            row["list"][pn] = {str(k): cnt(x[x["first_list"] == k]) for k in (7, 10, 15, 60)}
            row["list"][pn]["to60"] = [int(x[x["season"] == s]["to60"].sum()) for s in seasons]
        teams[int(tid)] = row
    summ = pd.read_csv(OUT / "season_summary.csv", encoding="utf-8-sig").set_index("season")
    for i, s in enumerate(seasons):
        assert sum(t["pos"][g]["stints"][i] for t in teams.values() for g in t["pos"]) == summ.loc[s, "stints_all"], s
        assert sum(t["pos"][g]["days"][i] for t in teams.values() for g in t["pos"]) == summ.loc[s, "il_days_all"], s
        assert sum(sum(t["body"][pn][i]) for t in teams.values() for pn in ("P", "nonP")) == summ.loc[s, "stints_all"], s
    return teams


def rules_data(seasons):
    """制度改變區塊用的資料（都從 data/interim/il_stints.csv 算）。

    lists：每季投手／野手的傷兵期，依「第一次登錄的名單」（7／10／15／60 天）分次數。
    median：每季每次傷兵期在例行賽內待幾天（中位數）。
    short_P：投手在例行賽內待 10–14 天的傷兵期次數，用來估 2022 年改回 15 天的機械效果上限。
    """
    st = pd.read_csv(ROOT / "data" / "interim" / "il_stints.csv")
    st["grp"] = st["position_group"].map(lambda g: "P" if g == "P" else "nonP")
    out = {"lists": {}, "median": {}}
    for g in ("P", "nonP"):
        d = st[st["grp"] == g]
        ct = pd.crosstab(d["season"], d["first_list"]).reindex(index=seasons, fill_value=0)
        out["lists"][g] = {str(k): [int(ct.loc[s, k]) if k in ct.columns else 0 for s in seasons] for k in (7, 10, 15, 60)}
        med = d.groupby("season")["season_days_on_il"].median()
        out["median"][g] = [float(med.get(s, 0)) for s in seasons]
    # 2020–21 拆解：沒寫原因的傷兵期（injury_text 空白）
    nr = st[st["injury_text"].fillna("").str.strip() == ""]
    out["noreason"] = {g: {"days": [int(nr[(nr["grp"] == g) & (nr["season"] == s)]["season_days_on_il"].sum()) for s in seasons],
                           "stints": [int(((nr["grp"] == g) & (nr["season"] == s)).sum()) for s in seasons],
                           "il60": [int(((nr["grp"] == g) & (nr["season"] == s) & (nr["max_list"] == 60)).sum()) for s in seasons]}
                       for g in ("P", "nonP")}
    # guide.html 的「開季日當天及以前」投手登錄（排除 2020 年平均 74.5 次）用這一欄
    meta = json.loads((ROOT / "data" / "raw" / "seasons.json").read_text(encoding="utf-8"))
    opening = st["season"].map(lambda y: meta[str(y)]["regularSeasonStartDate"])
    out["opening_P"] = [int(((st["grp"] == "P") & (st["season"] == s) & (st["start"] <= opening)).sum()) for s in seasons]
    out["opening_date"] = [meta[str(s)]["regularSeasonStartDate"] for s in seasons]
    p = st[(st["grp"] == "P") & st["season_days_on_il"].between(10, 14)]
    out["short_P"] = [int((p["season"] == s).sum()) for s in seasons]
    # 檢查：各名單加總要等於全部傷兵期
    summ = pd.read_csv(OUT / "season_summary.csv", encoding="utf-8-sig").set_index("season")
    for i, s in enumerate(seasons):
        tot = sum(out["lists"][g][k][i] for g in ("P", "nonP") for k in ("7", "10", "15", "60"))
        assert tot == summ.loc[s, "stints_all"], s
    return out


def main():
    summ = pd.read_csv(OUT / "season_summary.csv", encoding="utf-8-sig").set_index("season")
    pos = pd.read_csv(OUT / "season_by_position.csv", encoding="utf-8-sig", header=[0, 1], index_col=0)
    pos = pos.iloc[1:] if not str(pos.index[0]).isdigit() else pos
    pos.index = pos.index.astype(int)
    pos = pos.fillna(0)
    sens = pd.read_csv(OUT / "sensitivity_end_dates.csv", encoding="utf-8-sig").set_index("season")
    month = pd.read_csv(OUT / "month_distribution.csv", encoding="utf-8-sig", index_col=0)
    body = pd.read_csv(OUT / "pitcher_body_part.csv", encoding="utf-8-sig").set_index("season")

    seasons = [int(s) for s in summ.index]
    groups = {"P": "投手", "C": "捕手", "IF": "內野手", "OF": "外野手"}

    def col(metric, g):
        return [int(pos.loc[s, (metric, g)]) if (metric, g) in pos.columns else 0 for s in seasons]

    data = {
        "source": "outputs/season_summary.csv、season_by_position.csv、sensitivity_end_dates.csv、"
                  "month_distribution.csv、pitcher_body_part.csv",
        "teams": 30,
        "seasons": seasons,
        "season_days": [int(summ.loc[s, "season_days"]) for s in seasons],
        "all": {
            "il_days": [int(summ.loc[s, "il_days_all"]) for s in seasons],
            "stints": [int(summ.loc[s, "stints_all"]) for s in seasons],
            "il60": [int(summ.loc[s, "il60_all"]) for s in seasons],
        },
        "groups": {g: {"label": lab, "il_days": col("il_days", g), "stints": col("stints", g),
                       "il60": col("il60_stints", g)} for g, lab in groups.items()},
        "sensitivity": {
            key: {"P": [float(sens.loc[s, f"投手_{name}"]) for s in seasons],
                  "nonP": [float(sens.loc[s, f"野手_{name}"]) for s in seasons]}
            for key, name in [("main", "主分析"), ("A", "情境A_拿掉無法驗證"), ("B", "情境B_拿掉所有推定")]
        },
        "month": {"labels": list(month.index), "P": month["P"].tolist(), "nonP": month["非投手"].tolist()},
        "body": {c: [int(body.loc[s, c]) for s in seasons] for c in body.columns},
    }
    # 每季 12 個月 × 6 種位置（P、IF、OF、C、DH、TWP）的傷兵人日，guide.html「看解答」直接用
    md = pd.read_csv(OUT / "month_days.csv", encoding="utf-8-sig").set_index(["season", "month"])
    data["month_days"] = {str(s): [[int(md.loc[(s, m), c]) if (s, m) in md.index else 0
                                    for c in ["P", "IF", "OF", "C", "DH", "TWP"]] for m in range(1, 13)] for s in seasons}
    data["source"] += "、month_days.csv"
    # 各位置 × 受傷部位 × 球季（次數、季內傷兵人日），guide.html「部位趨勢」用；部位是公告用字的關鍵字分類（探索性）
    bp = pd.read_csv(OUT / "body_part_by_position.csv", encoding="utf-8-sig")
    bp["g"] = bp["position_group"].where(bp["position_group"] == "P", "nonP")
    order = bp[bp["g"] == "P"].groupby("body")["stints"].sum().sort_values(ascending=False).index.tolist()
    order = [b for b in order if b not in ("其他", "未註明")] + ["其他", "未註明"]
    def grid(df, k):
        t = df.groupby(["season", "body"])[k].sum().unstack(fill_value=0).reindex(index=seasons, columns=order, fill_value=0)
        return t.astype(int).values.tolist()
    data["body_pos"] = {"parts": order, **{g: {k: grid(bp[sel], k) for k in ("stints", "il_days")} for g, sel in
                        [("P", bp["g"] == "P"), ("nonP", bp["g"] == "nonP"), ("C", bp["position_group"] == "C"),
                         ("IF", bp["position_group"] == "IF"), ("OF", bp["position_group"] == "OF")]}}
    assert sum(map(sum, data["body_pos"]["P"]["stints"])) + sum(map(sum, data["body_pos"]["nonP"]["stints"])) == int(summ["stints_all"].sum())
    data["source"] += "、body_part_by_position.csv"
    data["team_list"] = team_data(seasons)
    data["rules"] = rules_data(seasons)
    data["tactic"] = tactic_data(seasons, order)
    out = ROOT / "assets" / "site_data.js"
    out.parent.mkdir(exist_ok=True)
    out.write_text("// 由 tools/build_site_data.py 產生，請不要手動修改\nwindow.SITE_DATA = "
                   + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"寫出 {out.relative_to(ROOT)}")
    sync_guide(data)


def sync_guide(data):
    """把同一份資料寫進 guide.html 內嵌的 window.SITE_DATA（成果網頁不載入外部檔）。"""
    html = ROOT / "guide.html"
    s = html.read_bytes().decode("utf-8")  # 用 bytes 讀寫，保留原本的換行字元
    key = "window.SITE_DATA = "
    assert s.count(key) == 1, "guide.html 找不到唯一的 window.SITE_DATA"
    start = s.index(key) + len(key)
    _, end = json.JSONDecoder().raw_decode(s, start)
    html.write_bytes((s[:start] + json.dumps(data, ensure_ascii=False) + s[end:]).encode("utf-8"))
    print("guide.html 內嵌資料已同步")


if __name__ == "__main__":
    main()
