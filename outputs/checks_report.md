# 自動檢查報告

[checks] 事件 17,650｜傷兵期 8,636｜硬性錯誤 0｜提醒 5

## 硬性錯誤（必須為 0）

- 無

## 提醒（需人工判斷）

- 所有原始檔內容與作者版本一致（content_sha256）
- 傷兵期超過 400 天：16 筆（多為長期手術復健，或結束日是推定的；季內天數已截斷）
- 傷兵期 0 天（同日登錄又啟用）：6 筆
- 傷兵期未註明傷病部位比例 11.1%
- 傷兵期結束日來源（校正後）：activated 77.7%、inferred_kept 19.1%、first_game 3.1%、open 0.0%、inferred_no_gamelog 0.0%

## 各季新傷兵期數

|   season |   stints |
|---------:|---------:|
|     2016 |      533 |
|     2017 |      676 |
|     2018 |      720 |
|     2019 |      708 |
|     2020 |      506 |
|     2021 |     1205 |
|     2022 |      970 |
|     2023 |      845 |
|     2024 |      769 |
|     2025 |      810 |
|     2026 |      839 |

## 最長的 5 個傷兵期（請人工確認）

| person_name    | team_name        | start      | end        | end_method          |   duration_days | injury_text                        |
|:---------------|:-----------------|:-----------|:-----------|:--------------------|----------------:|:-----------------------------------|
| Chris Archer   | Tampa Bay Rays   | 2013-06-03 | 2018-07-09 | inferred_no_gamelog |            1862 | Left abdominal strain              |
| Robbie Erlin   | San Diego Padres | 2017-03-30 | 2019-04-11 | inferred_kept       |             742 | Recovering from Tommy John surgery |
| Will Banfield  | Miami Marlins    | 2020-07-06 | 2022-03-28 | inferred_kept       |             630 | nan                                |
| Pablo Sandoval | Boston Red Sox   | 2015-04-11 | 2016-11-03 | activated           |             572 | Left Shoulder Strain               |
| Austin Adams   | San Diego Padres | 2021-04-14 | 2022-11-07 | activated           |             572 | Right forearm strain               |