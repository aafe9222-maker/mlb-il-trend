"""把 outputs/ 的分析結果整理成成果網頁用的資料檔 assets/site_data.js。

用法（在專案資料夾執行，先跑過 run_all.py）：
    python tools/build_site_data.py

網頁（index.html）上可以調整的圖表都讀這個檔案，數字全部直接來自 outputs/，
網頁只做除法（換算成每隊每天、每 100 天）和線性迴歸，不另外加工。
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"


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
    out = ROOT / "assets" / "site_data.js"
    out.parent.mkdir(exist_ok=True)
    out.write_text("// 由 tools/build_site_data.py 產生，請不要手動修改\nwindow.SITE_DATA = "
                   + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"寫出 {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
