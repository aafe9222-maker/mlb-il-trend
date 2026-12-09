"""敏感度分析：結束日不確定的傷兵期拿掉後，主要結論還在不在？

背景：校正後仍有一部分傷兵期的結束日是「下一筆名冊異動」推定的（報告限制 4）。
這裡用兩種情境重算主要結論，看推定的結束日會不會改變結論：

  主分析          全部傷兵期（和 analyze.py 相同）
  情境 A          拿掉「結束日無法驗證」的傷兵期：推定的結束日，而且當季沒有出賽紀錄、
                  或第一場出賽在推定日 7 天以後（約占季內傷兵日數 19%）
  情境 B（更嚴格） 拿掉所有不是明確啟用紀錄、也不是出賽紀錄校正的傷兵期
                  （包含可以用出賽紀錄驗證的推定，約占 25%）

拿掉之後傷兵日數一定變少，所以「每隊每天幾人」的絕對值會下降；要看的是
投手占比、2017–19 → 2022–26 的變化、線性趨勢的範圍有沒有改變。

輸出：outputs/sensitivity_end_dates.csv、outputs/sensitivity_end_dates.md
"""
import pandas as pd

from analyze import season_len, trend
from config import INTERIM_DIR, N_TEAMS, OUT_DIR

INFERRED = {"inferred_kept", "inferred_no_gamelog", "open"}


def main():
    d = pd.read_csv(INTERIM_DIR / "il_stints.csv")
    L = pd.Series(season_len())
    end = pd.to_datetime(d["end"])
    fg = pd.to_datetime(d["first_game_after"])
    inferred = d["end_method"].isin(INFERRED)
    verified = fg.notna() & end.notna() & ((fg - end).dt.days <= 7)
    unverifiable = inferred & ~verified
    P = d["position_group"] == "P"
    days = d["season_days_on_il"]

    scen = {"主分析": pd.Series(True, index=d.index),
            "情境A_拿掉無法驗證": ~unverifiable,
            "情境B_拿掉所有推定": ~inferred}
    share = {"情境A_拿掉無法驗證": days[unverifiable].sum() / days.sum(),
             "情境B_拿掉所有推定": days[inferred].sum() / days.sum()}

    rows, yearly = [], {}
    for name, keep in scen.items():
        p = d[keep & P].groupby("season")["season_days_on_il"].sum() / (N_TEAMS * L)
        allp = d[keep].groupby("season")["season_days_on_il"].sum() / (N_TEAMS * L)
        yearly[f"投手_{name}"] = p.round(6)
        yearly[f"野手_{name}"] = (allp - p).round(6)
        t = trend(p)
        before, after = p.loc[2017:2019].mean(), p.loc[2022:2026].mean()
        rows.append({
            "情境": name,
            "拿掉的傷兵日數占比": f"{share.get(name, 0):.1%}",
            "投手占傷兵日數": f"{days[keep & P].sum() / days[keep].sum():.1%}",
            "投手 2017-19 平均": round(before, 2),
            "投手 2022-26 平均": round(after, 2),
            "變化": f"{after / before - 1:+.0%}",
            "線性趨勢（人/年）": round(t["slope_per_year"], 2),
            "95% 範圍": f"{t['ci95_low']:.2f} ~ {t['ci95_high']:.2f}",
            "範圍整個大於 0": "是" if t["ci95_low"] > 0 else "否",
        })
    summary = pd.DataFrame(rows)
    pd.DataFrame(yearly).to_csv(OUT_DIR / "sensitivity_end_dates.csv", encoding="utf-8-sig",
                                index_label="season")

    lines = ["# 敏感度分析：拿掉結束日不確定的傷兵期", "",
             "由 `src/sensitivity.py` 產生。每年數字見 `sensitivity_end_dates.csv`。", "",
             "| " + " | ".join(summary.columns) + " |",
             "|" + "---|" * len(summary.columns)]
    for r in summary.itertuples(index=False):
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    by_year = (d.assign(inf=inferred).groupby("season")
               .apply(lambda x: x.loc[x["inf"], "season_days_on_il"].sum() / x["season_days_on_il"].sum()))
    lines += ["", "**各年推定結束日占季內傷兵日數的比例：** "
              + "、".join(f"{y} {v:.0%}" for y, v in by_year.items()),
              "", "**怎麼讀：** 拿掉傷兵期後日數一定變少，所以「每隊每天幾人」的絕對值會下降，"
              "不能和主分析直接比大小。要看的是投手占比、2017–19 → 2022–26 的變化方向，"
              "以及趨勢範圍是否仍整個大於 0。",
              "", f"**注意：** 2021 年的推定比例特別高（{by_year.loc[2021]:.0%}），所以情境 B 的 2021 年"
              "掉很多。趨勢檢定本來就排除 2020、2021 年，所以不受影響。"]
    (OUT_DIR / "sensitivity_end_dates.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
