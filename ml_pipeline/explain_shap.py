"""TreeSHAP toàn cục và độ ổn định giữa các cửa sổ thời gian."""

import json
import numpy as np
import shap
from scipy.stats import spearmanr
from statsmodels.stats.outliers_influence import variance_inflation_factor
from .features import FEATURES, LABELS


def run(fold_models, path):
    """Đo đóng góp TreeSHAP và độ ổn định thứ hạng qua bốn fold."""
    fold = []
    bees = []
    for fid, model, X in fold_models:
        sv = shap.TreeExplainer(model).shap_values(X)
        imp = np.abs(sv).mean(axis=0)
        fold.append(
            {"fold_id": fid, "importance": {f: float(v) for f, v in zip(FEATURES, imp)}}
        )
        if fid == "Fold_4_Holdout":
            bees = [
                {
                    "feature": f,
                    "feature_value": float(X.iloc[i][f]),
                    "shap_value": float(sv[i, j]),
                }
                for i in range(min(10, len(X)))
                for j, f in enumerate(FEATURES)
            ]
    ranks = [
        np.argsort(np.argsort(-np.array([v["importance"][f] for f in FEATURES])))
        for v in fold
    ]
    rho = []
    jac = []
    for a, b in zip(ranks[:-1], ranks[1:]):
        rho.append(float(spearmanr(a, b).statistic))
        aa = set(np.argsort(a)[:5])
        bb = set(np.argsort(b)[:5])
        jac.append(len(aa & bb) / len(aa | bb))
    X = fold_models[-1][2]
    cols = [
        "lag_7",
        "lag_14",
        "lag_21",
        "lag_28",
        "rolling_mean_7",
        "rolling_mean_14",
        "rolling_mean_28",
    ]
    arr = X[cols].to_numpy()
    vif = {}
    for i, c in enumerate(cols):
        try:
            vif[c] = float(variance_inflation_factor(arr, i))
        except Exception:
            vif[c] = None
    groups = {}
    for v in fold:
        g = {}
        for f, x in v["importance"].items():
            g[LABELS[f][1]] = g.get(LABELS[f][1], 0) + x
        groups[v["fold_id"]] = g
    group_rho = []
    for a, b in zip(fold[:-1], fold[1:]):
        keys = sorted(groups[a["fold_id"]])
        av = [groups[a["fold_id"]][k] for k in keys]
        bv = [groups[b["fold_id"]][k] for k in keys]
        group_rho.append(float(spearmanr(av, bv).statistic))
    result = {
        "global_importance": [
            {
                "feature": f,
                "label_vi": LABELS[f][0],
                "group": LABELS[f][1],
                "mean_abs_shap": float(np.mean([v["importance"][f] for v in fold])),
            }
            for f in FEATURES
        ],
        "beeswarm_samples": bees[:300],
        "fold_importance": fold,
        "spearman_rank_corr_mean": float(np.mean(rho)),
        "top5_jaccard_mean": float(np.mean(jac)),
        "vif": vif,
        "group_importance_by_fold": groups,
        "group_spearman_rank_corr_mean": float(np.mean(group_rho)),
        "note": "VIF cao ở biến trễ/trượt làm thứ hạng cá nhân thiếu ổn định; xem thêm mức nhóm.",
    }
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
