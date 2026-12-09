# 資料說明

## 原始資料不附在繳交檔案中

MLB Stats API 的內容版權屬 MLB Advanced Media, L.P.，聲明只允許「個人、非商業、非大量」使用，沒有授權重新散布。依課程規範 4.5，原始資料不放進繳交檔案，改附下載腳本與檔案雜湊值。`sample/` 資料夾因此也留空。

## 怎麼取得

```powershell
.venv\Scripts\python src/fetch.py
```

- 端點：`https://statsapi.mlb.com/api/v1/transactions?sportId=1&startDate=YYYY-MM-01&endDate=YYYY-MM-DD`，每個月請求一次，共 131 次（2016-01 至 2026-11，截止日 2026-11-27）
- 球季日期：`https://statsapi.mlb.com/api/v1/seasons/{年份}?sportId=1`，每年一次，共 11 次
- 存放位置：`data/raw/transactions_YYYY_MM.json`、`data/raw/seasons.json`

## 雜湊值

- `raw_manifest_reference.csv`：作者 2026-11-28 下載時，每個檔案的 SHA-256、大小、筆數
- `raw_manifest.csv`：你這次下載後由 `fetch.py` 自動產生。`checks.py` 會比對兩者，並列出不一致的檔案

## 已知的資料特性

| 現象 | 規模 | 處理方式 |
|---|---|---|
| 同一筆異動（同 id）出現在多個月份檔 | 166,113 → 156,903 筆 | 依 id 去重 |
| 內容相同、id 不同的重複紀錄 | 5,277 筆 | 依（球員、生效日、說明文字）去重 |
| 缺 `person` 物件（多在 2020–2021） | 傷兵事件中 152 筆 | 用說明文字中的名字對回球員 ID：147 筆補回，5 筆同名無法判斷 |
| 2016–2018 部分紀錄已被改寫成「injured list」 | 少數 | 規則同時接受 disabled／injured |
| 2021 年轉入 60 天名單多寫成「placed on the 60-day」 | 該年 0 筆 transferred | 串傷兵期時視為升級，不算新的一次 |
| 有球員名叫「DL Hall」 | 34 筆 | 規則要求「N-day … list」完整片語 |
