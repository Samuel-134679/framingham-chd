"""第 2 題：資料清理（只用 Python 標準函式庫）。

用法：python scripts/clean_data.py
原始資料唯讀；輸出到 QC/，每次執行另存新版本，不覆蓋舊版。

規則
  R1 邏輯推導：BPMeds 遺漏且 prevalentHyp=0 → BPMeds=0。
     說明檔定義「接受治療者即視為高血壓」，故非高血壓者不可能正在服降壓藥。
  R2 硬性範圍：超出 HARD 所列「生理上幾乎不可能」的值 → NA。
  其他遺漏值保留 NA（不做統計插補）；超出複查門檻或欄位矛盾者保留原值並列冊。
"""
import csv
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data.framingham.csv.csv"
QC = ROOT / "QC"
EXPECTED_SHA = "2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018"

# 欄位: (下限, 上限)。超出者視為不可能的值。
HARD = {"age": (18, 120), "cigsPerDay": (0, 100), "totChol": (50, 1000),
        "sysBP": (60, 320), "diaBP": (30, 200), "BMI": (10, 80),
        "heartRate": (25, 250), "glucose": (20, 1000)}
# 欄位: (下限, 上限, 保留理由)。與第 1 題報告的複查門檻相同。
REVIEW = {
    "age": (18, 100, "年齡"),
    "cigsPerDay": (0, 60, "每天 70 支（3.5 包）雖罕見但可能，且 currentSmoker=1"),
    "totChol": (100, 600, "極高膽固醇可見於家族性高膽固醇血症；僅憑單一數值無法認定輸入錯誤"),
    "sysBP": (80, 250, "高血壓急症可達此值；同列 diaBP 也偏高、prevalentHyp=1，彼此吻合"),
    "diaBP": (40, 130, "重度高血壓可達此值"),
    "BMI": (15, 50, "重度肥胖可達此值"),
    "heartRate": (40, 130, "心搏過速（如心房顫動）可達此值"),
    "glucose": (50, 300, "低值可能為低血糖；高於 300 者皆為 diabetes=1，可能是控制不良"),
}
CONSISTENCY = [
    ("吸菸者 cigsPerDay 遺漏", "cigsPerDay",
     lambda g: g("currentSmoker") == 1 and g("cigsPerDay") is None,
     "是吸菸者，不可補 0；保留 NA"),
    ("diabetes=0 但 glucose≥126", "diabetes",
     lambda g: g("diabetes") == 0 and (g("glucose") or 0) >= 126,
     "不知是否空腹血糖，無法據以改診斷；保留"),
    ("diabetes=1 但 glucose<100", "glucose",
     lambda g: g("diabetes") == 1 and g("glucose") is not None and g("glucose") < 100,
     "可能是治療後的血糖；保留"),
    ("prevalentHyp=0 但血壓≥140/90", "prevalentHyp",
     lambda g: g("prevalentHyp") == 0 and (g("sysBP") >= 140 or g("diaBP") >= 90),
     "本資料的高血壓定義不明，單次量測不足以改診斷；保留"),
    ("prevalentHyp=1 但血壓<140/90 且未用藥", "prevalentHyp",
     lambda g: g("prevalentHyp") == 1 and g("sysBP") < 140 and g("diaBP") < 90 and g("BPMeds") == 0,
     "認定可能依據其他量測或病史；保留"),
]


def num(v):
    return None if v in ("", "NA") else float(v)


def write_new(path, header, rows):
    with path.open("x", encoding="utf-8-sig" if "明細" in path.name or "清單" in path.name else "utf-8",
                   newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    sha = hashlib.sha256(DATA.read_bytes()).hexdigest()
    if sha != EXPECTED_SHA:
        raise SystemExit(f"原始資料的 SHA-256 不符，停止清理：{sha}")
    with DATA.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        cols = next(reader)
        raw = list(reader)

    clean = [r[:] for r in raw]
    changes, flags = [], []
    for i, row in enumerate(clean):
        line = i + 2  # CSV 列號（第 1 列為欄名）
        g = lambda c: num(row[cols.index(c)])

        def change(col, new, rule, why):
            j = cols.index(col)
            changes.append([line, col, row[j], new, rule, why])
            row[j] = new

        if g("BPMeds") is None and g("prevalentHyp") == 0:
            change("BPMeds", "0", "R1", "prevalentHyp=0，依定義不可能正在服降壓藥")
        for col, (lo, hi) in HARD.items():
            v = g(col)
            if v is not None and not lo <= v <= hi:
                change(col, "NA", "R2", f"超出可能範圍 {lo}–{hi}")

        for col, (lo, hi, why) in REVIEW.items():
            v = g(col)
            if v is not None and not lo <= v <= hi:
                flags.append([line, col, row[cols.index(col)], f"超出複查門檻 {lo}–{hi}", "保留", why])
        for name, col, test, why in CONSISTENCY:
            if test(g):
                flags.append([line, col, row[cols.index(col)], name, "保留", why])

    # 驗證：清理前後的差異必須與修改明細逐格一致
    diff = {(i + 2, cols[j], a, b) for i, (x, y) in enumerate(zip(raw, clean))
            for j, (a, b) in enumerate(zip(x, y)) if a != b}
    assert len(raw) == len(clean)
    assert diff == {tuple(c[:4]) for c in changes} and len(diff) == len(changes)

    QC.mkdir(exist_ok=True)
    used = [int(m.group(1)) for p in QC.glob("framingham_clean_v*.csv")
            if (m := re.fullmatch(r"framingham_clean_v(\d+)\.csv", p.name))]
    v = max(used, default=0) + 1
    out = QC / f"framingham_clean_v{v}.csv"
    write_new(out, cols, clean)
    write_new(QC / f"逐格修改明細_v{v}.csv",
              ["CSV列號", "欄位", "原值", "新值", "規則", "理由"], changes)
    write_new(QC / f"可疑值保留清單_v{v}.csv",
              ["CSV列號", "欄位", "值", "問題", "處置", "理由"], flags)

    complete = lambda t: sum(all(x not in ("", "NA") for x in r) for r in t)
    missing = lambda t, j: sum(r[j] in ("", "NA") for r in t)
    print(f"版本 v{v}：{out.name}")
    print(f"列數 {len(raw)} → {len(clean)}；完整列 {complete(raw)} → {complete(clean)}")
    print(f"修改 {len(changes)} 格；保留並列冊 {len(flags)} 項")
    for j, c in enumerate(cols):
        if missing(raw, j):
            print(f"  遺漏 {c}: {missing(raw, j)} → {missing(clean, j)}")
    by = {}
    for f_ in flags:
        by[f_[3]] = by.get(f_[3], 0) + 1
    for k, n in by.items():
        print(f"  列冊 {k}: {n}")
    print("清理後 SHA-256", hashlib.sha256(out.read_bytes()).hexdigest())
    print("原始 SHA-256", hashlib.sha256(DATA.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
