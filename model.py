"""預測模型（autoresearch 唯一可修改的檔案）。基準：logistic regression。"""
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, VotingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler


def features(X):
    X = X.copy()
    X["age_male"] = X["age"] * X["male"]
    X["age_cigs"] = X["age"] * X["cigsPerDay"]
    X["age_sysBP"] = X["age"] * X["sysBP"]
    return X


def build_model():
    boost = HistGradientBoostingClassifier(
        learning_rate=0.02, max_iter=150, max_depth=3, min_samples_leaf=50, random_state=0)
    return VotingClassifier([("lr", _linear()), ("gb", boost)], voting="soft", weights=[3, 1])


def _linear():
    return make_pipeline(
        FunctionTransformer(features),
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(penalty="l1", solver="liblinear", C=0.05, max_iter=5000),
    )
