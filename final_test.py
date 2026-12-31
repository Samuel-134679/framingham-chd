"""最終模型在 test set 上評一次：AUC 與 95% CI（bootstrap 百分位法，2000 次）。

結果寫入 output/q3_test_result.txt；檔案已存在就拒絕執行，避免重跑。
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from model import build_model

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output" / "q3_test_result.txt"
if OUT.exists():
    raise SystemExit("test set 已經評過一次，不重跑。")

train = pd.read_csv(ROOT / "split" / "train.csv")
test = pd.read_csv(ROOT / "split" / "test.csv")
model = build_model().fit(train.drop(columns="TenYearCHD"), train["TenYearCHD"])
y = test["TenYearCHD"].to_numpy()
p = model.predict_proba(test.drop(columns="TenYearCHD"))[:, 1]

rng = np.random.default_rng(20261231)
boot = []
while len(boot) < 2000:
    i = rng.integers(0, len(y), len(y))
    if y[i].min() != y[i].max():
        boot.append(roc_auc_score(y[i], p[i]))
lo, hi = np.percentile(boot, [2.5, 97.5])
text = (f"test n={len(y)}, CHD=1: {int(y.sum())}\n"
        f"AUC={roc_auc_score(y, p):.4f}  95% CI [{lo:.4f}, {hi:.4f}]\n")
with OUT.open("x", encoding="utf-8") as f:
    f.write(text)
print(text)
