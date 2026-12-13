"""分析與作圖：依位置、球季、月份彙總傷兵期，並檢定投手是否有上升趨勢。

指標（定義也寫在 docs/03_資料字典.md）
  stints_per_team_100d   每隊每 100 個例行賽日的新傷兵期數（以 2020 年短球季校正）
  il_per_team_day        每隊每天平均在傷兵名單上的人數 = 季內傷兵日數 ÷ (30 隊 × 例行賽天數)
  il60_per_team_100d     每隊每 100 個例行賽日、最後進到 60 天名單的傷兵期數（重傷指標，受最短天數制度影響最小）
比較基準
  - 投手占全隊名冊約一半（26 人名冊約 13 名投手），所以「投手占比 > 50%」才代表投手比較容易受傷
  - 趨勢檢定排除 2020（60 場短球季）與 2021（疫情防疫規定、最短天數 10 天），另做不排除的敏感度分析
"""
import json
import re
from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from build_stints import season_windows
from config import INTERIM_DIR, N_TEAMS, OUT_DIR, SEASONS

plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "Noto Sans CJK TC", "PingFang TC",
                                   "Heiti TC", "Arial Unicode MS", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120

GROUP_LABEL = {"P": "投手", "C": "捕手", "IF": "內野手", "OF": "外野手"}
COLORS = {"P": "#c2410c", "C": "#0f766e", "IF": "#1d4ed8", "OF": "#7c3aed", "非投手": "#475569"}
RULES = [  # (年份, 說明) ——出處見 docs/04_查證紀錄.md 的制度變更表
    (2017, "15→10 天名單"),
    (2019, "改名 injured list"),
    (2020, "60 場短球季"),
    (2022, "投手恢復 15 天"),
]
SOURCE = "資料：MLB Stats API transactions（2016–2026 例行賽），作者整理"
BODY = [  # 傷病部位關鍵字（探索性，未經醫學分類）
    ("手肘/前臂", r"elbow|ucl|tommy john|forearm|flexor|ulnar"),
    ("肩膀", r"shoulder|rotator|labrum|lat\b|latissimus|teres"),
    ("腿後肌", r"hamstring"),
    ("腹斜肌/核心", r"oblique|abdominal|intercostal|core"),
    ("背部", r"back|lumbar|spine"),
    ("膝/腳踝/腳", r"knee|ankle|foot|toe|achilles|calf|heel"),
    ("手/手腕/手指", r"hand|wrist|finger|thumb|hamate|blister"),
    ("疾病", r"illness|covid|virus|flu|infection"),
]


def label_body(text):
    t = text.lower() if isinstance(text, str) else ""
    if not t.strip():
        return "未註明"
    for k, pat in BODY:
        if re.search(pat, t):
            return k
    return "其他"


def season_len():
    return {y: (b - a).days + 1 for y, (a, b) in season_windows().items() if y in SEASONS}


def annotate_rules(ax):
    for y, txt in RULES:
        ax.axvline(y - 0.5, color="#94a3b8", lw=0.8, ls="--", zorder=0)
        ax.text(y - 0.45, 1.0, txt, transform=ax.get_xaxis_transform(), fontsize=7.5,
                color="#475569", va="top", ha="left", rotation=90)


def finish(ax, title, ylabel, n_note):
    ax.set_title(title, fontsize=12, loc="left")
    ax.set_ylabel(ylabel)
    ax.set_xticks(SEASONS)
    ax.set_xticklabels([str(y) for y in SEASONS], rotation=0, fontsize=8)
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", color="#e2e8f0")
    ax.spines[["top", "right"]].set_visible(False)
    ax.figure.text(0.01, 0.01, f"{SOURCE}；{n_note}", fontsize=7.5, color="#64748b")


def trend(series, exclude=(2020, 2021)):
    s = series[~series.index.isin(exclude)]
    r = stats.linregress(s.index.values, s.values)
    t = stats.t.ppf(0.975, len(s) - 2)
    return {"slope_per_year": r.slope, "ci95_low": r.slope - t * r.stderr,
            "ci95_high": r.slope + t * r.stderr, "p_value": r.pvalue, "n_seasons": len(s),
            "excluded": list(exclude)}


