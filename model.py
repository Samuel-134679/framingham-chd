"""預測模型（autoresearch 唯一可修改的檔案）。基準：logistic regression。"""
import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, SplineTransformer, StandardScaler


def features(X):
    X = X.copy()
    X["age_male"] = X["age"] * X["male"]
    X["age_cigs"] = X["age"] * X["cigsPerDay"]
    X["age_sysBP"] = X["age"] * X["sysBP"]
    return X


def build_model():
    return make_pipeline(
        FunctionTransformer(features),
        SimpleImputer(strategy="median"),
        StandardScaler(),
        SplineTransformer(n_knots=3, degree=2),
        LogisticRegression(penalty="l1", solver="liblinear", C=0.05, max_iter=5000),
    )
