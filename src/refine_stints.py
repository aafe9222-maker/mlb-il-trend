"""R9：用出賽紀錄校正「推定」的傷兵期結束日。

問題：約 22% 的傷兵期沒有明確的啟用紀錄（很多只寫「activated 3B X.」），
      build_stints.py 只能用「下一筆名冊異動」推定結束日，常常太晚。
原理：球員在大聯盟出賽，就一定已經離開傷兵名單。所以
      「登錄日之後、同一季的第一場例行賽」是真正啟用日的上限。
規則：對結束方式不是 activated 的傷兵期：
        first_game = 登錄日之後（不含當天）、該季例行賽內的第一場出賽日
        新結束日 = min(原推定結束日, first_game)，缺的一方視為無限大
        end_method = first_game（被出賽紀錄提前）／inferred_kept（出賽紀錄沒有更早）／open
      有明確啟用紀錄的維持不變（end_method = activated）。
驗證：從有明確啟用紀錄的傷兵期抽 400 個球員-球季，計算「啟用日 → 第一場出賽」差幾天，
      這就是用 first_game 當結束日的偏差。結果寫在 outputs/gamelog_validation.md。
輸出：data/interim/il_stints_refined.csv（每個傷兵期一列）、data/interim/il_stints.csv（計入球季，給 analyze.py）
"""
import json
from datetime import date, timedelta

import pandas as pd

from build_stints import assign_seasons, season_windows
from config import INTERIM_DIR, OUT_DIR, RAW_DIR, SEASONS

GL_DIR = RAW_DIR / "gamelogs"


def load_games(windows):
    games = {}
    for p in GL_DIR.glob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        y = d["season"]
        if y not in windows:
            continue
        a, b = windows[y]
        games[(d["person_id"], y)] = [date.fromisoformat(x) for x in d["game_dates"]
                                      if a <= date.fromisoformat(x) <= b]
    return games


def first_game_after(games, pid, start):
    g = games.get((int(pid), start.year))
    if g is None:
        return None, False  # 沒有抓這位球員-球季
    nxt = [x for x in g if x > start]
    return (min(nxt) if nxt else None), True


def main():
    windows = {y: w for y, w in season_windows().items() if y in SEASONS}
    games = load_games(windows)
    st = pd.read_csv(INTERIM_DIR / "il_stints_raw.csv")
    st["start"] = st["start"].map(date.fromisoformat)
    st["end"] = st["end"].map(lambda x: date.fromisoformat(x) if isinstance(x, str) else None)

    new_end, method, fg_col, fetched = [], [], [], []
    for s in st.itertuples(index=False):
        fg, ok = first_game_after(games, s.person_id, s.start)
        fg_col.append(fg)
        fetched.append(ok)
        if s.end_reason == "activated":
            new_end.append(s.end); method.append("activated")
            continue
        cands = [x for x in (s.end, fg) if x is not None]
        e = min(cands) if cands else None
        new_end.append(e)
        if e is None:
            method.append("open")
        elif fg is not None and e == fg and (s.end is None or fg < s.end):
            method.append("first_game")
        else:
            method.append("inferred_kept" if ok else "inferred_no_gamelog")
    st["end_unrefined"] = st["end"]
    st["end"] = new_end
    st["end_method"] = method
    st["first_game_after"] = fg_col
    st["gamelog_fetched"] = fetched
    st["duration_days"] = [(e - s).days if e is not None else None for s, e in zip(st["start"], st["end"])]
    st.to_csv(INTERIM_DIR / "il_stints_refined.csv", index=False, encoding="utf-8")
    ss = assign_seasons(st, windows)
    ss.to_csv(INTERIM_DIR / "il_stints.csv", index=False, encoding="utf-8")

    # ---- 校正效果 ----
    tgt = st[st["end_reason"] != "activated"]
    moved = tgt[tgt["end_method"] == "first_game"]
    shift = pd.Series([(u - n).days for u, n in zip(moved["end_unrefined"], moved["end"]) if u is not None])
    un = pd.read_csv(INTERIM_DIR / "il_stints_unrefined.csv")
    days_before, days_after = un["season_days_on_il"].sum(), ss["season_days_on_il"].sum()

    # ---- 驗證：有明確啟用紀錄者，啟用日 → 第一場出賽 ----
    val = st[(st["end_reason"] == "activated") & st["gamelog_fetched"] & st["end"].notna()].copy()
    val = val[[e.year == s.year for s, e in zip(val["start"], val["end"])]]
    lag = []
    for r in val.itertuples(index=False):
        g = games[(int(r.person_id), r.start.year)]
        nxt = [x for x in g if x >= r.end]  # 啟用當天就出賽也算
        before = [x for x in g if r.start < x < r.end]
        lag.append({"lag_days": (min(nxt) - r.end).days if nxt else None,
                    "played_while_on_il": len(before)})
    lag = pd.DataFrame(lag)
    have = lag["lag_days"].dropna()

    lines = [
        "# 出賽紀錄校正（R9）與驗證", "",
        "## 校正效果", "",
        f"- 需要校正的傷兵期（結束方式不是 activated）：{len(tgt):,} 個",
        f"- 被出賽紀錄提前結束：{len(moved):,} 個（{len(moved) / len(tgt):.1%}）；"
        f"提前天數中位數 {shift.median():.0f} 天、平均 {shift.mean():.1f} 天",
        f"- 出賽紀錄沒有更早、維持推定：{(tgt['end_method'] == 'inferred_kept').sum():,} 個",
        f"- 仍無結束日（open）：{(tgt['end_method'] == 'open').sum():,} 個",
        f"- 季內傷兵日數總計：校正前 {days_before:,} → 校正後 {days_after:,}（{days_after / days_before - 1:+.1%}）",
        "",
        "## 驗證：有明確啟用紀錄的傷兵期，啟用日到第一場出賽差幾天", "",
        f"- 驗證樣本：{len(lag):,} 個傷兵期（來自抽樣的 400 個球員-球季）",
        f"- 啟用後當季有出賽：{len(have):,} 個",
        f"- 差距中位數 {have.median():.0f} 天；0 天（啟用當天就出賽）{(have == 0).mean():.1%}；"
        f"≤ 2 天 {(have <= 2).mean():.1%}；≤ 7 天 {(have <= 7).mean():.1%}；平均 {have.mean():.1f} 天",
        f"- 傷兵期間（登錄後、啟用前）就有出賽紀錄的：{(lag['played_while_on_il'] > 0).sum()} 個"
        "（理論上應為 0，若不為 0 代表登錄或啟用日有誤）",
        "",
        "**解讀：** 用「第一場出賽」當結束日，平均會比真正啟用日晚上表的天數，所以校正後的天數仍略為高估，"
        "但遠比原本用「下一筆異動」推定準確。",
    ]
    (OUT_DIR / "gamelog_validation.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
