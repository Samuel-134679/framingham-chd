"""檢查 docs/index.html：數字與來源一致、圖表三項說明齊全、連結的檔案與行號正確。

用法：python scripts/check_final_report.py [網頁路徑]
刻意不匯入 make_final_report.py，數字由來源檔獨立重算。任何一項失敗即以代碼 1 結束。
"""
import ast
import csv
import hashlib
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
REPO = "https://github.com/Samuel-134679/framingham-chd/blob/q4-report/"
# 圖表 id → 應指向的函式
FIGURES = {"fig-missing": "chart_missing", "fig-suspicious": "chart_suspicious",
           "fig-compare": "chart_compare", "fig-changes": "chart_changes",
           "fig-iterations": "chart_iterations", "fig-metrics": "chart_metrics",
           "fig-roc": "chart_roc", "fig-cvtest": "chart_cv_test"}


def read_csv(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class Page(HTMLParser):
    """收集圖表、說明文字、連結、標記數字與圖形資料。"""

    def __init__(self):
        super().__init__()
        self.figs, self.fig, self.cap = {}, None, None
        self.keys, self.key, self.marks, self.links, self.resources = [], None, [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "figure":
            self.fig = a["id"]
            self.figs[self.fig] = {"prog": "", "how": "", "concl": "", "links": []}
        if tag == "p" and a.get("class") in ("prog", "how", "concl") and self.fig:
            self.cap = a["class"]
        if tag == "span" and "data-k" in a:
            self.key = [a["data-k"], ""]
        if "data-mark" in a:
            self.marks.append(a)
        if tag == "a" and "href" in a:
            self.links.append(a)
            if self.fig and a.get("class") == "src":
                self.figs[self.fig]["links"].append(a)
        if "src" in a or (tag == "link" and "href" in a):
            self.resources.append(a.get("src") or a.get("href"))

    def handle_endtag(self, tag):
        if tag == "figure":
            self.fig = None
        if tag == "p":
            self.cap = None
        if tag == "span" and self.key:
            self.keys.append(tuple(self.key))
            self.key = None

    def handle_data(self, data):
        if self.key:
            self.key[1] += data
        if self.cap and self.fig:
            self.figs[self.fig][self.cap] += data


def expected_values():
    """從來源檔獨立重算網頁上標記的數字。"""
    a, c = read_csv("data/framingham.csv"), read_csv("QC/framingham_clean_v1.csv")
    full = lambda t: sum("NA" not in r.values() for r in t)
    cells = lambda t: sum(v == "NA" for r in t for v in r.values())
    e = {"miss_cells": cells(a), "miss_after": cells(c), "miss_rows": len(a) - full(a),
         "miss_glucose": sum(r["glucose"] == "NA" for r in a), "rows_before": len(a), "rows_after": len(c),
         "full_before": full(a), "full_after": full(c),
         "n_changes": sum(x[k] != y[k] for x, y in zip(a, c) for k in x),
         "data_sha": hashlib.sha256((ROOT / "data.framingham.csv.csv").read_bytes()).hexdigest()}
    for k in a[0]:
        e[f"b_{k}"] = sum(r[k] == "NA" for r in a)
        e[f"a_{k}"] = sum(r[k] == "NA" for r in c)
    bounds = {"age": (18, 100), "cigsPerDay": (0, 60), "totChol": (100, 600), "sysBP": (80, 250),
              "diaBP": (40, 130), "BMI": (15, 50), "heartRate": (40, 130), "glucose": (50, 300)}
    for k, (lo, hi) in bounds.items():
        e[f"range_{k}"] = sum(r[k] != "NA" and not lo <= float(r[k]) <= hi for r in a)
    f = lambda r, k: None if r[k] == "NA" else float(r[k])
    high = lambda r: f(r, "sysBP") >= 140 or f(r, "diaBP") >= 90
    e["cig_missing"] = sum(r["currentSmoker"] == "1" and r["cigsPerDay"] == "NA" for r in a)
    e["dm0_high"] = sum(r["diabetes"] == "0" and (f(r, "glucose") or 0) >= 126 for r in a)
    e["dm1_low"] = sum(r["diabetes"] == "1" and r["glucose"] != "NA" and f(r, "glucose") < 100 for r in a)
    e["hyp0_high"] = sum(r["prevalentHyp"] == "0" and high(r) for r in a)
    e["hyp1_low"] = sum(r["prevalentHyp"] == "1" and not high(r) and f(r, "BPMeds") == 0 for r in a)

    tsv = (ROOT / "autoresearch/loop-261231-q3/results.tsv").read_text(encoding="utf-8").splitlines()[2:]
    its = [ln.split("\t") for ln in tsv]
    base = float(its[0][3])
    best = max(float(r[3]) for r in its if r[7] in ("baseline", "keep"))
    e.update(cv_base=f"{base:.4f}", cv_best=f"{best:.4f}", cv_gain=f"{best - base:.4f}")

    res = (ROOT / "output/q3_test_result.txt").read_text(encoding="utf-8")
    n, pos, auc, lo, hi = re.search(
        r"n=(\d+), CHD=1: (\d+)\s+AUC=([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", res).groups()
    e.update(test_n=n, test_pos=pos, test_auc=auc, ci_lo=lo, ci_hi=hi)
    return {k: str(v) for k, v in e.items()}, its, a


def fold_sd():
    """用 evaluate.py 的輸出取得最終模型的折間標準差與平均。"""
    out = subprocess.run([sys.executable, "-B", str(ROOT / "evaluate.py")], capture_output=True,
                         text=True, check=True, cwd=ROOT).stdout.split("\n")
    return re.search(r"sd=([\d.]+)", out[0]).group(1), float(out[1])


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/index.html"
    html = path.read_text(encoding="utf-8")
    page = Page()
    page.feed(html)
    errors, passed = [], []

    def check(ok, message):
        (passed if ok else errors).append(message)

    # 1. 數字
    exp, its, data = expected_values()
    sd, mean = fold_sd()
    exp["fold_sd"] = sd
    check(f"{mean:.4f}" == exp["cv_best"], f"evaluate.py 重算的 CV {mean:.4f} = 紀錄最佳值")
    for key, value in page.keys:
        check(exp.get(key) == value, f"數字 {key}：網頁 {value}／來源 {exp.get(key)}")
    for need in ("cv_base", "cv_best", "test_auc", "ci_lo", "ci_hi", "n_changes", "full_after"):
        check(any(k == need for k, _ in page.keys), f"網頁有標示 {need}")

    marks = lambda kind: [m for m in page.marks if m["data-mark"] == kind]
    check(all(int(m["data-v"]) == int(exp["b_" + m["data-name"]]) for m in marks("miss"))
          and len(marks("miss")) == 7, "缺值圖 7 條長度值與資料一致")
    group_ok = True
    variables = [k for k in data[0] if k != "TenYearCHD"]
    for var in variables:
        for g in "01":
            drawn = sum(int(m["data-v"]) for m in marks("group") if m["data-var"] == var and m["data-g"] == g)
            group_ok &= drawn == sum(r[var] != "NA" and r["TenYearCHD"] == g for r in data)
    check(group_ok, f"分組圖 {len(variables)} 個變項的人數加總與資料一致")
    drawn = [(m["data-i"], m["data-v"], m["data-st"]) for m in marks("iter")]
    source = [(r[0], "" if r[7] == "crash" else f"{float(r[3]):.4f}", r[7]) for r in its]
    check(drawn == source, f"各輪圖 {len(drawn)} 點的分數與狀態和 results.tsv 一致")
    check([m["data-v"] for m in marks("cvtest")] == [exp["cv_base"], exp["cv_best"], exp["test_auc"]],
          "CV／test 比較圖三個值一致")
    roc = marks("roc")
    if roc:
        pts = [tuple(map(float, p.split(","))) for p in roc[0]["points"].split()]
        xy = [((x - 60) / 360, (380 - y) / 360) for x, y in pts]
        area = sum((x2 - x1) * (y1 + y2) / 2 for (x1, y1), (x2, y2) in zip(xy, xy[1:]))
        check(f"{area:.4f}" == exp["test_auc"], f"由 ROC 座標算出的面積 {area:.4f} = test AUC")
    else:
        check(False, "找不到 ROC 曲線")

    # 2. 圖表三項說明
    wanted = dict(FIGURES, **{f"fig-group-{v}": "chart_group" for v in variables})
    check(set(page.figs) == set(wanted), f"圖表共 {len(page.figs)} 個，id 與預期一致")
    for fid, fig in page.figs.items():
        ok = all(len(fig[k].split("：", 1)[-1].strip()) > 5 for k in ("prog", "how", "concl"))
        check(ok and len(fig["links"]) == 1, f"{fid}：產生程式／怎麼看／結論齊全")

    # 3. 連結的檔案與行號
    for fid, fig in page.figs.items():
        for link in fig["links"]:
            m = re.fullmatch(re.escape(REPO) + r"(.+)#L(\d+)-L(\d+)", link["href"])
            if not m:
                check(False, f"{fid}：連結格式錯誤 {link['href']}")
                continue
            file, start, end = ROOT / m[1], int(m[2]), int(m[3])
            if not file.is_file():
                check(False, f"{fid}：找不到檔案 {m[1]}")
                continue
            spans = {n.name: (n.lineno, n.end_lineno) for n in ast.parse(file.read_text(encoding="utf-8")).body
                     if isinstance(n, ast.FunctionDef)}
            check(spans.get(wanted.get(fid)) == (start, end),
                  f"{fid}：{m[1]} L{start}-L{end} = 函式 {wanted.get(fid)}")

    # 4. 其他
    check(not page.resources and "@import" not in html and "url(" not in html, "沒有外部資源（可離線開啟）")
    others = [a["href"] for a in page.links if a.get("class") != "src"]
    check(others == ["q1.html"], "其他連結只有 q1.html")
    check((ROOT / "docs/q1.html").read_bytes() == (ROOT / "output/eda_report_v2.html").read_bytes(),
          "docs/q1.html 與 output/eda_report_v2.html 位元組相同")
    check('name="viewport"' in html and 'lang="zh-Hant"' in html, "有手機 viewport 與繁體中文標示")
    for phrase in ("不能認定比基準好", "不是 CV AUC", "不能當成個人風險", "不可用於臨床決策"):
        check(phrase in html, f"有寫明「{phrase}」")

    for e in errors:
        print("失敗：", e)
    print(f"通過 {len(passed)} 項，失敗 {len(errors)} 項")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
