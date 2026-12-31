"""第 1 題：由原始資料產生互動式描述性統計報告（只用 Python 標準函式庫）。

用法：python scripts/make_eda_report.py
原始資料唯讀；每次執行另存新版 output/eda_report_vN.html，不覆蓋舊版。
"""
import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data.framingham.csv.csv"
OUT = ROOT / "output"
TEMPLATE = Path(__file__).with_name("eda_template.html")
EXPECTED_SHA = "2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    data_sha = sha(DATA)
    if data_sha != EXPECTED_SHA:
        raise SystemExit(f"原始資料的 SHA-256 不符，停止產生報告：{data_sha}")

    with DATA.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        cols = next(reader)
        raw = list(reader)

    # 只有空白與 "NA" 視為遺漏；其他無法轉成數字的內容會直接報錯
    rows = [[None if v.strip() in ("", "NA") else float(v) for v in r] for r in raw]
    tokens = {}
    for r in raw:
        for v in r:
            if v.strip() in ("", "NA"):
                tokens[v] = tokens.get(v, 0) + 1

    OUT.mkdir(exist_ok=True)
    used = [int(m.group(1)) for p in OUT.glob("eda_report_v*.html")
            if (m := re.fullmatch(r"eda_report_v(\d+)\.html", p.name))]
    version = max(used, default=0) + 1

    payload = {
        "cols": cols,
        "rows": rows,
        "meta": {
            "version": version,
            "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
            "dataFile": DATA.name,
            "dataSha": data_sha,
            "scriptSha": sha(Path(__file__)),
            "templateSha": sha(TEMPLATE),
            "missingTokens": tokens,
            "duplicates": len(raw) - len(set(map(tuple, raw))),
        },
    }
    html = TEMPLATE.read_text(encoding="utf-8").replace(
        "__PAYLOAD__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    out = OUT / f"eda_report_v{version}.html"
    with out.open("x", encoding="utf-8") as f:  # "x"：檔案已存在就失敗
        f.write(html)
    print(out)


if __name__ == "__main__":
    main()