def main():
    s = pd.read_csv(INTERIM_DIR / "il_stints.csv", dtype={"injury_text": str})
    s = s[s["position_group"].isin(["P", "C", "IF", "OF", "DH", "TWP"])]
    s["grp2"] = np.where(s["position_group"] == "P", "P", "非投手")
    L = pd.Series(season_len())
    first = s[s["is_first_season"]].copy()

    # ---- 1. 季別 × 位置 指標表 ----
    by = first.groupby(["season", "position_group"]).size().unstack(fill_value=0)
    days = s.groupby(["season", "position_group"])["season_days_on_il"].sum().unstack(fill_value=0)
    il60 = first[first["max_list"] >= 60].groupby(["season", "position_group"]).size().unstack(fill_value=0)
    tbl = pd.DataFrame({"season_days": L, "stints_all": by.sum(axis=1), "stints_P": by.get("P"),
                        "il_days_all": days.sum(axis=1), "il_days_P": days.get("P"),
                        "il60_all": il60.sum(axis=1), "il60_P": il60.get("P")}).fillna(0)
    for k in ("all", "P"):
        tbl[f"stints_per_team_100d_{k}"] = tbl[f"stints_{k}"] / N_TEAMS / tbl["season_days"] * 100
        tbl[f"il_per_team_day_{k}"] = tbl[f"il_days_{k}"] / (N_TEAMS * tbl["season_days"])
        tbl[f"il60_per_team_100d_{k}"] = tbl[f"il60_{k}"] / N_TEAMS / tbl["season_days"] * 100
    for k in ("stints", "il_days", "il60"):
        tbl[f"pitcher_share_{k}"] = tbl[f"{k}_P"] / tbl[f"{k}_all"]
    tbl.index.name = "season"
    tbl.round(4).to_csv(OUT_DIR / "season_summary.csv", encoding="utf-8-sig")

    pos_tbl = pd.concat({"stints": by, "il_days": days, "il60_stints": il60}, axis=1).fillna(0).astype(int)
    pos_tbl.to_csv(OUT_DIR / "season_by_position.csv", encoding="utf-8-sig")

    # ---- 2. 月份分布（以開始月份計；2020 短球季另計） ----
    first["month"] = pd.to_datetime(first["start"]).dt.month.clip(lower=3, upper=10)
    normal = first[~first["season"].isin([2020])]
    mon = normal.groupby(["month", "grp2"]).size().unstack(fill_value=0) / normal["season"].nunique()
    mon.index = ["3月以前" if m == 3 else ("10月" if m == 10 else f"{m}月") for m in mon.index]
    mon.round(2).to_csv(OUT_DIR / "month_distribution.csv", encoding="utf-8-sig")

    # ---- 2b. 各月傷兵人日：把每段傷兵期的季內天數拆到實際缺陣的月份（結束日當天不算，和 season_days_on_il 一致） ----
    win, md = season_windows(), {}
    for r in s.itertuples():
        a, b = win[r.season]
        close = pd.Timestamp(b) + pd.Timedelta(days=1)
        d0 = max(pd.Timestamp(a), pd.Timestamp(r.start))
        d1 = min(close, pd.Timestamp(r.end)) if pd.notna(r.end) else close
        for m, n in pd.Series(pd.date_range(d0, d1 - pd.Timedelta(days=1)).month).value_counts().items():
            md[(r.season, m, r.position_group)] = md.get((r.season, m, r.position_group), 0) + int(n)
    mdays = pd.Series(md).unstack(fill_value=0).reindex(columns=["P", "IF", "OF", "C", "DH", "TWP"], fill_value=0)
    mdays.index.names = ["season", "month"]
    assert (mdays.groupby(level="season").sum() == days.reindex(columns=mdays.columns, fill_value=0)).all().all(), "各月人日加總和季別人日不一致"
    mdays.to_csv(OUT_DIR / "month_days.csv", encoding="utf-8-sig")

    # ---- 3. 投手傷病部位（探索性） ----
    pit = first[first["position_group"] == "P"].copy()
    pit["body"] = pit["injury_text"].map(label_body)
    body = pit.groupby(["season", "body"]).size().unstack(fill_value=0)
    body.to_csv(OUT_DIR / "pitcher_body_part.csv", encoding="utf-8-sig")

    # 各位置 × 部位 × 球季的次數與季內傷兵人日（探索性；給防護員看部位趨勢）
    allb = s.assign(body=s["injury_text"].map(label_body))
    bp = allb[allb["is_first_season"]].groupby(["season", "position_group", "body"]).size().rename("stints")
    bd = allb.groupby(["season", "position_group", "body"])["season_days_on_il"].sum().rename("il_days")
    bpos = pd.concat([bp, bd], axis=1).fillna(0).astype(int)
    assert int(bpos["stints"].sum()) == len(first) and int(bpos["il_days"].sum()) == int(s["season_days_on_il"].sum())
    bpos.to_csv(OUT_DIR / "body_part_by_position.csv", encoding="utf-8-sig")

    # ---- 4. 趨勢檢定 ----
    tests = {}
    for col in ("il_per_team_day_P", "il60_per_team_100d_P", "stints_per_team_100d_P",
                "pitcher_share_il_days", "pitcher_share_stints"):
        tests[col] = {"main(排除2020,2021)": trend(tbl[col]),
                      "sensitivity(全部球季)": trend(tbl[col], exclude=()),
                      "sensitivity(只看2022以後同制度)": trend(tbl[col].loc[2022:], exclude=())}
    (OUT_DIR / "trend_tests.json").write_text(json.dumps(tests, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- 圖 1：每隊每天平均傷兵人數（投手 vs 非投手） ----
    fig, ax = plt.subplots(figsize=(9, 4.8))
    p = tbl["il_per_team_day_P"]
    np_ = tbl["il_per_team_day_all"] - p
    ax.plot(SEASONS, p.values, "-o", color=COLORS["P"], label="投手")
    ax.plot(SEASONS, np_.values, "-o", color=COLORS["非投手"], label="非投手（野手）")
    annotate_rules(ax)
    finish(ax, "每隊每天平均有幾人在傷兵名單上", "人／隊／日",
           f"季內傷兵日數 ÷（30 隊 × 例行賽天數）；傷兵期 n={len(first):,}")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT_DIR / "fig1_il_per_team_day.png"); plt.close(fig)

    # ---- 圖 2：每隊每 100 天新傷兵期數，依位置 ----
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for g in ("P", "IF", "OF", "C"):
        y = by.get(g, 0) / N_TEAMS / L * 100
        ax.plot(SEASONS, y.reindex(SEASONS).values, "-o", color=COLORS[g], label=GROUP_LABEL[g], ms=4)
    annotate_rules(ax)
    finish(ax, "新傷兵期數（每隊每 100 個例行賽日）", "次／隊／100 日",
           f"以開始的球季計；最短天數制度改變會直接影響次數，跨制度比較請看圖 1、圖 3；傷兵期 n={len(first):,}")
    ax.legend(frameon=False, ncol=4, loc="upper right")
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT_DIR / "fig2_stints_by_position.png"); plt.close(fig)

    # ---- 圖 3：60 天名單（重傷）傷兵期 ----
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.plot(SEASONS, tbl["il60_per_team_100d_P"].values, "-o", color=COLORS["P"], label="投手")
    ax.plot(SEASONS, (tbl["il60_per_team_100d_all"] - tbl["il60_per_team_100d_P"]).values, "-o",
            color=COLORS["非投手"], label="非投手（野手）")
    annotate_rules(ax)
    finish(ax, "曾進入 60 天名單的傷兵期（每隊每 100 個例行賽日）", "次／隊／100 日",
           f"重傷指標，較不受 10/15 天制度影響；2020 短球季換算後偏高；n={int(tbl['il60_all'].sum()):,}")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT_DIR / "fig3_il60.png"); plt.close(fig)

    # ---- 圖 4：月份分布 ----
    fig, ax = plt.subplots(figsize=(9, 4.6))
    x = np.arange(len(mon))
    w = 0.38
    ax.bar(x - w / 2, mon["P"].values, w, color=COLORS["P"], label="投手")
    ax.bar(x + w / 2, mon["非投手"].values, w, color=COLORS["非投手"], label="非投手（野手）")
    ax.set_xticks(x, mon.index)
    ax.set_title("新傷兵期在哪個月開始（每季平均）", fontsize=12, loc="left")
    ax.set_ylabel("次／季（30 隊合計）")
    ax.set_ylim(bottom=0); ax.grid(axis="y", color="#e2e8f0"); ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False)
    fig.text(0.01, 0.01, f"{SOURCE}；排除 2020（7 月才開季）；「3月以前」含春訓期間回溯登錄；n={len(normal):,}",
             fontsize=7.5, color="#64748b")
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT_DIR / "fig4_month.png"); plt.close(fig)

    # ---- 圖 5：投手手臂傷病 ----
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for k, c in (("手肘/前臂", "#b91c1c"), ("肩膀", "#ea580c"), ("未註明", "#94a3b8")):
        y = body.get(k, pd.Series(0, index=body.index)) / N_TEAMS / L * 100
        ax.plot(SEASONS, y.reindex(SEASONS).values, "-o", color=c, label=k, ms=4)
    annotate_rules(ax)
    finish(ax, "投手傷兵期：手肘、肩膀與「未註明部位」（每隊每 100 個例行賽日）", "次／隊／100 日",
           f"部位由說明文字關鍵字判斷（探索性）；未註明多集中在 2020–2021；投手傷兵期 n={int(tbl['stints_P'].sum()):,}")
    ax.legend(frameon=False, loc="upper right", ncol=3)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT_DIR / "fig5_pitcher_arm.png"); plt.close(fig)

    # ---- 出賽紀錄校正前後比較（R9） ----
    un = pd.read_csv(INTERIM_DIR / "il_stints_unrefined.csv")
    un = un[un["position_group"].isin(["P", "C", "IF", "OF", "DH", "TWP"])]
    cmp_ = pd.DataFrame({
        "il_per_team_day_P_校正前": un[un["position_group"] == "P"].groupby("season")["season_days_on_il"].sum()
        / (N_TEAMS * L),
        "il_per_team_day_P_校正後": tbl["il_per_team_day_P"],
        "il_per_team_day_非投手_校正前": un[un["position_group"] != "P"].groupby("season")["season_days_on_il"].sum()
        / (N_TEAMS * L),
        "il_per_team_day_非投手_校正後": tbl["il_per_team_day_all"] - tbl["il_per_team_day_P"],
    })
    cmp_.index.name = "season"
    cmp_.round(3).to_csv(OUT_DIR / "refinement_effect.csv", encoding="utf-8-sig")
    tests_un = trend(cmp_["il_per_team_day_P_校正前"])

    # ---- 關鍵數字（README 與交叉重現用） ----
    ev = pd.read_csv(INTERIM_DIR / "il_events_a.csv")
    raw_st = pd.read_csv(INTERIM_DIR / "il_stints_refined.csv")
    key = {
        "seasons": f"{SEASONS[0]}-{SEASONS[-1]}",
        "il_events": int(len(ev)),
        "il_events_by_type": ev["event"].value_counts().to_dict(),
        "stints_total": int(len(raw_st)),
        "stints_counted_in_seasons": int(len(first)),
        "pitcher_share_stints_all_seasons": round(float(by.get("P").sum() / by.sum().sum()), 4),
        "pitcher_share_il_days_all_seasons": round(float(days.get("P").sum() / days.sum().sum()), 4),
        "il_per_team_day_P_2016": round(float(tbl.loc[2016, "il_per_team_day_P"]), 3),
        "il_per_team_day_P_2026": round(float(tbl.loc[2026, "il_per_team_day_P"]), 3),
        "trend_il_per_team_day_P_main": {k: round(v, 4) if isinstance(v, float) else v
                                         for k, v in tests["il_per_team_day_P"]["main(排除2020,2021)"].items()},
        "stints_end_method": raw_st["end_method"].value_counts().to_dict(),
        "il_per_team_day_P_2017_19_mean": round(float(tbl.loc[2017:2019, "il_per_team_day_P"].mean()), 3),
        "il_per_team_day_P_2022_26_mean": round(float(tbl.loc[2022:2026, "il_per_team_day_P"].mean()), 3),
        "trend_il_per_team_day_P_before_refinement": round(tests_un["slope_per_year"], 4),
    }
    (OUT_DIR / "key_numbers.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(key, ensure_ascii=False, indent=1))
    print(tbl[["stints_all", "stints_P", "il_per_team_day_all", "il_per_team_day_P",
               "il60_per_team_100d_P", "pitcher_share_stints", "pitcher_share_il_days"]].round(3).to_string())


if __name__ == "__main__":
    main()
