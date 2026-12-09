---
name: mlb-il-check
description: 重跑 MLB 傷兵名單分析並核對關鍵數字。改過 src/ 的程式、規則（R1–R9）、或要繳交／上傳之前使用；也用在使用者說「重跑」「核對數字」「檢查有沒有跑壞」「數字有沒有變」時。
---

# MLB 傷兵分析：重跑與核對

這個專案的結論全部來自 `outputs/`。只要改過程式，就要用這個流程確認：程式還能跑、檢查沒有錯、數字有沒有變，以及變了要改哪些地方。

## 步驟

### 1. 先存一份舊的關鍵數字

```bash
cp outputs/key_numbers.json "$TMP/key_numbers_before.json"
```

`$TMP` 用 session 的暫存資料夾，不要放進專案。

### 2. 一鍵重跑

```bash
PYTHONUTF8=1 .venv/Scripts/python run_all.py > "$TMP/runall.log" 2>&1; echo exit $?
```

- 有快取時約 40 秒；`data/raw/` 是空的時會從 API 下載，約 45 分鐘，要用背景執行
- exit 不是 0：讀 log 最後的「步驟 X 失敗」，修好再從頭跑

### 3. 看三個檢查點

| 檢查點 | 怎麼看 | 合格標準 |
|---|---|---|
| 自動檢查 | `outputs/checks_report.md` 的「硬性錯誤」 | 0 |
| 分類器 A／B | `outputs/classifier_agreement.md` | 17,650／17,650 一致 |
| 結束日敏感度 | `outputs/sensitivity_end_dates.md` | 三個情境的「範圍整個大於 0」都是「是」 |

### 4. 比對關鍵數字

```bash
cmp outputs/key_numbers.json "$TMP/key_numbers_before.json" && echo 完全相同
```

- **完全相同：** 回報「重跑通過，數字沒變」，到第 6 步
- **有差異：** 逐項列出「舊值 → 新值」，先查出是哪個改動造成的，確定是對的才繼續

### 5. 數字變了，要同步改的地方

這些地方都有寫死的數字，用 `grep` 找舊值逐一改：

- `README.md` 的「預期輸出的關鍵數字」表
- `docs/00_PRD.md` 驗收條件、`docs/01`～`05`
- `index.html`（成果網頁）：先跑 `python tools/build_site_data.py` 更新互動圖表的資料，再改頁面上寫死的數字；本機預覽確認網頁算出來的趨勢和 `outputs/trend_tests.json` 一致；「各隊比較」的 30 隊加總要等於聯盟總數（`build_site_data.py` 會自動檢查，不相等會報錯）
- 簡報 pptx／PDF、`簡報/上台理解手冊.docx`（改完要轉圖逐頁看、手冊維持 16 頁）

改完再用 `grep` 搜一次舊值，確認沒有漏掉。

### 6. 記錄

在 `docs/06_AI使用紀錄.md` 表格加一列，並在「重現測試結果」補一行：日期、用快取或從零下載、耗時、硬性錯誤數、`key_numbers.json` 是否相同。

## 注意

- 不要為了讓數字變回原樣去改分類器 B 或檢查標準
- 不要把 `data/raw/`、`data/interim/` 加進 git
- 數字變了但找不到原因時，停下來告訴使用者，不要硬改文件去配合
