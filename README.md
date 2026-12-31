# Framingham 十年冠心病風險預測

**本專案是課程作業，不可用於臨床決策。**

## 專案目的
用基線的 15 個欄位預測十年冠心病（`TenYearCHD`），依序完成描述性統計、資料清理、用 autoresearch 改進模型，以及最終互動網頁報告。

網站：<https://samuel-134679.github.io/framingham-chd/>（2026-12-31 由 Claude Code 以 Chrome 開啟確認；線上版**使用者未驗證**）

## 資料
| 項目 | 內容 |
|---|---|
| 來源 | <https://raw.githubusercontent.com/GauravPadawe/Framingham-Heart-Study/43cda49873de043c4f155e7cde17d6be9a196d0a/framingham.csv> |
| 筆數 | 4,240 筆、16 欄 |
| 檔案 | `data/framingham.csv`（與 `data.framingham.csv.csv` 相同） |
| SHA-256 | `2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018` |
| 授權 | **未驗證** |

上面的 SHA-256 是本專案內檔案的值；它與來源網址上的檔案是否逐位元組相同，**未驗證**。欄位定義見 `FraminghamHeartStudy-description.pdf`。

## 主要結果
| 指標 | 值 |
|---|---|
| 基準 logistic regression，5-fold CV AUC | 0.7246 |
| 最終模型（L1 logistic regression），5-fold CV AUC | 0.7289 |
| 最終模型，test AUC（95% CI） | **0.7196（0.6727–0.7652）** |

- CV 的差距小於折間標準差，不能認定最終模型比基準好。
- 對外應報告 test AUC，不是 CV AUC。
- 預測機率的校準未驗證，不能當成個人風險。
- 只做單次切分、沒有外部驗證。

## 重跑方式
需要 Python 3.12（開發時使用 Anaconda 的 3.12.7），套件版本見 `requirements.txt`。在全新環境安裝 `requirements.txt` **未驗證**。以下指令都在專案根目錄執行。

```bash
python scripts/make_eda_report.py      # 第 1 題：另存新版 output/eda_report_vN.html
python scripts/clean_data.py           # 第 2 題：另存新版 QC/framingham_clean_vN.csv
python evaluate.py                     # 第 3 題：train 上的 5-fold CV AUC
python scripts/make_final_report.py    # 第 4 題：覆寫 docs/index.html 與 docs/q1.html
python scripts/check_final_report.py   # 第 4 題：檢查網頁
```

以下兩支程式**在本專案現狀下不會重新執行**，這是刻意的：

- `split_data.py`：`split/` 資料夾已存在時會以錯誤停止，避免重新切分。
- `final_test.py`：`output/q3_test_result.txt` 已存在時會停止，避免 test set 重複評分。

注意事項：

- `make_final_report.py` 固定讀取 `QC/framingham_clean_v1.csv`、`QC/逐格修改明細_v1.csv` 和 `output/eda_report_v2.html`，重跑前兩題產生的新版本不會自動套用。
- `make_final_report.py` 為了畫 ROC 曲線，會用鎖定的 `model.py` 重算 test 預測，AUC 與紀錄不符就停止。
- 網頁內的程式連結指向 tag `q4-report`。改動產生程式後，行號會和該 tag 不一致。

## 資料夾用途
| 路徑 | 用途 |
|---|---|
| `data/` | 原始資料複本（不可修改） |
| `scripts/` | 產生與檢查報告、清理資料的程式 |
| `QC/` | 清理後資料、修改明細與紀錄 |
| `split/` | 固定的 train／test 切分 |
| `autoresearch/` | 第 3 題每輪紀錄 |
| `output/` | 第 1、3 題的報告與 test 結果 |
| `docs/` | 網站（最終報告與第 1 題報告） |
| `logs/` | 執行紀錄（`LOG.md` 是舊紀錄） |

根目錄另有 `answers.md`（各題作答）、`model.py`（模型）、`evaluate.py`（評分，寫好後不可修改）和 `CLAUDE.md`（專案規則）。
