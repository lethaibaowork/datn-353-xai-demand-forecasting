"""Huấn luyện, dự báo direct và kiểm định rolling-origin."""

from __future__ import annotations
import json
import time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from .features import FEATURES, fit_categories, make_origin_features, training_matrix

ROOT = Path(__file__).resolve().parents[1]


def models():
    """Khởi tạo các mô hình với hạt giống 353 để tái lập thực nghiệm."""
    return {
        "Random_Forest": RandomForestRegressor(
            n_estimators=35,
            max_depth=12,
            min_samples_leaf=3,
            n_jobs=-1,
            random_state=353,
        ),
        "XGBoost": XGBRegressor(
            n_estimators=100,
            max_depth=5,
            learning_rate=0.07,
            n_jobs=4,
            tree_method="hist",
            objective="reg:squarederror",
            random_state=353,
        ),
        "LightGBM_L2": LGBMRegressor(
            n_estimators=130,
            learning_rate=0.06,
            num_leaves=31,
            verbosity=-1,
            n_jobs=4,
            random_state=353,
        ),
        "LightGBM_Tweedie": LGBMRegressor(
            objective="tweedie",
            tweedie_variance_power=1.3,
            n_estimators=130,
            learning_rate=0.06,
            num_leaves=31,
            verbosity=-1,
            n_jobs=4,
            random_state=353,
        ),
        "LightGBM_Quantile_P10": LGBMRegressor(
            objective="quantile",
            alpha=0.1,
            n_estimators=130,
            learning_rate=0.06,
            verbosity=-1,
            n_jobs=4,
            random_state=353,
        ),
        "LightGBM_Quantile_P90": LGBMRegressor(
            objective="quantile",
            alpha=0.9,
            n_estimators=130,
            learning_rate=0.06,
            verbosity=-1,
            n_jobs=4,
            random_state=353,
        ),
    }


def scores(y, p, scale=1):
    """Tính năm chỉ số sai số trên cùng các quan sát thực và dự báo."""
    y = np.asarray(y)
    p = np.asarray(p)
    a = np.abs(y - p)
    scale = np.asarray(scale)
    return dict(
        MAE=float(a.mean()),
        RMSE=float(np.sqrt(np.mean((y - p) ** 2))),
        WAPE=float(a.sum() / max(y.sum(), 1e-9) * 100),
        sMAPE=float(np.mean(200 * a / np.maximum(np.abs(y) + np.abs(p), 1e-9))),
        MASE=float(np.mean(a / np.maximum(scale, 1e-9))),
    )


def dm_test(y, p, base):
    """DM trên sai số tuyệt đối gộp theo ngày; HAC lag 6 cho phụ thuộc tuần."""
    d = np.asarray(
        abs(np.asarray(y) - np.asarray(p)) - abs(np.asarray(y) - np.asarray(base)),
        float,
    )
    if len(d) < 10:
        return {"dm_stat": None, "p_value": None}
    z = d - d.mean()
    n = len(d)
    v = np.dot(z, z) / n
    for k in range(1, min(7, n)):
        v += 2 * (1 - k / 7) * np.dot(z[k:], z[:-k]) / n
    stat = float(d.mean() / np.sqrt(max(v, 1e-12) / n))
    return {"dm_stat": stat, "p_value": float(2 * norm.sf(abs(stat)))}


def ets_forecast(y):
    """Ngoại suy mùa vụ tuần từ lịch sử đã biết tại origin."""
    try:
        # Ước lượng trên lịch sử origin, không cập nhật bằng doanh số holdout.
        fit = ExponentialSmoothing(
            y[-112:],
            trend=None,
            seasonal="add",
            seasonal_periods=7,
            initialization_method="estimated",
        ).fit(optimized=True)
        return np.maximum(0, fit.forecast(28))
    except Exception:
        return np.maximum(0, np.tile(y[-7:], 4))


