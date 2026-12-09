"""產生人工抽樣核對表：隨機抽 10 個傷兵期（固定種子），附 MLB 官網球員頁與 API 原始紀錄連結。

輸出 outputs/verification_sample.csv —— 請把它貼進 docs/04_查證紀錄.md，
逐筆打開「球員頁」的 Transactions 區塊或可靠新聞核對，填寫最後三欄。
"""
import pandas as pd

from config import INTERIM_DIR, OUT_DIR, RANDOM_SEED, ROOT

N = 10
FROZEN = ROOT / "data" / "verification_sample_ids.csv"  # 已人工核對的 10 筆，固定下來


def main():
    st = pd.read_csv(INTERIM_DIR / "il_stints_refined.csv")
    st = st[st["start"] >= "2016-01-01"]
    if FROZEN.exists():
        # 抽樣名單已凍結：程式改版後不再重抽，查證紀錄才能和這份表對得上
        ids = pd.read_csv(FROZEN)["start_tx_id"]
        s = st[st["start_tx_id"].isin(ids)].sort_values("start")
    else:
        # 第一次：分層抽樣，每種結束日來源至少 1 筆，其餘隨機，避免全抽到最單純的情況
        picks = [g.sample(1, random_state=RANDOM_SEED) for _, g in st.groupby("end_method") if len(g)]
        rest = st.drop(pd.concat(picks).index).sample(N - len(picks), random_state=RANDOM_SEED)
        s = pd.concat(picks + [rest]).sort_values("start")
        s[["start_tx_id", "person_name", "start"]].to_csv(FROZEN, index=False, encoding="utf-8")
    out = pd.DataFrame({
        "編號": range(1, len(s) + 1),
        "球員": s["person_name"].values,
        "球隊": s["team_name"].values,
        "位置": s["position_raw"].values,
        "程式判定_開始日": s["start"].values,
        "程式判定_結束日": s["end"].fillna("（無）").values,
        "結束日來源": s["end_method"].values,
        "校正前推定結束日": s["end_unrefined"].fillna("（無）").values,
        "名單": s["first_list"].astype(str).values + "→" + s["max_list"].astype(str).values,
        "傷病說明": s["injury_text"].fillna("").values,
        "球員頁": ["https://www.mlb.com/player/" + x for x in s["name_slug"].fillna("")],
        "API原始紀錄": [f"https://statsapi.mlb.com/api/v1/transactions?playerId={int(p)}"
                    for p in s["person_id"]],
        "人工核對_開始日是否正確": "",
        "人工核對_結束日是否正確": "",
        "備註": "",
    })
    out.to_csv(OUT_DIR / "verification_sample.csv", index=False, encoding="utf-8-sig")
    print(out[["編號", "球員", "程式判定_開始日", "程式判定_結束日", "結束日來源", "校正前推定結束日"]].to_string(index=False))


if __name__ == "__main__":
    main()
