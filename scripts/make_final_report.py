"""第 4 題：產生最終互動網頁報告 docs/index.html（單一檔案、可離線開啟、可重跑）。

用法（專案根目錄）：
    python scripts/make_final_report.py

所有數字都從既有輸出讀取或由程式計算。不重新切分資料、不執行 final_test.py。
ROC 曲線需要 test 預測值：用已鎖定的 model.py 在 split/train.csv 訓練後重算，只用於畫圖。
"""
import csv
import hashlib
import inspect
import json
import re
import statistics
import sys
from datetime import datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
sys.dont_write_bytecode = True

import pandas as pd  # noqa: E402
from sklearn.metrics import roc_auc_score, roc_curve  # noqa: E402
from sklearn.model_selection import StratifiedKFold, cross_val_score  # noqa: E402

from clean_data import CONSISTENCY, REVIEW, num  # noqa: E402
from model import build_model  # noqa: E402

REPO = "https://github.com/Samuel-134679/framingham-chd/blob/q4-report/"
EXPECTED_SHA = "2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018"
TARGET = "TenYearCHD"


def read_csv(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def K(key, text):
    """標記可由檢查程式核對的數字。"""
    return f'<span data-k="{key}">{text}</span>'


def source_link(func):
    """由函式原始碼自動計算行號，組成固定 tag 的 GitHub 連結。"""
    lines, start = inspect.getsourcelines(func)
    end = start + len(lines) - 1
    path = Path(inspect.getsourcefile(func)).resolve().relative_to(ROOT).as_posix()
    return (f'<a class="src" data-fn="{func.__name__}" href="{REPO}{path}#L{start}-L{end}">'
            f"{path} 第 {start}–{end} 行</a>")


def figure(fid, title, func, body, how, conclusion):
    return (f'<figure id="{fid}"><h3>{title}</h3>{body}<figcaption>'
            f'<p class="prog"><b>產生程式：</b>{source_link(func)}</p>'
            f'<p class="how"><b>怎麼看：</b>{how}</p>'
            f'<p class="concl"><b>結論：</b>{conclusion}</p></figcaption></figure>')


def table(head, rows):
    th = "".join(f"<th>{h}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def svg(w, h, inner, label):
    return (f'<div class="scroll"><svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">'
            f"{inner}</svg></div>")


def text(x, y, s, anchor="middle", cls=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" class="{cls}">{escape(str(s))}</text>'


def y_grid(x0, x1, y_of, ticks, fmt):
    return "".join(f'<line class="grid" x1="{x0}" x2="{x1}" y1="{y_of(t):.1f}" y2="{y_of(t):.1f}"/>'
                   + text(x0 - 6, y_of(t) + 4, fmt(t), "end") for t in ticks)


# ───────── 第一章：資料檢視 ─────────
def chart_missing(rows):
    n = len(rows)
    miss = {c: sum(r[c] == "NA" for r in rows) for c in rows[0]}
    items = sorted(((c, m) for c, m in miss.items() if m), key=lambda x: -x[1])
    top = items[0][1]
    inner = ""
    for i, (c, m) in enumerate(items):
        y = 8 + i * 30
        w = 380 * m / top
        inner += text(110, y + 15, c, "end")
        inner += (f'<rect class="s0" data-mark="miss" data-name="{c}" data-v="{m}" x="118" y="{y}" '
                  f'width="{w:.1f}" height="20" rx="3" data-tip="{c}：{m} 筆（{m / n:.1%}）"/>')
        inner += text(124 + w, y + 15, f"{m}（{m / n:.1%}）", "start")
    total = sum(miss.values())
    bad_rows = sum(any(v == "NA" for v in r.values()) for r in rows)
    concl = (f"共 {K('miss_cells', total)} 格遺漏，分布在 {K('miss_rows', bad_rows)} 列；"
             f"{items[0][0]} 最多（{K('miss_glucose', items[0][1])} 筆）。")
    body = svg(640, 16 + 30 * len(items), inner, "各欄遺漏筆數")
    return body, "每條長度是該欄寫成 NA 的筆數，括號是占全部資料列的比例。沒列出的欄位沒有遺漏。", concl


def chart_suspicious(rows):
    out = []
    for col, (lo, hi, why) in REVIEW.items():
        n = sum(r[col] != "NA" and not lo <= float(r[col]) <= hi for r in rows)
        out.append([f"{col} 超出 {lo}–{hi}", K(f"range_{col}", n), why])
    keys = ["cig_missing", "dm0_high", "dm1_low", "hyp0_high", "hyp1_low"]
    counts = {}
    for key, (name, _, test, why) in zip(keys, CONSISTENCY):
        counts[key] = sum(bool(test(lambda c, r=r: num(r[c]))) for r in rows)
        out.append([escape(name), K(key, counts[key]), why])
    concl = (f"沒有出現生理上明顯不可能而必須刪除的值；最多的矛盾是「未標高血壓但血壓 ≥140/90」"
             f"（{K('hyp0_high', counts['hyp0_high'])} 筆）。這些值只能列為可疑，無法判定哪一欄錯。")
    how = "每列是一條檢查規則與符合的筆數。上下限是本專案自訂的複查門檻，不是臨床標準；同一列資料可能符合多條。"
    return table(["檢查項目", "筆數", "說明（清理時的處置理由）"], out), how, concl


def group_bins(values):
    uniq = sorted(set(values))
    if len(uniq) <= 5:
        return [(f"{u:g}", u, u) for u in uniq]
    lo, hi = uniq[0], uniq[-1]
    width = (hi - lo) / 12
    return [(f"{lo + i * width:.0f}", lo + i * width, lo + (i + 1) * width if i < 11 else hi + 1)
            for i in range(12)]


def chart_group(rows, col):
    pairs = [(float(r[col]), int(r[TARGET])) for r in rows if r[col] != "NA"]
    groups = [[v for v, y in pairs if y == g] for g in (0, 1)]
    bins = group_bins([v for v, _ in pairs])
    discrete = len(set(v for v, _ in pairs)) <= 5
    counts = [[sum((v == a) if discrete else (a <= v < b) for v in groups[g]) for g in (0, 1)]
              for _, a, b in bins]
    share = [[100 * c[g] / len(groups[g]) for g in (0, 1)] for c in counts]
    top = max(max(s) for s in share)
    top = (int(top / 10) + 1) * 10
    y_of = lambda v: 20 + 230 * (1 - v / top)
    inner = y_grid(48, 630, y_of, range(0, top + 1, 10 if top <= 50 else 20), lambda t: f"{t}%")
    gw = 582 / len(bins)
    bw = min(34, gw * 0.4)
    for i, ((label, a, b), s, c) in enumerate(zip(bins, share, counts)):
        cx = 48 + gw * (i + 0.5)
        rng = label if discrete else f"{a:.1f}–{b:.1f}"
        for g in (0, 1):
            h = 250 - y_of(s[g])
            inner += (f'<rect class="s{g}" data-mark="group" data-var="{col}" data-g="{g}" data-v="{c[g]}" '
                      f'x="{cx - bw - 1 + g * (bw + 2):.1f}" y="{y_of(s[g]):.1f}" width="{bw:.1f}" height="{h:.1f}" '
                      f'data-tip="{col} {rng}&#10;{TARGET}={g}：{c[g]} 人（組內 {s[g]:.1f}%）"/>')
        inner += text(cx, 268, label)
    inner += text(339, 288, col if discrete else f"{col}（各區間起點）")
    legend = (f'<p class="legend"><i class="s0"></i>{TARGET}=0（n={len(groups[0])}）'
              f'<i class="s1"></i>{TARGET}=1（n={len(groups[1])}）</p>')
    if set(v for v, _ in pairs) == {0.0, 1.0}:
        rate = [100 * sum(y for v, y in pairs if v == x) / sum(v == x for v, _ in pairs) for x in (0, 1)]
        concl = (f"{col}=1 的人，十年冠心病比例為 {rate[1]:.1f}%；{col}=0 為 {rate[0]:.1f}%。"
                 "這是未校正其他變項的粗略比較。")
    else:
        med = [statistics.median(groups[g]) for g in (0, 1)]
        how_diff = "較高" if med[1] > med[0] else "較低" if med[1] < med[0] else "相同"
        concl = (f"{col} 的中位數：發病組 {med[1]:g}、未發病組 {med[0]:g}，發病組{how_diff}。"
                 "這是未校正其他變項的粗略比較。")
    how = (f"藍色與橘色各自加總為 100%，比較的是兩組的分布形狀，不是人數。遺漏 {len(rows) - len(pairs)} 筆未畫入。"
           "點一下或滑過長條可看人數。")
    return legend + svg(640, 296, inner, f"{col} 依 {TARGET} 分組"), how, concl


# ───────── 第二章：清理前後 ─────────
def chart_compare(before, after):
    full = lambda t: sum("NA" not in r.values() for r in t)
    cells = lambda t: sum(v == "NA" for r in t for v in r.values())
    bp = lambda t: sum(r["BPMeds"] == "NA" for r in t)
    rows = [["總列數", K("rows_before", len(before)), K("rows_after", len(after))],
            ["完整列數", K("full_before", full(before)), K("full_after", full(after))],
            ["缺值格數（全部）", K("miss_cells", cells(before)), K("miss_after", cells(after))]]
    for c in before[0]:
        m = [sum(r[c] == "NA" for r in t) for t in (before, after)]
        if m[0]:
            rows.append([f"缺值：{c}", K(f"b_{c}", m[0]), K(f"a_{c}", m[1])])
    concl = (f"列數不變，完整列由 {K('full_before', full(before))} 增為 {K('full_after', full(after))}；"
             f"只有 BPMeds 的缺值減少（{K('b_BPMeds', bp(before))} → {K('a_BPMeds', bp(after))}）。")
    how = "左欄是 data/framingham.csv，右欄是 QC/framingham_clean_v1.csv。完整列指 16 欄都沒有缺值。"
    return table(["項目", "清理前", "清理後"], rows), how, concl


def chart_changes(changes):
    rows = [[c["CSV列號"], c["欄位"], c["原值"], c["新值"], escape(c["理由"])] for c in changes]
    reasons = (
        "<ul><li><b>改了什麼：</b>BPMeds 缺值且 prevalentHyp=0 的列，BPMeds 改為 0。</li>"
        "<li><b>理由：</b>說明檔定義「接受治療者即視為高血壓」，因此非高血壓者不可能正在服降壓藥。"
        "這是逐列依定義推導，沒有用到其他列估計數值。</li>"
        "<li><b>其他缺值保留：</b>吸菸者的 cigsPerDay 不能補 0；glucose 等無法由其他欄位確定。</li>"
        "<li><b>為什麼不先做統計插補：</b>插補值要由資料估計。若在切分前用全部資料估計，test set 的資訊會滲入訓練，"
        "造成資料洩漏、分數偏樂觀。所以插補放在模型 pipeline 內，只用訓練資料估計。</li></ul>")
    body = (reasons + f"<details><summary>逐格修改明細（{K('n_changes', len(changes))} 格）</summary>"
            + table(["CSV 列號", "欄位", "原值", "新值", "理由"], rows) + "</details>")
    how = "展開明細可看每一格的位置與前後值。CSV 列號含欄名列（第 1 列是欄名）。"
    concl = (f"清理只修改 {K('n_changes', len(changes))} 格，全部是 BPMeds 由 NA 改 0；"
             "沒有任何值因超出硬性範圍而改為缺值。此推導依賴說明檔一句簡略的定義。")
    return body, how, concl


# ───────── 第三章：autoresearch ─────────
def read_iterations():
    lines = (ROOT / "autoresearch/loop-261231-q3/results.tsv").read_text(encoding="utf-8").splitlines()
    head = lines[1].split("\t")
    return [dict(zip(head, ln.split("\t"))) for ln in lines[2:]]


STATUS = {"baseline": "基準", "keep": "保留", "discard": "放棄", "crash": "失敗"}


def chart_iterations(its, fold_sd):
    base = float(its[0]["metric"])
    y_of = lambda v: 20 + 250 * (1 - (v - 0.5) / 0.5)
    inner = (f'<rect class="band" x="52" y="{y_of(base + fold_sd):.1f}" width="578" '
             f'height="{y_of(base - fold_sd) - y_of(base + fold_sd):.1f}"/>')
    inner += y_grid(52, 630, y_of, [0.5, 0.6, 0.7, 0.8, 0.9, 1.0], lambda t: f"{t:.1f}")
    rows = []
    for i, it in enumerate(its):
        x = 52 + 578 * (i + 0.5) / len(its)
        st, label = it["status"], STATUS[it["status"]]
        desc = "logistic regression 基準（中位數插補、標準化）" if st == "baseline" else it["description"]
        if st == "crash":
            desc += "（修改指令漏了 import，沒有分數）"
        value = "" if st == "crash" else f"{float(it['metric']):.4f}"
        tip = escape(f"第 {it['iteration']} 輪（{label}）\n{desc}\nCV AUC {value or '無'}").replace("\n", "&#10;")
        attrs = f'data-mark="iter" data-i="{it["iteration"]}" data-v="{value}" data-st="{st}" data-tip="{tip}"'
        if st == "crash":
            inner += f'<g {attrs}><text x="{x:.1f}" y="262" text-anchor="middle" class="big">✕</text></g>'
        else:
            y = y_of(float(it["metric"]))
            cls = {"baseline": "base", "keep": "s0", "discard": "hollow"}[st]
            inner += (f'<rect class="{cls}" {attrs} x="{x - 7:.1f}" y="{y - 7:.1f}" width="14" height="14" '
                      f'rx="{7 if st != "baseline" else 2}"/>')
        inner += text(x, 288, it["iteration"]) + text(x, 304, label, cls="small")
        rows.append([it["iteration"], label, value or "—", escape(desc)])
    inner += text(341, 322, "輪次（第 0 輪為基準）")
    best = max(float(i["metric"]) for i in its if i["status"] in ("baseline", "keep"))
    legend = ('<p class="legend"><i class="base"></i>基準<i class="s0"></i>保留<i class="hollow"></i>放棄 ✕ 失敗'
              '<i class="band"></i>基準 ± 1 個折間標準差</p>')
    body = legend + svg(640, 330, inner, "各輪 CV AUC") + table(["輪", "結果", "CV AUC", "改了什麼"], rows)
    how = (f"縱軸從 0.5（等於隨機猜）到 1.0，刻意不放大微小差異。灰帶是基準上下一個折間標準差"
           f"（最終模型 5 折的標準差 {K('fold_sd', f'{fold_sd:.4f}')}）。滑過或點一下圓點可看改了什麼。")
    concl = (f"CV AUC 由基準 {K('cv_base', f'{base:.4f}')} 升到最佳 {K('cv_best', f'{best:.4f}')}，"
             f"差 {K('cv_gain', f'{best - base:.4f}')}，小於折間標準差，不能認定比基準好。")
    return body, how, concl


# ───────── 第四章：最終模型 ─────────
def read_test_result():
    s = (ROOT / "output/q3_test_result.txt").read_text(encoding="utf-8")
    n, pos = re.search(r"test n=(\d+), CHD=1: (\d+)", s).groups()
    auc, lo, hi = re.search(r"AUC=([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", s).groups()
    return {"n": int(n), "pos": int(pos), "auc": auc, "lo": lo, "hi": hi}


def predict_for_roc(expected_auc):
    """只為畫圖重算 test 預測；AUC 與紀錄不符就停止。"""
    train = pd.read_csv(ROOT / "split/train.csv")
    test = pd.read_csv(ROOT / "split/test.csv")
    model = build_model().fit(train.drop(columns=TARGET), train[TARGET])
    prob = model.predict_proba(test.drop(columns=TARGET))[:, 1]
    auc = roc_auc_score(test[TARGET], prob)
    if f"{auc:.4f}" != expected_auc:
        raise SystemExit(f"重算的 test AUC {auc:.4f} 與紀錄 {expected_auc} 不符，停止產生報告。")
    cv = cross_val_score(build_model(), train.drop(columns=TARGET), train[TARGET], scoring="roc_auc",
                         cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=42))
    return test[TARGET].to_numpy(), prob, cv


def chart_metrics(res):
    rows = [["test 筆數", K("test_n", res["n"])], ["其中 TenYearCHD=1", K("test_pos", res["pos"])],
            ["test AUC", K("test_auc", res["auc"])],
            ["95% CI（bootstrap 2,000 次）", f"{K('ci_lo', res['lo'])}–{K('ci_hi', res['hi'])}"]]
    how = "AUC 是隨機抽一位發病者與一位未發病者時，模型給發病者較高分數的機率；0.5 等於隨機猜。CI 表示抽樣的不確定性。"
    concl = (f"對外應報告 test AUC {K('test_auc', res['auc'])}（95% CI {K('ci_lo', res['lo'])}–"
             f"{K('ci_hi', res['hi'])}），不是 CV AUC。")
    return table(["項目", "值"], rows), how, concl


def chart_roc(y, prob, res):
    fpr, tpr, _ = roc_curve(y, prob)
    pts = " ".join(f"{60 + 360 * f:.3f},{380 - 360 * t:.3f}" for f, t in zip(fpr, tpr))
    inner = ""
    for t in (0, 0.25, 0.5, 0.75, 1):
        inner += (f'<line class="grid" x1="60" x2="420" y1="{380 - 360 * t}" y2="{380 - 360 * t}"/>'
                  f'<line class="grid" y1="20" y2="380" x1="{60 + 360 * t}" x2="{60 + 360 * t}"/>')
        inner += text(52, 384 - 360 * t, f"{t:g}", "end") + text(60 + 360 * t, 398, f"{t:g}")
    inner += '<line class="ref" x1="60" y1="380" x2="420" y2="20"/>'
    inner += f'<polyline class="roc" data-mark="roc" points="{pts}"/>'
    inner += text(240, 420, "偽陽性率（1 − 特異度）")
    inner += f'<text transform="translate(16 200) rotate(-90)" text-anchor="middle">真陽性率（敏感度）</text>'
    body = f'<div class="narrow">{svg(440, 430, inner, "test set ROC 曲線")}</div>'
    how = "曲線越靠左上角，區辨力越好；虛線是隨機猜。此圖的預測值是為畫圖另外重算的，模型與切分沒有改動。"
    concl = (f"曲線高於隨機線，test AUC {K('test_auc', res['auc'])}，屬中等的區辨力。"
             "ROC 只看排序，預測機率的校準未驗證，不能當成個人風險。")
    return body, how, concl


def chart_cv_test(its, fold_sd, res):
    best = max(float(i["metric"]) for i in its if i["status"] in ("baseline", "keep"))
    x_of = lambda v: 170 + 440 * (v - 0.5) / 0.5
    inner = ""
    for t in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        inner += f'<line class="grid" x1="{x_of(t)}" x2="{x_of(t)}" y1="10" y2="130"/>' + text(x_of(t), 148, f"{t:.1f}")
    items = [("基準 CV", float(its[0]["metric"]), None), ("最終 CV", best, (best - fold_sd, best + fold_sd)),
             ("最終 test", float(res["auc"]), (float(res["lo"]), float(res["hi"])))]
    for i, (name, v, err) in enumerate(items):
        y = 30 + i * 40
        inner += text(100, y + 4, name, "end") + text(160, y + 4, f"{v:.4f}", "end")
        if err:
            inner += f'<line class="err" x1="{x_of(err[0]):.1f}" x2="{x_of(err[1]):.1f}" y1="{y}" y2="{y}"/>'
        inner += (f'<circle class="{"s1" if i == 2 else "s0"}" data-mark="cvtest" data-v="{v:.4f}" '
                  f'cx="{x_of(v):.1f}" cy="{y}" r="7" data-tip="{name}：{v:.4f}"/>')
    how = "點是 AUC。最終 CV 的橫線是 ±1 個折間標準差；test 的橫線是 95% CI，兩種橫線意義不同。基準模型沒有在 test 上評分。"
    concl = (f"最終 CV {K('cv_best', f'{best:.4f}')} 是從多次嘗試挑出的最高值，會偏樂觀；"
             f"test {K('test_auc', res['auc'])} 較適合對外報告。")
    return svg(640, 156, inner, "CV 與 test AUC 比較"), how, concl


# ───────── 組版 ─────────
CSS = """
:root{--bg:#f9f9f7;--card:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--line:#e1e0d9;--s0:#2a78d6;--s1:#eb6834}
@media(prefers-color-scheme:dark){:root{--bg:#0d0d0d;--card:#1a1a19;--ink:#fff;--ink2:#c3c2b7;--line:#2c2c2a;--s0:#3987e5;--s1:#d95926}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.7 system-ui,"Microsoft JhengHei",sans-serif;overflow-wrap:anywhere}
main{max-width:860px;margin:0 auto;padding:16px 12px 60px}
h1{font-size:24px;line-height:1.35}h2{font-size:20px}h3{font-size:17px;margin:0 0 8px}
a{color:var(--s0)}
header,figure{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px;margin:0 0 18px}
nav{position:sticky;top:0;background:var(--bg);display:flex;flex-wrap:wrap;gap:6px;padding:8px 0;z-index:2}
button,select{font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:6px;padding:6px 10px}
button[aria-pressed=true]{background:var(--ink);color:var(--card)}
.scroll{overflow:auto;max-height:440px}
svg{display:block;width:100%;min-width:520px;height:auto}.narrow{max-width:460px}.narrow svg{min-width:0}.narrow .scroll{max-height:none}
@media(max-width:600px){figure>div.scroll:has(svg)::before{content:"← 圖表可左右滑動 →";display:block;position:sticky;left:0;font-size:12px;color:var(--ink2)}}
svg text{fill:var(--ink2);font-size:13px}svg text.small{font-size:11px}svg text.big{font-size:20px;fill:var(--ink)}
table{border-collapse:collapse;width:100%;font-size:14px;overflow-wrap:normal}
th,td{border-bottom:1px solid var(--line);padding:4px 8px;text-align:left;vertical-align:top}
td{min-width:3.5em}
.grid{stroke:var(--line)}.ref{stroke:var(--ink2);stroke-dasharray:5 4}.err{stroke:var(--ink2);stroke-width:3}
.roc{fill:none;stroke:var(--s0);stroke-width:2}
.s0{fill:var(--s0);background:var(--s0)}.s1{fill:var(--s1);background:var(--s1)}
.base{fill:var(--ink);background:var(--ink)}.hollow{fill:var(--card);stroke:var(--ink2);stroke-width:2;border:2px solid var(--ink2)}
.band{fill:var(--line);background:var(--line)}
.legend i{display:inline-block;width:11px;height:11px;margin:0 5px 0 12px;border-radius:2px}
figcaption{border-top:1px solid var(--line);margin-top:10px;font-size:14px}figcaption p{margin:6px 0}
#tip{position:fixed;display:none;max-width:90vw;pointer-events:none;white-space:pre-wrap;background:var(--card);border:1px solid var(--line);border-radius:6px;padding:6px 10px;font-size:13px;box-shadow:0 4px 12px #0004;z-index:3}
"""

JS = """
const tabs=[...document.querySelectorAll('nav button')];
function show(id){document.querySelectorAll('.chapter').forEach(s=>s.hidden=s.id!==id);
 tabs.forEach(b=>b.setAttribute('aria-pressed',b.dataset.c===id));}
tabs.forEach(b=>b.onclick=()=>{show(b.dataset.c);scrollTo(0,document.querySelector('nav').offsetTop)});
show('c1');
const sel=document.getElementById('var');
function pick(){document.querySelectorAll('.gv').forEach(d=>d.hidden=d.dataset.var!==sel.value)}
sel.onchange=pick;pick();
const tip=document.getElementById('tip');
function move(e){const el=e.target.closest('[data-tip]');
 if(!el){tip.style.display='none';return}
 tip.textContent=el.dataset.tip;tip.style.display='block';
 tip.style.left=Math.max(4,Math.min(e.clientX+12,innerWidth-tip.offsetWidth-8))+'px';
 tip.style.top=Math.min(e.clientY+14,innerHeight-tip.offsetHeight-8)+'px';}
document.addEventListener('pointermove',move);document.addEventListener('click',move);
addEventListener('scroll',()=>tip.style.display='none',true);
"""


def main():
    data_path = ROOT / "data/framingham.csv"
    sha = hashlib.sha256(data_path.read_bytes()).hexdigest()
    if sha != EXPECTED_SHA:
        raise SystemExit(f"data/framingham.csv 的 SHA-256 不符，停止：{sha}")
    before = read_csv("data/framingham.csv")
    after = read_csv("QC/framingham_clean_v1.csv")
    changes = read_csv("QC/逐格修改明細_v1.csv")
    its = read_iterations()
    res = read_test_result()
    y, prob, cv = predict_for_roc(res["auc"])
    best = max(float(i["metric"]) for i in its if i["status"] in ("baseline", "keep"))
    if abs(cv.mean() - best) > 5e-7:
        raise SystemExit(f"重算的 CV AUC {cv.mean():.6f} 與迴圈紀錄 {best:.6f} 不符。")
    fold_sd = float(cv.std(ddof=1))
    base = float(its[0]["metric"])

    variables = [c for c in before[0] if c != TARGET]
    groups = "".join(
        f'<div class="gv" data-var="{v}">'
        + figure(f"fig-group-{v}", f"依 TenYearCHD 分組：{v}", chart_group, *chart_group(before, v)) + "</div>"
        for v in variables)
    options = "".join(f'<option{" selected" if v == "age" else ""}>{v}</option>' for v in variables)
    chapters = [
        ("c1", "資料檢視",
         figure("fig-missing", "各欄缺值", chart_missing, *chart_missing(before))
         + figure("fig-suspicious", "可疑值與欄位矛盾", chart_suspicious, *chart_suspicious(before))
         + f'<p><label>選擇變項：<select id="var">{options}</select></label></p>' + groups
         + '<p><a href="q1.html">開啟第 1 題的完整互動式描述性統計報告（q1.html）</a></p>'),
        ("c2", "清理前後",
         figure("fig-compare", "清理前後比較", chart_compare, *chart_compare(before, after))
         + figure("fig-changes", "修改內容與理由", chart_changes, *chart_changes(changes))),
        ("c3", "autoresearch 各輪",
         figure("fig-iterations", "各輪 CV AUC", chart_iterations, *chart_iterations(its, fold_sd))),
        ("c4", "最終模型",
         "<p>最終模型：L1 logistic regression（C=0.05），加 age×male、age×cigsPerDay、age×sysBP 三個交互作用項。</p>"
         + figure("fig-metrics", "test set 結果", chart_metrics, *chart_metrics(res))
         + figure("fig-roc", "ROC 曲線（test set）", chart_roc, *chart_roc(y, prob, res))
         + figure("fig-cvtest", "CV 與 test 比較", chart_cv_test, *chart_cv_test(its, fold_sd, res))
         + "<h3>使用限制</h3><ul>"
         f"<li>CV AUC {K('cv_base', f'{base:.4f}')} → {K('cv_best', f'{best:.4f}')}，差距小於折間標準差，不能認定比基準好。</li>"
         f"<li>對外報告 test AUC {K('test_auc', res['auc'])}（95% CI {K('ci_lo', res['lo'])}–{K('ci_hi', res['hi'])}），不是 CV AUC。</li>"
         "<li>預測機率的校準未驗證，不能當成個人風險。</li>"
         "<li>只做單次切分、沒有外部驗證，不可用於臨床決策。</li></ul>"),
    ]

    header = (
        "<header><h1>Framingham 十年冠心病風險預測：最終報告</h1>"
        "<p><b>研究問題：</b>能否用基線的 15 個欄位預測十年冠心病（TenYearCHD）？"
        "用 autoresearch 自動改進後，是否比 logistic regression 基準好？</p><p><b>主要結論：</b></p><ol>"
        f"<li>CV AUC {K('cv_base', f'{base:.4f}')} → {K('cv_best', f'{best:.4f}')}，差距小於折間標準差，不能認定比基準好。</li>"
        f"<li>對外應報告 test AUC {K('test_auc', res['auc'])}（95% CI {K('ci_lo', res['lo'])}–{K('ci_hi', res['hi'])}），不是 CV AUC。</li>"
        "<li>機率校準未驗證、僅單次切分且無外部驗證，不能當成個人風險，也不可用於臨床決策。</li></ol>"
        "<p><b>資料來源：</b>Framingham Heart Study 資料子集"
        "（欄位定義見 FraminghamHeartStudy-description.pdf），使用 data/framingham.csv。<br>"
        f"<b>資料 SHA-256：</b>{K('data_sha', sha)}<br>"
        f"<b>產生時間：</b>{datetime.now().astimezone().isoformat(timespec='seconds')}</p></header>")

    nav = "<nav>" + "".join(f'<button data-c="{c}" aria-pressed="false">{i}. {t}</button>'
                            for i, (c, t, _) in enumerate(chapters, 1)) + "</nav>"
    body = "".join(f'<section class="chapter" id="{c}"><h2>第 {i} 章　{t}</h2>{h}</section>'
                   for i, (c, t, h) in enumerate(chapters, 1))
    page = ('<!DOCTYPE html>\n<html lang="zh-Hant"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>Framingham 最終報告</title><style>{CSS}</style></head><body><main>"
            f'{header}{nav}{body}</main><div id="tip"></div><script>{JS}</script></body></html>\n')
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs/index.html").write_text(page, encoding="utf-8", newline="\n")
    (ROOT / "docs/q1.html").write_bytes((ROOT / "output/eda_report_v2.html").read_bytes())
    print(f"已產生 docs/index.html（{len(page.encode('utf-8')) // 1024} KB）與 docs/q1.html")
    print(f"注意：本次為畫 ROC 重算了 test 預測，AUC={res['auc']}（與紀錄一致）。")


if __name__ == "__main__":
    main()
