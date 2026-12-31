# 工作紀錄

## 2026-12-31｜第 0 題：專案準備
- 讀過原始資料與說明文件：4,240 筆、16 欄；完整資料 3,658 筆；`TenYearCHD=1` 共 644 筆（15.2%）。
- 以現有資料夾 `Final test` 作為專案資料夾。
- 建立 `CLAUDE.md`、`.gitignore`、`.gitattributes`、`LOG.md`。
- `git init`，第一次 commit 並加 tag `q0`。
- git 使用者資訊原本未設定，僅在此專案（local）設定。

## 2026-12-31｜第 1 題：描述性統計報告與資料檢視
- 指令：`python scripts/make_eda_report.py`（版型 `scripts/eda_template.html`，只用標準函式庫，原始資料唯讀並先驗證 SHA-256）。
- 產出：`output/eda_report_v1.html`、`output/eda_report_v2.html`、`output/q1_findings.md`。
- v2 修正：換變數後提示框殘留、「整體」標籤與長條重疊。v1 是用修正前的版型產生，修正前的版型未另行 commit。
- 決定：只有空白與 `NA` 視為遺漏；不合理值與矛盾只標記、不修改；複查門檻為自訂。
- 驗證：在 Chrome 實際操作，結果見 `output/q1_findings.md`。

## 2026-12-31｜第 2 題：資料清理
- 指令：`python scripts/clean_data.py`。
- 產出：`QC/framingham_clean_v1.csv`、`QC/逐格修改明細_v1.csv`、`QC/可疑值保留清單_v1.csv`、`QC/資料修改紀錄.md`。
- 結果：31 格 `BPMeds` 由 NA 改 0；沒有值超出硬性範圍；完整列 3,658 → 3,687；列數不變。
- 決定：可疑值保留並列冊；統計插補延到建模階段，只用訓練資料估計。
- 驗證：程式內比對清理前後差異與逐格明細一致；原始檔 SHA-256 未變。
