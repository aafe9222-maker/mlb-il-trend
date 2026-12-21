---
name: mlb-il-check
description: 重跑 MLB 傷兵名單分析並核對關鍵數字。改過 src/ 的程式、規則（R1–R9）、或要繳交／上傳之前使用；也用在使用者說「重跑」「核對數字」「檢查有沒有跑壞」「數字有沒有變」時。
---

# MLB 傷兵分析：重跑與核對

這個專案的結論全部來自 `outputs/`。修改擷取、分類、分析或傷兵期規則時，執行下列完整流程。若只調整閱讀版版面或次數呈現，可從第 3 節的「逐季閱讀版」開始，並在紀錄注明使用既有彙總核對。以下命令均在專案根目錄的同一個 Windows PowerShell 工作階段執行。

## 步驟

### 1. 先存一份舊的關鍵數字

```powershell
$checkDir = Join-Path $env:TEMP ("mlb-il-" + [guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $checkDir | Out-Null
$before = Join-Path $checkDir 'key_numbers_before.json'
Copy-Item 'outputs/key_numbers.json' $before
```

### 2. 一鍵重跑

```powershell
$env:PYTHONUTF8 = '1'
$runLog = Join-Path $checkDir 'runall.log'
& .\.venv\Scripts\python.exe run_all.py *> $runLog
if ($LASTEXITCODE -ne 0) {
    Get-Content $runLog -Tail 30
    throw '分析流程失敗，請檢查上方紀錄。'
}
```

- 有快取時約 40 秒；`data/raw/` 是空的時會從 API 下載，約 45 分鐘，要用背景執行
- exit 不是 0：讀 log 最後的「步驟 X 失敗」，修好再從頭跑

### 3. 看三個檢查點

| 檢查點 | 怎麼看 | 合格標準 |
|---|---|---|
| 自動檢查 | `outputs/checks_report.md` 的「硬性錯誤」 | 0 |
| 分類器 A／B | `outputs/classifier_agreement.md` | 17,650／17,650 一致 |
| 結束日敏感度 | `outputs/sensitivity_end_dates.md` | 三個情境的「範圍整個大於 0」都是「是」 |

#### 課程第 10 題的解答分頁

1. 從首頁按「看主要問題與解答」，再直接開啟 `guide.html#answers`。比對六個位置與各季小計。全部位置為 8,581 次、408,149 人日，投手為 4,916 次、277,263 人日。
2. 月份的登錄平均排除 2020 年。比較 4–9 月單月時，投手最高值為 8 月的 68.9 次，其他位置合計為 5 月的 62.0 次。
3. 月別傷兵人日看 `outputs/month_days.csv`：`analyze.py` 內的 assert 會確認每季、每位置的各月加總等於 `season_by_position.csv`。網頁「主問題」的月份人日表預設應顯示 8 月最多（11 季合計 79,153 人日）。若有同版 `data/interim/il_stints.csv`，再匯入一次，確認網頁重算結果相同；跨月傷兵期在兩個月分開計日，啟用當天不計。
4. 從 `season_summary.csv` 對 season 與 stints_P 做線性迴歸。三組年度範圍的斜率（次／年）應分別為 +16.4、+17.4、−18.1。檢查三組信賴區間，只有排除 2020、2021 的區間整段大於零。

#### 逐季閱讀版

