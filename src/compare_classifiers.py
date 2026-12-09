"""比對分類器 A（規則式，主流程使用）與分類器 B（另一個 Subagent 獨立撰寫）的結果。

比對範圍：A 去重後的異動集合（transactions_dedup.csv），以 tx_id 對齊。
輸出 outputs/classifier_agreement.md 與 data/interim/classifier_disagreements.csv
"""
import pandas as pd

from config import INTERIM_DIR, OUT_DIR

KEYS = ["event", "from_list", "to_list", "position_group"]


def main():
    universe = set(pd.read_csv(INTERIM_DIR / "transactions_dedup.csv", usecols=["tx_id"])["tx_id"])
    a = pd.read_csv(INTERIM_DIR / "il_events_a.csv")
    b = pd.read_csv(INTERIM_DIR / "il_events_b.csv")
    b = b[b["tx_id"].isin(universe)]
    m = a[["tx_id", "description", "effective_date"] + KEYS].merge(
        b[["tx_id"] + KEYS], on="tx_id", how="outer", suffixes=("_a", "_b"), indicator=True)
    desc = pd.read_csv(INTERIM_DIR / "transactions_dedup.csv", usecols=["tx_id", "description", "team_name"])
    m = m.drop(columns="description").merge(desc, on="tx_id", how="left")

    both = m[m["_merge"] == "both"]
    rows = []
    for k in KEYS:
        x, y = both[f"{k}_a"].astype("string").fillna("—"), both[f"{k}_b"].astype("string").fillna("—")
        rows.append({"欄位": k, "兩者皆判為傷兵事件": len(both), "一致": int((x == y).sum()),
                     "一致率": f"{(x == y).mean():.4f}"})
    agree = pd.DataFrame(rows)

    def diff_reason(r):
        if r["_merge"] == "left_only":
            return "只有 A 判為傷兵事件"
        if r["_merge"] == "right_only":
            return "只有 B 判為傷兵事件"
        bad = [k for k in KEYS if str(r[f"{k}_a"]) != str(r[f"{k}_b"])]
        return "欄位不一致：" + ",".join(bad) if bad else ""

    m["diff"] = m.apply(diff_reason, axis=1)
    d = m[m["diff"] != ""].sort_values(["diff", "tx_id"])
    d.to_csv(INTERIM_DIR / "classifier_disagreements.csv", index=False, encoding="utf-8")

    lines = ["# 分類器 A／B 一致性比對", "",
             f"- A 判為傷兵事件：{len(a):,} 筆；B（限 A 去重後範圍）：{len(b):,} 筆",
             f"- 兩者皆判為傷兵事件：{len(both):,} 筆；只有 A：{(m['_merge'] == 'left_only').sum()}；"
             f"只有 B：{(m['_merge'] == 'right_only').sum()}", "",
             agree.to_markdown(index=False), "", "## 不一致類型", "",
             d["diff"].value_counts().rename_axis("類型").reset_index(name="筆數").to_markdown(index=False),
             "", "## 每類前 5 例", ""]
    for k, g in d.groupby("diff"):
        lines.append(f"### {k}")
        for r in g.head(5).itertuples():
            lines.append(f"- tx {r.tx_id}｜A={r.event_a}/{r.position_group_a}｜B={r.event_b}/{r.position_group_b}｜{r.description[:140]}")
        lines.append("")
    (OUT_DIR / "classifier_agreement.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:12]))
    print(d["diff"].value_counts().to_string())


if __name__ == "__main__":
    main()
