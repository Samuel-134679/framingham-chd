"""評分程式：train set 上的 5-fold CV AUC。寫好後不可修改。

model.py 必須提供 build_model()，回傳具有 fit / predict_proba 的 sklearn estimator。
所有前處理（插補、標準化、特徵工程）都要放在 estimator 內，才會只用訓練折估計。
只讀 split/train.csv，不讀 test set。最後一行輸出平均 AUC。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from model import build_model  # noqa: E402

train = pd.read_csv(ROOT / "split" / "train.csv")
X, y = train.drop(columns="TenYearCHD"), train["TenYearCHD"]
model = build_model()
scores = []
for fit_idx, val_idx in StratifiedKFold(n_splits=5, shuffle=True, random_state=42).split(X, y):
    est = clone(model).fit(X.iloc[fit_idx], y.iloc[fit_idx])
    scores.append(roc_auc_score(y.iloc[val_idx], est.predict_proba(X.iloc[val_idx])[:, 1]))
print("folds:", " ".join(f"{s:.4f}" for s in scores), f"sd={np.std(scores, ddof=1):.4f}")
print(f"{np.mean(scores):.6f}")
