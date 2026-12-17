"""Chạy toàn bộ thực nghiệm và xuất bảng, biểu đồ tái lập."""

import pandas as pd
import numpy as np
from .inference_service import ForecastExplainService
from .explain_shap import run as explain
from .models_and_backtest import run as backtest
from .features import FEATURES, LABELS
import matplotlib.pyplot as plt
import json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts"


def main():
    """Huấn luyện, đánh giá, lập kế hoạch tồn kho và dựng sáu hình."""
    df = pd.read_parquet(ROOT / "data" / "m5_panel_131k.parquet")
    manifest = json.loads(
        (ROOT / "data" / "dataset_manifest.json").read_text(encoding="utf-8")
    )
    result, fold_models, pred = backtest(df, manifest)
    meta = {
        "target_column": "units_sold",
        "best_model_name": result["best_model_name"],
        "feature_columns": FEATURES,
        "features": [
            {
                "name": f,
                "label_vi": LABELS[f][0],
                "group": LABELS[f][1],
                "unit": "sản phẩm" if f.startswith(("lag_", "rolling_")) else "",
            }
            for f in FEATURES
        ],
    }
    (OUT / "feature_metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUT / "shap").mkdir(exist_ok=True)
    sh = explain(fold_models, OUT / "shap" / "global_shap_summary.json")
    svc = ForecastExplainService()
    plans = []
    for sku in svc.groups:
        x = svc.forecast_sku(sku, 28)
        horizons = {
            str(h): svc.forecast_sku(sku, h)["inventory_plan"] for h in (7, 14, 28)
        }
        plans.append(
            {
                "sku_store_id": sku,
                "by_horizon": horizons,
                **x["inventory_plan"],
                "top_positive_drivers_vi": [
                    v["label_vi"]
                    for v in x["local_shap"]["contributions"]
                    if v["shap_value"] > 0
                ][:3],
                "top_negative_drivers_vi": [
                    v["label_vi"]
                    for v in x["local_shap"]["contributions"]
                    if v["shap_value"] < 0
                ][:3],
            }
        )
    (OUT / "inventory").mkdir(exist_ok=True)
    (OUT / "inventory" / "replenishment_plan_28d.json").write_text(
        json.dumps(plans, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    figdir = OUT / "figures"
    figdir.mkdir(exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "Arial",
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )
    colors = [
        "#24476b",
        "#3e7899",
        "#62a4a2",
        "#c99052",
        "#8d699e",
        "#c56869",
        "#5d7688",
        "#92a960",
    ]

    def save(name):
        """Lưu hình độ phân giải in ấn 300 DPI."""
        plt.tight_layout()
        plt.savefig(figdir / name, dpi=300)
        plt.close()

    # ADI = khoảng cách trung bình giữa hai ngày có bán;
    # CV² = bình phương hệ số biến thiên của lượng bán dương.
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2))
    weekday = df.groupby(df.date.dt.day_of_week).units_sold.mean()
    bars = axes[0].bar(range(7), weekday, color=colors[:7])
    axes[0].set_xticks(
        range(7),
        ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"],
        rotation=30,
    )
    axes[0].set_title("(a) Nhu cầu theo thứ trong tuần")
    axes[0].set_ylabel("Sản phẩm/ngày")
    axes[0].bar_label(bars, fmt="%.2f", padding=3, fontsize=8)
    points = []
    pre_fold1 = df[df.date <= pd.Timestamp("2016-01-31")]
    for sku, group in pre_fold1.groupby("sku_store_id"):
        sold = group.units_sold.to_numpy()
        positive = sold[sold > 0]
        adi = len(sold) / len(positive) if len(positive) else np.nan
        cv2 = (positive.std() / positive.mean()) ** 2 if len(positive) else np.nan
        points.append((adi, cv2, group.demand_regime.iloc[0]))
    regime_colors = {
        "Smooth": colors[0],
        "Erratic": colors[3],
        "Intermittent": colors[2],
        "Lumpy": colors[5],
    }
    for regime, color in regime_colors.items():
        subset = [(a, c) for a, c, r in points if r == regime]
        axes[1].scatter(
            [v[0] for v in subset],
            [v[1] for v in subset],
            s=38,
            alpha=0.75,
            label=regime,
            color=color,
        )
    axes[1].axvline(1.32, ls="--", color="#444444", lw=1)
    axes[1].axhline(0.49, ls="--", color="#444444", lw=1)
    axes[1].set(
        xlabel="ADI: khoảng cách giữa ngày có bán",
        ylabel="CV²: biến động lượng bán dương",
        title="(b) Bốn chế độ nhu cầu Syntetos–Boylan",
    )
    axes[1].legend(frameon=False, fontsize=8)
    save("fig01_eda_seasonality_and_regimes.png")
    ax = pd.DataFrame(
        {
            f["fold_id"]: {k: v["WAPE"] for k, v in f["metrics"].items()}
            for f in result["folds"]
        }
    ).T.plot.bar(
        figsize=(12, 6), title="WAPE qua bốn cửa sổ kiểm định", color=colors, width=0.82
    )
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False)
    for bars in ax.containers:
        ax.bar_label(bars, fmt="%.0f", fontsize=6, rotation=90, padding=2)
    ax.set_ylim(top=ax.get_ylim()[1] * 1.13)
    plt.ylabel("WAPE (%)")
    save("fig02_rolling_origin_backtest_comparison.png")
    ax = pd.DataFrame(
        {
            k: {m: v["WAPE"] for m, v in d.items()}
            for k, d in result["by_demand_regime"].items()
        }
    ).T.plot.bar(
        figsize=(12, 6), title="Sai số theo nhóm nhu cầu", color=colors, width=0.82
    )
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False)
    for bars in ax.containers:
        ax.bar_label(bars, fmt="%.0f", fontsize=6, rotation=90, padding=2)
    ax.set_ylim(top=ax.get_ylim()[1] * 1.13)
    plt.ylabel("WAPE (%)")
    save("fig03_regime_error_breakdown.png")
    top = sorted(sh["global_importance"], key=lambda v: v["mean_abs_shap"])[-12:]
    bars = plt.barh(
        [v["label_vi"] for v in top], [v["mean_abs_shap"] for v in top], color=colors[0]
    )
    plt.bar_label(bars, fmt="%.3f", padding=3, fontsize=8)
    plt.gcf().set_size_inches(10, 6)
    plt.title("Tầm quan trọng TreeSHAP toàn cục")
    save("fig04_global_shap_importance.png")
    x = svc.forecast_sku(next(iter(svc.groups)))
    c = x["local_shap"]["contributions"][:10]
    remainder = sum(
        item["shap_value"] for item in x["local_shap"]["contributions"][10:]
    )
    c.append({"label_vi": "Các yếu tố còn lại", "shap_value": remainder})
    fig, ax = plt.subplots(figsize=(10, 6))
    running = x["local_shap"]["base_value"]
    for i, item in enumerate(c):
        contribution = item["shap_value"]
        ax.barh(
            i,
            contribution,
            left=running,
            color=colors[2] if contribution >= 0 else colors[5],
        )
        ax.text(
            running + contribution, i, f" {contribution:+.2f}", va="center", fontsize=8
        )
        running += contribution
    ax.set_yticks(range(len(c)), [item["label_vi"] for item in c])
    ax.invert_yaxis()
    ax.set_xlabel("Đầu ra thô của mô hình (thang log)")
    ax.set_title("Waterfall TreeSHAP: từ mức nền đến dự báo ngày đầu")
    save("fig05_local_shap_waterfall_case_study.png")
    pd.DataFrame({v["fold_id"]: v["importance"] for v in sh["fold_importance"]}).loc[
        [z["feature"] for z in top[-8:]]
    ].T.plot(figsize=(11, 5), title="Độ ổn định tầm quan trọng qua 4 fold")
    plt.ylabel("Mean |SHAP|")
    save("fig06_shap_stability_across_folds.png")
    print(
        "DONE",
        result["best_model_name"],
        result["overall_by_model"][result["best_model_name"]],
    )


if __name__ == "__main__":
    main()
