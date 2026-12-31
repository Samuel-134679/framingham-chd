"""切出 20% test set（依 TenYearCHD 分層，固定亂數種子）。只需執行一次。"""
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parent
SEED = 20261231

df = pd.read_csv(ROOT / "QC" / "framingham_clean_v1.csv")
train, test = train_test_split(df, test_size=0.2, stratify=df["TenYearCHD"], random_state=SEED)
(ROOT / "split").mkdir(exist_ok=False)  # 已切過就失敗，避免重切
for name, part in (("train", train), ("test", test)):
    part.sort_index().to_csv(ROOT / "split" / f"{name}.csv", index=False, na_rep="NA")
    print(name, len(part), "CHD=1:", int(part["TenYearCHD"].sum()))