1. 開啟 `guide.html`。在首頁交叉測試「全聯盟合計／每隊平均」及「新傷兵期／長期名單」。每次應出現 2016–2026 的 11 列。全聯盟為整數，每隊平均顯示至小數第二位。
2. 依下列命令列出每季對照值。先加總原始整數，再做顯示用四捨五入。長期名單屬於新傷兵期的子集合。
3. 在投手負擔、長期名單與趨勢試算頁切換指標，確認次數按季計算。以 2026 年投手為例，新傷兵期 484 次（16.13 次／隊），其中 205 次曾進長期名單（6.83 次／隊）。每隊每天傷兵人數仍使用例行賽日曆天數。
4. 長期名單趨勢以每季投手次數除以 30，對年份做線性迴歸並以 t 分布求 95% 信賴區間。排除 2020、2021 為 +0.336［0.256，0.416］；僅取 2022–2026 為 +0.103［−0.189，0.396］。單位均為每過一季，每隊平均次數的變化。
5. 檢查補充「2020、2021 年原因」頁（`#special`）的 2020 短球季與 2021 年投手高峰說明（2021 年投手 678 次、原因空白 245 次、拿掉後 433 次）。
6. 右上角八個分項（總覽、懂規則、情境、主問題、子問題、防護員情報、球隊比較、補充）和每個子頁都要能切換，從懂規則頁一路按「下一頁」要依序走完 20 頁（含球隊比較的子頁「戰術分析（各隊）」，全聯盟預設應顯示投手占累計缺陣天數 67.9%）；「受傷部位趨勢」頁投手預設應顯示手肘/前臂每季 98 → 148 次（2017–19 比 2022–26），`analyze.py` 的 assert 確認部位表的次數與人日加總等於全部傷兵期；1280、1024、375 寬度都不能超出畫面（1024 寬時選單在品牌下方另起一行）。

```powershell
$seasons = Import-Csv 'outputs/season_summary.csv'
$seasons | ForEach-Object {
    [pscustomobject]@{
        Season       = $_.season
        NewTotal     = [int]$_.stints_all
        NewPerTeam   = [math]::Round(([double]$_.stints_all / 30), 2)
        LongTotal    = [int]$_.il60_all
        LongPerTeam  = [math]::Round(([double]$_.il60_all / 30), 2)
    }
} | Format-Table
```

目前基準為 8,581 次新傷兵期，其中 2,552 次曾進長期名單。2026 年全聯盟對照值依序為 839、27.97、293、9.77。各隊加總時同時檢查投手與非投手的每季計數。

### 4. 比對關鍵數字

```powershell
$oldHash = (Get-FileHash $before -Algorithm SHA256).Hash
$newHash = (Get-FileHash 'outputs/key_numbers.json' -Algorithm SHA256).Hash
if ($oldHash -eq $newHash) { '完全相同' } else { '有差異，請核對各欄位。' }
```

- **完全相同：** 回報「重跑通過，數字沒變」，到第 6 步
- **有差異：** 逐項列出「舊值 → 新值」，先查出是哪個改動造成的，確定是對的才繼續

### 5. 數字變了，要同步改的地方

這些地方都有寫死的數字，可用 PowerShell 的 `Select-String -SimpleMatch` 搜尋舊值，再逐項核對：

- `README.md` 的「預期輸出的關鍵數字」表
- `docs/00_PRD.md` 驗收條件、`docs/01`～`05`
- `guide.html`（成果網頁）：先跑 `python tools/build_site_data.py`，它會更新 `assets/site_data.js` 並自動同步 guide.html 內嵌的 `window.SITE_DATA`；「各隊比較」的 30 隊加總要等於聯盟總數（不相等會報錯）。頁面上寫死的摘要、表格與季別迴歸要另外手動核對。`index.html` 只是轉址頁，不用改。
- 簡報 pptx／PDF、`簡報/上台理解手冊.docx`（改完要轉圖逐頁看、手冊維持 16 頁）

改完再查一次，例如 `Select-String -Path guide.html,docs/*.md -SimpleMatch "0.169"`。依上下文核對舊數字的指標與分母；歷史版本紀錄要保留原日期。

### 6. 記錄

在 `docs/06_AI使用紀錄.md` 表格加一列，註明本次是前端核對或完整重跑。實際重跑後，才在「重現測試結果」補一行：日期、用快取或從零下載、耗時、硬性錯誤數、`key_numbers.json` 是否相同。

## 注意

- 不要為了讓數字變回原樣去改分類器 B 或檢查標準
- 不要把 `data/raw/`、`data/interim/` 加進 git
- 數字變了但找不到原因時，停下來告訴使用者，不要硬改文件去配合
