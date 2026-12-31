# 專案：Framingham Heart Study 十年冠心病風險分析

## 資料
- `data.framingham.csv.csv`：原始資料，4,240 筆、16 欄。反應變數 `TenYearCHD`（0/1）。
- `FraminghamHeartStudy-description.pdf`：欄位說明（PDF 寫 `BPmeds`，資料欄名為 `BPMeds`）。

## 規則

### 1. 不改原始資料
- 絕對不可修改、覆寫、更名、移動或刪除上述兩個原始檔案。
- 清理、補值、轉換一律用程式讀取原始檔，結果另存到 `output/`。
- 原始檔的 SHA-256（用 `sha256sum` 驗證）：
  - `data.framingham.csv.csv`：`2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018`
  - `FraminghamHeartStudy-description.pdf`：`96d695d8f522a742767005a9a15b9e1347f2fb4008e388ce0e8d58ae8d36ebad`

### 2. 留紀錄
- 每完成一個步驟，就在 `LOG.md` 追加一筆：日期、做了什麼、使用的指令或程式、結果、重要決定與理由。
- 紀錄只追加，不刪改舊內容；有錯就另寫一筆更正。
- 分析結果必須能由存下來的程式重現。
- 每個步驟完成後做一次 git commit。

### 3. 版控
- `.env`、金鑰、密碼等機密不可進版控。
- commit 前先用 `git status` 確認內容。

## 語言
- 用繁體中文回覆與撰寫紀錄。
