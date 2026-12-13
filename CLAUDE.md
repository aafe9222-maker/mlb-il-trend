# CLAUDE.md

給 Claude Code 在這個專案工作時讀的說明。2026-12-09 建立，內容整理自專題進行中（11/28–12/7）實際遵守的規則；專題進行時還沒有這個檔案。

## 專案概要

課程「運動情報蒐集與大數據分析實務研究」個人專題，題目 10：**MLB 傷兵名單十年趨勢：哪些位置最容易受傷？（2016–2026）**

- 題目情境：一位運動防護員想向球隊說明近十年職業棒球傷病的變化，特別是投手的傷病是否越來越多
- 資料：MLB Stats API 的球員異動（transactions）、球季日期、球員出賽紀錄，2016–2026 共 11 季
- 讀者：球隊運動防護員（春訓前做資源配置）
- 規劃：`docs/00_PRD.md`；過程：`docs/專題過程.md`；結果：`docs/05_情報報告.md`、`guide.html`（成果網頁，資料內嵌，可獨立開啟；2026-12-12 起取代原站，`index.html` 只負責轉址到 guide.html）

## 常用指令

```powershell
.venv\Scripts\python run_all.py          # 一鍵重跑全部（有快取約 40 秒；第一次下載約 45 分鐘）
.venv\Scripts\python src/checks.py       # 只跑自動檢查
python tools/make_submission_zip.py      # 打包繳交檔（先把資料夾名稱改成學號）
python tools/build_site_data.py          # outputs/ 變了之後，重新產生 assets/site_data.js，並自動同步到 guide.html 內嵌的 window.SITE_DATA（各隊數字另外讀 data/interim/il_stints.csv 和 data/raw/teams_2026.json，要先跑過 run_all.py）
python -m http.server 8000               # 本機預覽，開 http://localhost:8000/guide.html
```

PowerShell 若遇到中文編碼問題，可先執行 `$env:PYTHONUTF8 = "1"`。啟動本機伺服器後，在瀏覽器開啟 `http://localhost:8000/guide.html`。

## 流程（`run_all.py` 依序執行）

`fetch.py` → `classify_a.py` → `classify_b.py` → `compare_classifiers.py` → `build_stints.py` → `fetch_gamelogs.py` → `refine_stints.py` → `analyze.py` → `sensitivity.py` → `checks.py` → `sample_for_verification.py`

- 傷兵期規則 R1–R9 定義在 `docs/03_資料字典.md`，改規則要同步改那裡
- 分類器 B 是另一個 Subagent 獨立寫的，**不要**為了讓它和 A 一致而去改 B；兩者不一致時先查原始資料，判斷哪一邊錯
- 擷取截止日固定 `FETCH_END = 2026-11-27`、抽樣種子 `RANDOM_SEED = 42`、人工核對的 10 筆凍結在 `data/verification_sample_ids.csv`，不要改

## 數字的唯一來源

- 報告、簡報、網頁上的每個數字都必須能在 `outputs/` 找到或算出來；`outputs/key_numbers.json` 是關鍵數字的基準
- 成果網頁 `guide.html` 的圖表讀內嵌的 `window.SITE_DATA`（由 `tools/build_site_data.py` 從 `outputs/` 產生並寫入，不要手改）；頁面上另有寫死的摘要數字和表格，資料變了要手動核對；網頁上的趨勢計算和 `src/analyze.py` 的 `trend()` 是同一個算法，改了一邊要確認另一邊算出來一樣
- 改了擷取、分類或分析程式之後：跑 `run_all.py`，確認 `checks.py` 硬性錯誤為 0，並比對 `key_numbers.json`。數字有變，要同步改 README 預期值表、01–05、`00_PRD.md`、簡報、`guide.html`
- 原專題的負擔主指標以人／隊／日計。新版首頁依球季呈現新傷兵期與長期名單次數，預設為全聯盟合計，每隊平均以該季總數除以 30。2020 年僅安排 60 場，累計次數受球季長度影響。

## 維護逐季閱讀版

