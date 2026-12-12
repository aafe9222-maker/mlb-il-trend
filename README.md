# 題目 10｜MLB 傷兵名單十年趨勢：哪些位置最容易受傷？

> 學號：M0000000（請改成自己的學號，資料夾名稱也一併改）・個人專題・運動情報蒐集與大數據分析實務研究

- **成果網頁：** https://aafe9222-maker.github.io/mlb-il-trend/
- **規劃與設定：** [PRD 規劃書](docs/00_PRD.md)、[CLAUDE.md](CLAUDE.md)、[Skill：mlb-il-check](.claude/skills/mlb-il-check/SKILL.md)、[專題過程](docs/專題過程.md)

我用 MLB Stats API 的球員異動紀錄（transactions），整理 2016–2026 共 11 個例行賽季的傷兵名單資料：近十季，加上 2016 年這個 10 天名單制度上路前的對照季。分析依守備位置、球季、月份，看傷兵期有幾次、在名單上待了幾天，並檢驗「投手傷兵越來越多」這個說法。

## 一鍵重跑

需求：Python 3.12（3.11 以上應可）、網路連線、約 80 MB 磁碟空間。Windows／macOS／Linux 皆可。

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```
```powershell
.venv\Scripts\python run_all.py
```

macOS／Linux 把 `.venv\Scripts\python` 換成 `.venv/bin/python`。

- **第一次執行**會從 API 下載，每次請求間隔 1 秒，總共約 45 分鐘：
  - 131 個月份的異動檔（約 3 分鐘）
  - 約 2,200 個球員-球季的出賽紀錄（約 40 分鐘）
- **之後重跑**會用 `data/raw/` 的快取，約 30 秒。
- 想強制重新下載異動檔：`python src/fetch.py --refresh`
- 擷取截止日固定在 `2026-11-27`（`src/config.py` 的 `FETCH_END`），不管哪天跑，抓的都是同一段期間。
- 唯一的隨機步驟是驗證用的抽樣，用固定種子 `RANDOM_SEED = 42`。人工核對的 10 筆已凍結在 `data/verification_sample_ids.csv`。
- 不需要任何 API 金鑰。

## 預期輸出的關鍵數字

跑完後打開 `outputs/key_numbers.json` 比對：

| 項目 | 預期值 |
|---|---|
| 去重後的異動紀錄 | 151,626 筆 |
| 傷兵名單事件（PLACE / ACTIVATE / TRANSFER） | 17,650 筆（9,131 / 7,002 / 1,517） |
| 分類器 A 與 B 一致率 | 17,650 / 17,650（100%） |
| 串成的傷兵期（stint） | 8,636 個；計入球季的 8,581 個 |
| 結束日來源 | 明確啟用 6,714、出賽紀錄校正 267、推定 1,650、無結束 3、無出賽紀錄 2 |
| 投手占全部傷兵期 | 57.3%（0.5729） |
| 投手占全部季內傷兵日數 | 67.9%（0.6793） |
| 投手：每隊每天平均傷兵人數 | 2016 年 3.439 → 2026 年 5.743 |
| 投手：2017–19 平均 → 2022–26 平均 | 3.782 → 5.473 |
| 投手傷兵負擔的年趨勢（排除 2020、2021） | 每年 +0.249 人／隊／日（95% CI 0.183–0.315） |
| `checks.py` 硬性錯誤 | 0 |

**重現測試：**
- 2026-11-28：乾淨資料夾、新建虛擬環境、從零下載重跑，`key_numbers.json` 完全一致（加入出賽紀錄校正之前的版本）。
- 2026-12-04：新版（含出賽紀錄校正）在乾淨資料夾、新建虛擬環境、從零下載重跑（Windows 11、Python 3.12，下載加計算約 43 分鐘）。這次發現一個順序問題並修正（見下段與 docs/04 第 ⑥ 節）；修正後，全新下載的結果和作者電腦上的結果完全一致：`key_numbers.json` 每一項相同，8,581 個傷兵期逐筆相同。

**如果數字和上表略有出入：** MLB 偶爾會事後修改歷史異動紀錄，例如把 2016 年的「disabled list」改寫成「injured list」。`outputs/checks_report.md` 會比對每個原始檔的內容雜湊（`content_sha256`，與紀錄順序無關）和作者版本（`data/raw_manifest_reference.csv`），並列出不同的月份，請把這段一起回報。API 每次回傳的紀錄順序可能不同。2026-12-04 之前的版本會受順序影響（同一筆異動有好幾份、有些份沒有球員欄位，程式只留第一份）；現在已改成「優先保留有球員欄位的那份」，結果與順序無關。2026-12-04 重新下載時，2026 年 9 月、11 月兩個檔案被 MLB 事後改過（新增 46 筆、刪除 1 筆、修改 4 筆，都是 9 月底和 11 月的一般異動），雜湊比對有抓到，但不影響任何關鍵數字。

## 流程

```
src/fetch.py               擷取異動（節流 1 秒、指數退避重試、逐月快取、logs/fetch.log 紀錄）→ data/raw/
src/classify_a.py          分類器 A：規則式辨識傷兵事件、去重、補回缺漏的球員 ID → il_events_a.csv
src/classify_b.py          分類器 B：另一個 Subagent 獨立撰寫 → il_events_b.csv
src/compare_classifiers.py A／B 逐筆比對 → outputs/classifier_agreement.md
src/build_stints.py        把事件串成傷兵期（規則 R1–R8）→ il_stints_raw.csv、il_stints_unrefined.csv
src/fetch_gamelogs.py      擷取需要校正的球員-球季出賽紀錄（同樣四件必做事）→ data/raw/gamelogs/
src/refine_stints.py       用「登錄後第一場出賽」校正推定的結束日（規則 R9）並驗證 → il_stints.csv、outputs/gamelog_validation.md
src/analyze.py             指標、趨勢檢定、校正前後比較、5 張圖 → outputs/
tools/build_site_data.py   把 outputs/ 和各隊每季數字整理成成果網頁的資料 → assets/site_data.js，並同步到成果網頁 guide.html 的內嵌資料
src/sensitivity.py         敏感度分析：拿掉結束日不確定的傷兵期再算一次 → outputs/sensitivity_end_dates.md／.csv
src/checks.py              自動檢查（數量／極端值／缺漏／雜湊比對）→ outputs/checks_report.md
src/sample_for_verification.py  抽樣核對表（已凍結的 10 筆）→ outputs/verification_sample.csv
```

## 資料夾

```
├── README.md
├── requirements.txt          套件與版本（pip freeze）
├── run_all.py                一鍵重跑
├── .claude/settings.json     Claude Code Hook 設定（見 docs/06）
├── tools/guard_commit.py     Hook：阻擋把原始資料與 .env 加進 git
├── src/                      程式
├── data/
│   ├── README.md             原始資料怎麼取得、為什麼不附
│   ├── raw_manifest_reference.csv  作者下載時每個異動檔的 SHA-256
│   ├── gamelog_manifest.csv  出賽紀錄檔的 SHA-256
│   ├── verification_sample_ids.csv  人工核對的 10 筆（凍結）
│   └── sample/               （不附原始資料，見 data/README.md）
├── outputs/                  圖表與結果（都可由程式重新產生）
└── docs/                     00 PRD（事後補寫）、01 提案 … 07 AI 揭露書
```

## 資料來源與授權

MLB Stats API（`statsapi.mlb.com`），版權屬 MLB Advanced Media, L.P.。依其版權聲明，僅限個人、非商業、非大量使用。本專案只用於課程學術研究，不重新散布原始資料。詳見 `docs/02_合規檢核.md`。
