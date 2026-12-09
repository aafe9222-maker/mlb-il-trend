# CLAUDE.md

給 Claude Code 在這個專案工作時讀的說明。2026-12-09 建立，內容整理自專題進行中（11/28–12/7）實際遵守的規則；專題進行時還沒有這個檔案。

## 專案概要

課程「運動情報蒐集與大數據分析實務研究」個人專題，題目 10：**MLB 傷兵名單十年趨勢：哪些位置最容易受傷？**

- 資料：MLB Stats API 的球員異動（transactions）、球季日期、球員出賽紀錄，2016–2026 共 11 季
- 讀者：球隊運動防護員（春訓前做資源配置）
- 規劃：`docs/00_PRD.md`；過程：`docs/專題過程.md`；結果：`docs/05_情報報告.md`、`index.html`（成果網頁）

## 常用指令

```powershell
.venv\Scripts\python run_all.py          # 一鍵重跑全部（有快取約 40 秒；第一次下載約 45 分鐘）
.venv\Scripts\python src/checks.py       # 只跑自動檢查
python tools/make_submission_zip.py      # 打包繳交檔（先把資料夾名稱改成學號）
python tools/build_site_data.py          # outputs/ 或 assets/app.js 變了之後，重新產生網頁資料 assets/site_data.js；也會更新 index.html 的版本號，避免瀏覽器用舊檔（各隊數字另外讀 data/interim/il_stints.csv 和 data/raw/teams_2026.json，要先跑過 run_all.py）
python -m http.server 8000               # 本機預覽 index.html
```

Windows 主控台是 cp950，印中文會亂碼或報錯：執行 Python 時加 `PYTHONUTF8=1`，或把結果寫進檔案再讀。

## 流程（`run_all.py` 依序執行）

`fetch.py` → `classify_a.py` → `classify_b.py` → `compare_classifiers.py` → `build_stints.py` → `fetch_gamelogs.py` → `refine_stints.py` → `analyze.py` → `sensitivity.py` → `checks.py` → `sample_for_verification.py`

- 傷兵期規則 R1–R9 定義在 `docs/03_資料字典.md`，改規則要同步改那裡
- 分類器 B 是另一個 Subagent 獨立寫的，**不要**為了讓它和 A 一致而去改 B；兩者不一致時先查原始資料，判斷哪一邊錯
- 擷取截止日固定 `FETCH_END = 2026-11-27`、抽樣種子 `RANDOM_SEED = 42`、人工核對的 10 筆凍結在 `data/verification_sample_ids.csv`，不要改

## 數字的唯一來源

- 報告、簡報、網頁上的每個數字都必須能在 `outputs/` 找到或算出來；`outputs/key_numbers.json` 是關鍵數字的基準
- 成果網頁 `index.html` 的互動圖表讀 `assets/site_data.js`（由 `tools/build_site_data.py` 從 `outputs/` 產生，不要手改）；網頁上的趨勢計算和 `src/analyze.py` 的 `trend()` 是同一個算法，改了一邊要確認另一邊算出來一樣
- 改了程式之後：跑 `run_all.py`，確認 `checks.py` 硬性錯誤為 0，並比對 `key_numbers.json`。數字有變，要同步改 README 預期值表、01–05、`00_PRD.md`、簡報、`index.html`
- 主指標是「每隊每天傷兵人數」（天數），次數只當對照，因為最短天數制度改變會直接影響次數

## 不能做的事

- **不要提交或上傳原始資料**：`data/raw/`、`data/interim/` 是 MLB 版權資料，已列在 `.gitignore`；Hook（`tools/guard_commit.py`）也會擋
- **不要代寫 `docs/07_AI揭露書.md`**：課程規定本人撰寫。只能引導提問、把使用者的回答套進句子、修排版和錯字
- **不要把 AI 做的決定寫成使用者的決定**：誰提出、誰同意，照 `docs/06_AI使用紀錄.md` 的紀錄寫
- **不要宣稱沒做過的檢查**：沒有本人複核就寫「未複核」；AI 代查的要註明「AI 查」
- 不要寫「已向老師確認」條款：「非大量使用」到目前還沒確認
- 不要把使用者的 email、Windows 使用者名稱放進任何要公開或繳交的檔案；匯出對話紀錄要先遮蔽

## 每次工作後

- 在 `docs/06_AI使用紀錄.md` 的表格加一列：日期、提示重點、AI 產出、AI 怎麼檢查、有沒有出錯、本人複核
- 改了簡報或手冊：轉成圖片逐頁看有沒有字超出框；Word 手冊要維持 16 頁

## 寫作風格

- 繁體中文、台灣用語，第一人稱「我」（使用者的口吻），句子短、口語，不用艱深術語
- 名詞第一次出現要解釋（例如「95% 信賴區間」寫成「可能範圍」）
- 限制要照實寫，不要淡化
