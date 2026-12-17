"""Ba kiểm tra hành vi cốt lõi: chống rò rỉ, SHAP, thời gian phản hồi."""

import time
import numpy as np
import pandas as pd
import pytest
from .features import fit_categories, make_origin_features
from .inference_service import ForecastExplainService, ROOT
from .inventory_policy import plan


def test_safety_stock_horizon_invariance():
    """Cùng bất định mỗi ngày và lead time phải cho cùng lượng đệm."""
    stocks = [
        plan([10] * h, [8] * h, [12] * h, 30, 7)["safety_stock"] for h in (7, 14, 28)
    ]
    assert stocks[0] == stocks[1] == stocks[2]


def test_future_m5_calendar(svc):
    """Memorial Day và SNAP phải lấy đúng lịch theo bang."""
    day = pd.Timestamp("2016-05-30")
    assert svc._calendar_row(day, "CA_1")["is_holiday_event"] == 1
    assert svc._calendar_row(day, "TX_1")["snap_state_day"] == int(
        svc.calendar.loc[day, "snap_TX"]
    )
    sku = next(k for k, v in svc.catalog.items() if v["store_id"].startswith("CA_"))
    daily = svc.forecast_sku(sku, 14)["forecast_daily"]
    assert next(row for row in daily if row["date"] == "2016-05-30")["is_holiday_event"]


def test_no_future_leakage():
    df = pd.read_parquet(ROOT / "data" / "m5_panel_131k.parquet")
    g = (
        df[df.sku_store_id == df.sku_store_id.iloc[0]]
        .sort_values("date")
        .reset_index(drop=True)
    )
    hist = g.iloc[:500]
    future = g.iloc[500:528].copy()
    enc = fit_categories(hist)
    a = make_origin_features(hist, future, enc)
    future["units_sold"] = 999999
    future["sell_price"] = 999999
    b = make_origin_features(hist, future, enc)
    pd.testing.assert_frame_equal(a, b)


@pytest.fixture(scope="module")
def svc():
    return ForecastExplainService()


def test_shap_additivity(svc):
    x = svc.forecast_sku(next(iter(svc.groups)))
    s = x["local_shap"]
    assert np.isclose(
        s["base_value"] + sum(v["shap_value"] for v in s["contributions"]),
        s["predicted_value"],
        atol=1e-5,
    )


def test_latency(svc):
    sku = next(iter(svc.groups))
    svc.forecast_sku(sku)
    t = time.perf_counter()
    svc.forecast_sku(sku)
    assert time.perf_counter() - t < 0.5
    df = pd.read_csv(ROOT / "data" / "sample_enterprise_upload.csv")
    svc.forecast_custom_csv(df)
    t = time.perf_counter()
    svc.forecast_custom_csv(df)
    assert time.perf_counter() - t < 0.5