def run(df, manifest):
    """Chạy kiểm định cuốn chiếu; chọn mô hình trước khi xem holdout."""
    out = ROOT / "artifacts"
    (out / "models").mkdir(parents=True, exist_ok=True)
    (out / "metrics").mkdir(exist_ok=True)
    folds = []
    shap_models = []
    predictions = []
    for fold in manifest["rolling_origin_folds"]:
        fid = fold["fold_id"]
        origin = pd.Timestamp(fold["train_end"])
        train = df[df.date <= origin]
        enc = fit_categories(train)
        X, y = training_matrix(df, fold["train_end"], enc)
        fitted = {}
        times = {}
        for name, m in models().items():
            t = time.perf_counter()
            m.fit(X, y)
            times[name] = round(time.perf_counter() - t, 3)
            fitted[name] = m
        rows = []
        for sku, g in df.groupby("sku_store_id", sort=False):
            hist = g[g.date <= origin].sort_values("date")
            fut = g[
                (g.date > origin) & (g.date <= pd.Timestamp(fold["test_end"]))
            ].sort_values("date")
            xf = make_origin_features(hist, fut, enc)
            yy = fut.units_sold.to_numpy(float)
            naive = np.tile(hist.units_sold.to_numpy(float)[-7:], 4)
            hy = hist.units_sold.to_numpy(float)
            mase_scale = max(float(np.mean(np.abs(hy[7:] - hy[:-7]))), 1e-9)
            ets = ets_forecast(hist.units_sold.to_numpy(float))
            preds = {"Seasonal_Naive_7d": naive, "Statsmodels_ETS_Weekly": ets}
            preds.update({n: np.maximum(0, m.predict(xf)) for n, m in fitted.items()})
            for j in range(len(fut)):
                row = {
                    "fold": fid,
                    "sku_store_id": sku,
                    "date": str(fut.iloc[j].date.date()),
                    "step": j + 1,
                    "y": float(yy[j]),
                    "mase_scale": mase_scale,
                    "demand_regime": hist.iloc[-1].demand_regime,
                    "cat_id": hist.iloc[-1].cat_id,
                }
                row.update({n: float(p[j]) for n, p in preds.items()})
                rows.append(row)
        p = pd.DataFrame(rows)
        predictions.append(p)
        fold_metrics = {
            n: scores(p.y, p[n], p.mase_scale)
            for n in ["Seasonal_Naive_7d", "Statsmodels_ETS_Weekly"] + list(fitted)
        }
        folds.append(
            {
                "fold_id": fid,
                "train_rows": len(X),
                "metrics": fold_metrics,
                "train_time_sec": times,
            }
        )
        shap_models.append(
            (
                fid,
                fitted["LightGBM_Tweedie"],
                X.sample(min(300, len(X)), random_state=353),
            )
        )
        if fid == "Fold_4_Holdout":
            # Huấn luyện đến cuối holdout chỉ để phục vụ suy luận sau
            # 22/05/2016.
            fullenc = fit_categories(df)
            xx, yy = training_matrix(df, str(df.date.max().date()), fullenc)
            final = models()
            for n in (
                "LightGBM_L2",
                "LightGBM_Tweedie",
                "LightGBM_Quantile_P10",
                "LightGBM_Quantile_P90",
            ):
                final[n].fit(xx, yy)
            winner = min(
                ("LightGBM_L2", "LightGBM_Tweedie"),
                key=lambda n: np.mean([v["metrics"][n]["WAPE"] for v in folds[:-1]]),
            )
            joblib.dump(
                {"model": final[winner], "encoder": fullenc, "name": winner},
                out / "models" / "best_point_model.joblib",
            )
            for n, file in [
                ("LightGBM_Quantile_P10", "quantile_p10_model.joblib"),
                ("LightGBM_Quantile_P90", "quantile_p90_model.joblib"),
            ]:
                joblib.dump(final[n], out / "models" / file)
            joblib.dump(fitted["XGBoost"], out / "models" / "xgboost_model.joblib")
    allp = pd.concat(predictions, ignore_index=True)
    hold = allp[allp.fold == "Fold_4_Holdout"]
    names = ["Seasonal_Naive_7d", "Statsmodels_ETS_Weekly"] + list(models())

    def table(p):
        """Gom chỉ số cho mọi mô hình trên cùng một lát dữ liệu."""
        return {n: scores(p.y, p[n], p.mase_scale) for n in names}

    overall = table(hold)
    base = overall["Seasonal_Naive_7d"]
    for n, v in overall.items():
        v["improvement_vs_seasonal_naive_wape_pct"] = float(
            100 * (base["WAPE"] - v["WAPE"]) / base["WAPE"]
        )
        v["improvement_vs_seasonal_naive_rmse_pct"] = float(
            100 * (base["RMSE"] - v["RMSE"]) / base["RMSE"]
        )
        v["train_time_sec"] = folds[-1]["train_time_sec"].get(n, 0)
    by_h = {str(h): table(hold[hold.step <= h]) for h in (7, 14, 28)}
    by_reg = {r: table(g) for r, g in hold.groupby("demand_regime")}
    by_cat = {c: table(g) for c, g in hold.groupby("cat_id")}
    dm = {
        n: dm_test(hold.y, hold[n], hold.Seasonal_Naive_7d)
        for n in names
        if n != "Seasonal_Naive_7d"
    }
    candidate = min(
        ("LightGBM_L2", "LightGBM_Tweedie"),
        key=lambda n: np.mean([v["metrics"][n]["WAPE"] for v in folds[:-1]]),
    )
    failures = hold.assign(abs_error=lambda x: abs(x.y - x[candidate])).nlargest(
        5, "abs_error"
    )
    result = {
        "evaluation_scope": "Fold_4_Holdout; 120 chuỗi x 28 ngày",
        "overall_by_model": overall,
        "by_horizon": by_h,
        "by_demand_regime": by_reg,
        "by_category": by_cat,
        "folds": folds,
        "diebold_mariano_tests": dm,
        "best_model_name": candidate,
        "failure_cases": failures[
            [
                "sku_store_id",
                "date",
                "demand_regime",
                "cat_id",
                "y",
                candidate,
                "abs_error",
            ]
        ].to_dict("records"),
        "note": "MASE dùng sai số seasonal naive chu kỳ 7 trong train riêng từng chuỗi. DM gộp bản ghi nên p-value mang tính tham khảo.",
    }
    (out / "metrics" / "backtest_summary.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result, shap_models, allp