- `assets/site_data.js` 是產生器的輸出，`guide.html` 的 `window.SITE_DATA` 是同一份資料，`build_site_data.py` 會自動同步。同步後再核對首頁文字、統計數值、表格與手機版（這些是寫死的，不會自動更新）。
- 右上角選單是閱讀順序，不要隨意調換：先懂規則，再看主問題、子問題；資料分類、10 筆核對等方法類內容放「補充」。順序：總覽 → 情境 → 懂規則（傷兵名單入門、規則改變與影響）→ 主問題（位置與月份、月份分布圖）→ 子問題（投手登錄趨勢、投手缺陣時間、長期名單、手肘與前臂）→ 防護員情報（結論、一頁情報、受傷部位趨勢、限制）→ 球隊比較（延伸挑戰）→ 補充（資料與 AI 使用、異動分類規則表、10 筆核對、專案檔案）。每頁底部的上一頁／下一頁依 `chapters` 順序自動產生。分頁由 `guide.html` 底部的 `chapters` 陣列控制，新增分頁要同時加 `<section id>`、`chapters` 和右上角連結；「情境」頁的「建議閱讀順序與題目要求」對照表也要一起改。
- 各季新傷兵期取 `outputs/season_summary.csv` 的 `stints_all`；長期名單取 `il60_all`。長期名單是新傷兵期的一部分。每季人數則在隊內對球員去重。球季有 11 個，主趨勢排除 2020、2021 後有 9 個。
- 比對趨勢時先確認單位。每日傷兵人數可與原分析同指標核對。新版圖表使用每隊平均時先將各季計數除以 30。「子問題」頁的投手趨勢採全聯盟次數，直接使用 stints_P 對球季年份做迴歸。原報告的時間標準化次數有不同分母。
- 使用「季內傷兵人日」描述累計負擔。2020 年門檻、月別分組、部位關鍵字與估計結束日都要說清楚。敏感度分析的 18.8% 與 25.2% 是排除的傷兵人日占比。
- 排版規則（2026-12-13 用 unslop 技能整理，CSS 寫在 `<style>` 最後一段）：橘紅 `--accent` 只用在重點數字、主要按鈕和每頁開頭的「一句話答案條」（`.lead.answer`）；選項和子選單用深藍；字型只用系統的中文無襯線字（不載入外部字型），粗細 400／500／700；間距用 4 的倍數；各頁標題上方的小字標籤（`.eyebrow`）已隱藏，不要再加。
- 首頁維持深藍、米白與橘紅。逐季長條從零開始，每一列同時列出年份與數字。手機可切換統計方式與登錄類別，也可直接讀到每季次數。
- 若只改網頁呈現，測試兩種統計方式、兩種名單類別、桌面及手機排版。若改資料取得或分析邏輯，依專案核對指南重跑及比對。完整重跑和純前端驗證須分別記錄。

### 課程第 10 題與網頁解答

- 主問題在 `guide.html#answers`，子問題在 `guide.html#subq`。六種位置依 `season_by_position.csv` 顯示次數、人日及每季小計。更新資料時同步更新分頁內嵌的 `ans-position-data`、表格與摘要。
- 登錄月份圖依 `month_distribution.csv`，排除 2020 年。月別傷兵人日依 `outputs/month_days.csv`（`analyze.py` 產生、`build_site_data.py` 放進 `month_days`），直接顯示；讀者另可匯入 `data/interim/il_stints.csv` 在本機重算，只有各季、各位置的次數和人日都與本版一致時才會更新表格，下載檔僅含月別加總。
- 「受傷部位趨勢」頁讀 `outputs/body_part_by_position.csv`（`analyze.py` 用 `label_body()` 關鍵字分類，探索性，不是醫學診斷）；比較期間是 2017–19 對 2022–26，和發現 3（2016–19 對 2023–26）不同，不要混用數字。
- 異動分類規則表與 10 筆核對頁是從 `docs/03_資料字典.md` F1、`docs/04_查證紀錄.md` 整理的靜態表，兩份文件改了要同步；10 筆核對頁不列球員名。
- 主問題要回答位置與月份。子問題要回答投手登錄次數，分別比較排除 2020、2021 的 9 季、全部 11 季和 2022–2026 的 5 季。資料能描述登錄與缺陣負擔。個人受傷風險需要球員暴露量。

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
