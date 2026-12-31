"""預測模型（autoresearch 唯一可修改的檔案）。基準：logistic regression。"""
import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler


def features(X):
    X = X.copy()
    X["glucose"] = np.log(X["glucose"])
    X["totChol"] = np.log(X["totChol"])
    X["BMI"] = np.log(X["BMI"])
    return X


def build_model():
    return make_pipeline(
        FunctionTransformer(features),
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(C=0.03, max_iter=5000),
    )
