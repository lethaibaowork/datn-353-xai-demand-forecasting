"""
KIỂM TOÁN ĐỘC LẬP CỔNG G2 - ĐATN #353 (Hà Quang Dự).

Chạy từ thư mục gốc dự án:

    .venv\\Scripts\\python.exe -m pytest tests/test_gate2_independent_audit.py -v

Bốn câu Hội đồng hay hỏi, mỗi câu là một mục trong tệp này:

  Mục 1. "Em có nhìn trộm tương lai không?"
         -> Phá hỏng toàn bộ doanh số và giá SAU mốc dự báo, đặc trưng và dự báo phải không đổi một bit.
  Mục 2. "Biểu đồ giải thích có cộng ra đúng con số dự báo không?"
         -> TreeSHAP cộng đúng trên thang log, và quy đổi LMDI cộng đúng ra số sản phẩm.
  Mục 3. "Chọn dự báo 28 ngày thì tồn kho an toàn có tự phình ra không?"
         -> Bất định mỗi ngày không đổi thì tồn kho an toàn ở H = 7, 14, 28 phải bằng nhau.
  Mục 4. "Máy rút dây mạng có chạy được không?"
         -> Chặn mọi kết nối ra ngoài rồi gọi toàn bộ API dự báo.

Tệp chỉ ĐỌC data/ và artifacts/. Không ghi gì vào hai thư mục đó.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # không để lại __pycache__ trong ml_pipeline/

import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.service_adapter import build_explanation, normalize_daily  # noqa: E402
from ml_pipeline import features as F  # noqa: E402
from ml_pipeline import models_and_backtest as MB  # noqa: E402
from ml_pipeline.inference_service import ForecastExplainService  # noqa: E402
from ml_pipeline.inventory_policy import plan  # noqa: E402

MANIFEST = json.loads((ROOT / "data" / "dataset_manifest.json").read_text(encoding="utf-8"))
FOLDS = MANIFEST["rolling_origin_folds"]
REGIMES = ["Smooth", "Erratic", "Intermittent", "Lumpy"]
# 5 mốc cắt: một mốc giữa lịch sử + đúng 4 mốc của rolling-origin backtest.
ORIGINS = [pd.Timestamp("2015-06-30")] + [pd.Timestamp(f["train_end"]) for f in FOLDS]


@pytest.fixture(scope="module")
def panel() -> pd.DataFrame:
    df = pd.read_parquet(ROOT / "data" / "m5_panel_131k.parquet")
    return df.sort_values(["sku_store_id", "date"]).reset_index(drop=True)


@pytest.fixture(scope="module")
def svc() -> ForecastExplainService:
    return ForecastExplainService()


@pytest.fixture(scope="module")
def all_forecasts(svc) -> dict:
    """Dự báo 28 ngày cho đủ 120 mã, dùng chung cho các bài về SHAP."""
    return {sku: svc.forecast_sku(sku, 28) for sku in sorted(svc.groups)}


def pick_skus(panel: pd.DataFrame, regime: str, n: int) -> list[str]:
    """Lấy n mã rải đều trong một nhóm nhu cầu (cố định, chạy lại ra đúng các mã đó)."""
    ids = sorted(panel.loc[panel.demand_regime == regime, "sku_store_id"].unique())
    positions = np.linspace(0, len(ids) - 1, n).round().astype(int)
    return [ids[i] for i in positions]


def poison_after(frame: pd.DataFrame, origin: pd.Timestamp, seed: int = 353) -> pd.DataFrame:
    """Bản sao mà mọi thứ 'chưa được biết' sau mốc `origin` bị thay bằng số rác rất lớn."""
    rng = np.random.default_rng(seed)
    out = frame.copy()
    out["units_sold"] = out["units_sold"].astype(float)
    future = out["date"] > origin
    n = int(future.sum())
    out.loc[future, "units_sold"] = rng.integers(10_000, 99_999, n).astype(float)
    out.loc[future, "sell_price"] = rng.uniform(500, 999, n)
    out.loc[future, "causal_ref_price"] = rng.uniform(1000, 2000, n)
    out.loc[future, "price_discount_pct"] = rng.uniform(50, 99, n)
    out.loc[future, "is_price_markdown"] = 1 - out.loc[future, "is_price_markdown"]
    return out


def features_at(frame: pd.DataFrame, origin: pd.Timestamp, encoder: dict) -> pd.DataFrame:
    history = frame[frame.date <= origin]
    future = frame[(frame.date > origin) & (frame.date <= origin + pd.Timedelta(days=28))]
    return F.make_origin_features(history, future, encoder)


# ======================================================================================
# MỤC 1. KHÔNG RÒ RỈ TƯƠNG LAI
# ======================================================================================
@pytest.mark.parametrize("origin", ORIGINS, ids=lambda d: str(d.date()))
@pytest.mark.parametrize("regime", REGIMES)
def test_features_and_predictions_ignore_the_future(panel, svc, regime, origin):
    for sku in pick_skus(panel, regime, 3):
        clean = panel[panel.sku_store_id == sku]
        dirty = poison_after(clean, origin)
        assert dirty.loc[dirty.date > origin, "units_sold"].min() >= 10_000  # đã phá thật

        x_clean = features_at(clean, origin, svc.encoder)
        x_dirty = features_at(dirty, origin, svc.encoder)
        assert len(x_clean) == 28
        pd.testing.assert_frame_equal(x_clean, x_dirty, check_exact=True)
        for model in (svc.model, svc.q10, svc.q90):
            np.testing.assert_array_equal(model.predict(x_clean), model.predict(x_dirty))


def test_control_changing_the_past_does_change_the_features(panel, svc):
    """Đối chứng: nếu sửa quá khứ mà đặc trưng cũng đứng yên thì bài trên chẳng chứng minh được gì."""
    origin = ORIGINS[-1]
    clean = panel[panel.sku_store_id == pick_skus(panel, "Smooth", 1)[0]]
    changed = clean.copy()
    changed.loc[changed.date == origin, "units_sold"] += 1000
    assert not features_at(clean, origin, svc.encoder).equals(features_at(changed, origin, svc.encoder))


@pytest.mark.parametrize("fold", FOLDS, ids=lambda f: f["fold_id"])
def test_training_matrix_ignores_rows_after_train_end(panel, svc, fold):
    skus = [pick_skus(panel, regime, 1)[0] for regime in REGIMES]
    clean = panel[panel.sku_store_id.isin(skus)]
    dirty = poison_after(clean, pd.Timestamp(fold["train_end"]))
    x_clean, y_clean = F.training_matrix(clean, fold["train_end"], svc.encoder)
    x_dirty, y_dirty = F.training_matrix(dirty, fold["train_end"], svc.encoder)
    pd.testing.assert_frame_equal(x_clean, x_dirty, check_exact=True)
    np.testing.assert_array_equal(y_clean, y_dirty)
    assert y_dirty.max() < 10_000  # không nhãn nào lấy từ vùng rác sau mốc cắt


def test_fit_categories_does_not_know_labels_outside_train(panel):
    cutoff = pd.Timestamp(FOLDS[0]["train_end"])
    df = panel.copy()
    after = df.date > cutoff
    df.loc[after, "store_id"] = "ZZ_9"
    df.loc[after, "cat_id"] = "CHI_CO_O_TUONG_LAI"
    df.loc[after, "demand_regime"] = "FutureRegime"
    encoder = F.fit_categories(df[df.date <= cutoff])
    assert encoder == F.fit_categories(panel[panel.date <= cutoff])
    assert "ZZ_9" not in encoder["store_id"]
    assert "CHI_CO_O_TUONG_LAI" not in encoder["cat_id"]
    assert "FutureRegime" not in encoder["demand_regime"]


class _MeanModel:
    """Mô hình giả cực nhanh, chỉ để chạy được `models_and_backtest.run` trong vài giây."""

    def fit(self, X, y):
        self.mean_ = float(np.mean(y))
        return self

    def predict(self, X):
        return np.full(len(X), self.mean_)


def test_backtest_fits_categories_on_train_window_of_each_fold(panel, monkeypatch):
    """Chạy đúng hàm backtest thật (mô hình giả, ghi ra thư mục tạm) và nghe xem
    fit_categories được cho xem dữ liệu tới ngày nào ở từng fold."""
    seen: list[pd.Timestamp] = []
    real_fit = F.fit_categories

    def spy(df):
        seen.append(df.date.max())
        return real_fit(df)

    names = list(MB.models())
    monkeypatch.setattr(MB, "models", lambda: {name: _MeanModel() for name in names})
    monkeypatch.setattr(MB, "fit_categories", spy)
    monkeypatch.setattr(MB, "ets_forecast", lambda y: np.zeros(28))
    monkeypatch.setattr(
        MB, "training_matrix",
        lambda df, cutoff, encoder, stride=28: (pd.DataFrame(np.zeros((40, len(F.FEATURES))), columns=F.FEATURES), np.ones(40)),
    )
    skus = [pick_skus(panel, regime, 1)[0] for regime in REGIMES]
    official = ROOT / "artifacts" / "metrics" / "backtest_summary.json"
    stamp_before = official.stat().st_mtime_ns
    with tempfile.TemporaryDirectory() as sandbox:
        monkeypatch.setattr(MB, "ROOT", Path(sandbox))
        MB.run(panel[panel.sku_store_id.isin(skus)], MANIFEST)
    assert official.stat().st_mtime_ns == stamp_before

    assert seen[:4] == [pd.Timestamp(f["train_end"]) for f in FOLDS]
    # Lần thứ 5 là mô hình phục vụ Web, được phép học hết dữ liệu vì nó chỉ dự báo sau 22/05/2016.
    assert seen[4:] == [panel.date.max()]


def test_reference_price_is_a_running_max_of_the_past(panel):
    running_max = panel.groupby("sku_store_id").sell_price.cummax()
    np.testing.assert_allclose(panel.causal_ref_price.to_numpy(), running_max.to_numpy())


def test_demand_regime_labels_were_computed_before_fold_1(panel):
    """Tự tính lại ADI và CV² chỉ từ dữ liệu <= 31/01/2016, phải ra đúng nhãn nhóm đang dùng."""
    train = panel[panel.date <= pd.Timestamp(FOLDS[0]["train_end"])]
    for sku, g in train.groupby("sku_store_id"):
        y = g.units_sold.to_numpy(dtype=float)
        nonzero = y[y > 0]
        adi = len(y) / len(nonzero)
        cv2 = (nonzero.std(ddof=1) / nonzero.mean()) ** 2
        assert g.adi_train.iloc[0] == pytest.approx(adi, abs=1e-3), sku
        assert g.cv2_train.iloc[0] == pytest.approx(cv2, abs=1e-3), sku
        if adi < 1.32:
            expected = "Smooth" if cv2 < 0.49 else "Erratic"
        else:
            expected = "Intermittent" if cv2 < 0.49 else "Lumpy"
        assert g.demand_regime.iloc[0] == expected, sku


def test_future_holiday_and_snap_flags_match_the_published_m5_calendar(svc):
    """Lịch lễ và lịch SNAP là thông tin công bố trước, được phép dùng. Kiểm là lấy đúng ngày, đúng bang."""
    calendar = pd.read_csv(ROOT / "data" / "m5_calendar.csv", parse_dates=["date"]).set_index("date")
    for state in ("CA", "TX", "WI"):
        sku = next(k for k in sorted(svc.groups) if k.split("__")[-1].startswith(state))
        store = svc.groups[sku].store_id.iloc[-1]
        daily = svc.forecast_sku(sku, 28)["forecast_daily"]
        holidays = {row["date"] for row in daily if row["is_holiday_event"]}
        assert holidays == {"2016-05-30", "2016-06-02", "2016-06-07", "2016-06-19"}, state
        for row in daily:
            day = pd.Timestamp(row["date"])
            flags = svc._calendar_row(day, store)
            assert flags["snap_state_day"] == int(calendar.loc[day, f"snap_{state}"]), (state, row["date"])


# ======================================================================================
# MỤC 2. TREESHAP CỘNG ĐÚNG TRÊN THANG LOG + LMDI BẢO TOÀN SỐ SẢN PHẨM
# ======================================================================================
def test_the_served_model_is_tweedie_with_log_link(svc):
    assert svc.model_name == "LightGBM_Tweedie"


@pytest.mark.parametrize("regime", REGIMES)
def test_treeshap_equals_raw_model_output_on_all_28_days(panel, svc, regime):
    for sku in pick_skus(panel, regime, 3):
        history = svc.groups[sku]
        store = history.store_id.iloc[-1]
        dates = pd.date_range(history.date.max() + pd.Timedelta(days=1), periods=28)
        future = pd.DataFrame([{"date": d, **svc._calendar_row(d, store)} for d in dates])
        x = F.make_origin_features(history, future, svc.encoder)

        base = float(np.ravel(svc.explainer.expected_value)[0])
        log_prediction = base + svc.explainer.shap_values(x).sum(axis=1)
        np.testing.assert_allclose(log_prediction, svc.model.predict(x, raw_score=True), atol=1e-6)
        np.testing.assert_allclose(np.exp(log_prediction), svc.model.predict(x), rtol=1e-6)


def test_treeshap_adds_up_to_log_p50_for_all_120_skus(all_forecasts):
    assert len(all_forecasts) == 120
    for sku, out in all_forecasts.items():
        shap_out = out["local_shap"]
        total = shap_out["base_value"] + sum(c["shap_value"] for c in shap_out["contributions"])
        assert total == pytest.approx(math.log(out["forecast_daily"][0]["p50"]), abs=1e-6), sku


def test_lmdi_conserves_units_for_all_120_skus(all_forecasts):
    """e^nền + Σ đóng_góp_i  ==  dự báo P50, và mỗi đóng góp cùng dấu với SHAP của nó."""
    for sku, out in all_forecasts.items():
        daily = normalize_daily(out["forecast_daily"])
        p50 = daily[0]["p50"]
        explanation = build_explanation(out["local_shap"], daily, out["sku_info"])
        assert explanation["link"] == "log", sku
        base_units = math.exp(out["local_shap"]["base_value"])
        impacts = [c["impact_units"] for c in explanation["contributions"]]
        assert len(impacts) == len(F.FEATURES), sku
        assert base_units + sum(impacts) == pytest.approx(p50, rel=1e-6), sku
        for c in explanation["contributions"]:
            assert c["impact_units"] * c["shap_value"] >= 0, (sku, c["feature"])


def test_waterfall_drawn_on_the_web_ends_at_p50_for_all_120_skus(all_forecasts):
    """Biểu đồ chỉ vẽ 8 yếu tố + một bậc 'Các yếu tố khác', tổng các bậc vẫn phải ra đúng P50."""
    for sku, out in all_forecasts.items():
        daily = normalize_daily(out["forecast_daily"])
        steps = build_explanation(out["local_shap"], daily, out["sku_info"])["waterfall"]
        assert steps[0]["kind"] == "base" and steps[-1]["kind"] == "total", sku
        walked = steps[0]["end"] + sum(s["impact"] for s in steps[1:-1])
        assert walked == pytest.approx(daily[0]["p50"], rel=1e-6), sku
        assert steps[-1]["end"] == pytest.approx(daily[0]["p50"], rel=1e-9), sku


# ======================================================================================
# MỤC 3. TỒN KHO AN TOÀN KHÔNG PHỤ THUỘC TẦM NHÌN H
# ======================================================================================
@pytest.mark.parametrize("service_level", [0.90, 0.95, 0.99])
@pytest.mark.parametrize("lead_time", [1, 4, 7, 14])
@pytest.mark.parametrize("p10,p90", [(8.0, 12.0), (3.0, 9.0), (10.0, 30.0), (0.5, 2.5)])
def test_safety_stock_is_the_same_at_7_14_28_days(p10, p90, lead_time, service_level):
    sigma_day = (p90 - p10) / (2 * 1.2815515655446004)
    # Trừ 1e-9 trước khi làm tròn lên: ở mức 90% kết quả có thể đúng bằng số nguyên (3,0),
    # và sai số dấu phẩy động 3,0000000000000004 không được phép biến nó thành 4.
    expected = math.ceil(norm.ppf(service_level) * sigma_day * math.sqrt(lead_time) - 1e-9)
    got ={h: plan([6.0] * h, [p10] * h, [p90] * h, 30, lead_time, service_level)["safety_stock"] for h in (7, 14, 28)}
    assert got == {7: expected, 14: expected, 28: expected}


def test_safety_stock_grows_with_lead_time_and_service_level():
    def ss(lead, level):
        return plan([6.0] * 14, [2.0] * 14, [22.0] * 14, 30, lead, level)["safety_stock"]

    assert ss(1, 0.95) < ss(4, 0.95) < ss(16, 0.95)
    assert ss(7, 0.90) < ss(7, 0.95) < ss(7, 0.99)


def test_published_replenishment_plan_was_generated_by_the_current_code(svc):
    """Bảng nhập hàng trên Web đọc từ artifacts/. Sửa công thức mà quên chạy lại run_all là bài này đỏ."""
    path = ROOT / "artifacts" / "inventory" / "replenishment_plan_28d.json"
    plans = json.loads(path.read_text(encoding="utf-8"))
    assert len(plans) == 120
    mismatches = []
    for item in plans:
        for h, saved in item["by_horizon"].items():
            fresh = svc.forecast_sku(item["sku_store_id"], int(h))["inventory_plan"]
            for key in ("safety_stock", "reorder_point", "recommended_order_qty", "status"):
                if saved[key] != fresh[key]:
                    mismatches.append(f"{item['sku_store_id']} H={h} {key}: trong tệp {saved[key]}, mã hiện tại {fresh[key]}")
    assert not mismatches, (
        f"{len(mismatches)} giá trị lệch. Hãy chạy lại: python -m ml_pipeline.run_all\n" + "\n".join(mismatches[:8])
    )


# ======================================================================================
# MỤC 4. CHẠY OFFLINE
# ======================================================================================
_OFFLINE_PROBE = r'''
import json, socket, sys
sys.dont_write_bytecode = True
root = sys.argv[1]
sys.path.insert(0, root)

LOOPBACK = {"127.0.0.1", "::1", "localhost"}
attempts = []

def guard(event, args):
    if event == "socket.connect":
        address = args[1]
        host = address[0] if isinstance(address, tuple) else str(address)
    elif event in ("socket.getaddrinfo", "socket.gethostbyname"):
        host = args[0].decode() if isinstance(args[0], bytes) else args[0]
    else:
        return
    if host is None or host in LOOPBACK:
        return
    attempts.append(f"{event} {host}")
    raise OSError(f"bai kiem toan offline chan ket noi toi {host}")

sys.addaudithook(guard)

# Tự thử trước: cái chặn phải chặn thật, nếu không thì "0 kết nối" là vô nghĩa.
try:
    socket.create_connection(("example.com", 80), timeout=2)
except OSError:
    pass
guard_works = bool(attempts)
attempts.clear()

from fastapi.testclient import TestClient
from backend.main import app

calls = {}
with TestClient(app) as client:
    health = client.get("/api/health").json()
    catalog = client.get("/api/catalog").json()
    skus = [item["sku_store_id"] for item in catalog["items"][::15]]
    for sku in skus:
        r = client.post("/api/forecast-explain", json={"sku_store_id": sku, "horizon": 28})
        calls[f"forecast {sku}"] = [r.status_code, r.json().get("engine")]
    r = client.post("/api/forecast-explain", json={"sku_store_id": skus[0], "horizon": 14, "price_change_pct": -20})
    calls["what-if"] = [r.status_code, r.json().get("engine")]
    with open(root + "/data/sample_enterprise_upload.csv", "rb") as f:
        r = client.post("/api/upload-csv-forecast", files={"file": ("sample.csv", f, "text/csv")}, data={"horizon": "14"})
    calls["upload-csv"] = [r.status_code, r.json().get("engine")]
    pages = {path: client.get(path).status_code for path in
             ["/", "/api/overview", "/api/replenishment-plan", "/api/analytics/backtest", "/api/analytics/global-shap"]}

print(json.dumps({"guard_works": guard_works, "attempts": attempts, "mode": health["ml"]["mode"],
                  "calls": calls, "pages": pages}))
'''


def test_whole_api_runs_with_external_network_blocked():
    # Tiến trình riêng, vì "audit hook" của Python một khi đã gắn thì không gỡ được.
    done = subprocess.run(
        [sys.executable, "-B", "-c", _OFFLINE_PROBE, str(ROOT)], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", timeout=240, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    assert done.returncode == 0, done.stderr[-2500:]
    result = json.loads(done.stdout.strip().splitlines()[-1])
    assert result["guard_works"], "cơ chế chặn mạng không hoạt động"
    assert result["attempts"] == [], f"có mã cố gọi ra ngoài: {result['attempts']}"
    assert result["mode"] == "ml", "phải chạy bằng mô hình thật, không phải chế độ dự phòng"
    assert len(result["calls"]) >= 10
    for name, (status, engine) in result["calls"].items():
        assert (status, engine) == (200, "ml"), name
    assert set(result["pages"].values()) == {200}, result["pages"]


def test_built_dashboard_loads_no_files_from_the_internet():
    dist = ROOT / "frontend" / "dist"
    html = (dist / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"""(src|href)\s*=\s*["'](https?:)?//""", html)
    for css in dist.rglob("*.css"):
        assert not re.search(r"""url\(\s*["']?(https?:)?//""", css.read_text(encoding="utf-8")), css.name
