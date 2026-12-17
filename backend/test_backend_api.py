"""
Kiểm thử toàn bộ API của ĐATN #353.

Chạy từ thư mục gốc dự án:
    .venv\\Scripts\\python.exe -m pytest backend/test_backend_api.py -v

Vì sao cần bộ này? Dashboard hiển thị số cho người quản lý ra quyết định nhập hàng. Các bài dưới đây
khoá lại những điều KHÔNG được phép sai: số trên Web phải khớp số trong artifacts/, biểu đồ thác nước
phải cộng ra đúng dự báo, Web không được ghi vào CSDL, và tệp CSV bẩn không được làm sập server.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.service_adapter import (PROJECT_ROOT, RetrainManager, ServiceAdapter, build_explanation,
                                     classify_demand, clean_upload, detect_link, logarithmic_mean)

# Ẩn cảnh báo "sẽ bỏ trong pandas 4" phát ra từ ml_pipeline, để kết quả kiểm thử dễ đọc.
pytestmark = pytest.mark.filterwarnings("ignore:Timestamp.dayof")

DB_PATH = PROJECT_ROOT / "data" / "retail_forecast.duckdb"
ARTIFACTS = PROJECT_ROOT / "artifacts"
SKU = "FOODS_1_004__TX_2"
HAS_MODEL = (ARTIFACTS / "models" / "best_point_model.joblib").exists()
needs_model = pytest.mark.skipif(not HAS_MODEL, reason="Chưa có mô hình trong artifacts/")


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(ServiceAdapter())) as c:
        yield c


@pytest.fixture
def work_dir():
    """Thư mục tạm, tự xoá sau mỗi bài. Dùng tempfile thay cho `work_dir` của pytest vì trên một số
    máy Windows thư mục `pytest-of-<tên máy>` bị khoá quyền và làm hỏng bài kiểm thử."""
    with tempfile.TemporaryDirectory(prefix="datn353_", ignore_cleanup_errors=True) as path:
        yield Path(path)


@pytest.fixture(scope="module")
def fallback_client():
    """Server trỏ vào một thư mục artifacts rỗng -> buộc chạy chế độ dự phòng thống kê."""
    with tempfile.TemporaryDirectory(prefix="datn353_rong_", ignore_cleanup_errors=True) as empty:
        with TestClient(create_app(ServiceAdapter(artifacts_dir=Path(empty)))) as c:
            yield c


def forecast(c, **overrides) -> dict:
    response = c.post("/api/forecast-explain", json={"sku_store_id": SKU, "horizon": 14, **overrides})
    assert response.status_code == 200, response.text
    return response.json()


def upload(c, content: bytes, horizon: int = 7):
    return c.post("/api/upload-csv-forecast", files={"file": ("data.csv", content, "text/csv")}, data={"horizon": str(horizon)})


def make_csv(days: int = 60, sku: str = "TEST_1__SHOP_A", sep: str = ",", date_format: str = "%Y-%m-%d") -> str:
    lines = [sep.join(["date", "sku_store_id", "cat_id", "store_id", "units_sold", "sell_price"])]
    for i, day in enumerate(pd.date_range("2016-01-01", periods=days)):
        lines.append(sep.join([day.strftime(date_format), sku, "FOODS", "SHOP_A", str(3 + i % 5), "2.5"]))
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------- Chung
class TestHealthAndOverview:
    def test_health(self, client):
        body = client.get("/api/health").json()
        assert body["status"] == "ok"
        assert body["database"] == {"ok": True, "read_only": True, "rows": 131_040, "error": None}
        assert body["sku_count"] == 120

    @needs_model
    def test_health_reports_real_model(self, client):
        body = client.get("/api/health").json()
        assert body["ml"]["mode"] == "ml"
        assert all(body["artifacts"].values())

    def test_overview_dataset_matches_duckdb(self, client):
        dataset = client.get("/api/overview").json()["dataset"]
        assert dataset["total_rows"] == 131_040
        assert dataset["sku_count"] == 120
        assert dataset["store_count"] == 6
        assert dataset["date_min"] == "2013-05-27" and dataset["date_max"] == "2016-05-22"

    @needs_model
    def test_overview_model_numbers_match_artifact(self, client):
        """KPI trên Web phải đúng bằng số trong backtest_summary.json, không gõ tay."""
        raw = json.loads((ARTIFACTS / "metrics" / "backtest_summary.json").read_text(encoding="utf-8"))
        best = raw["overall_by_model"][raw["best_model_name"]]
        naive = raw["overall_by_model"]["Seasonal_Naive_7d"]
        model = client.get("/api/overview").json()["model"]
        assert model["wape"] == pytest.approx(best["WAPE"])
        assert model["baseline_wape"] == pytest.approx(naive["WAPE"])
        assert model["wape_improvement_pct"] == pytest.approx((naive["WAPE"] - best["WAPE"]) / naive["WAPE"] * 100)

    @pytest.mark.parametrize("horizon", [7, 14, 28])
    def test_overview_status_counts_cover_all_skus(self, client, horizon):
        inventory = client.get(f"/api/overview?horizon={horizon}").json()["inventory"]
        assert sum(inventory["status_counts"].values()) == 120

    def test_overview_rejects_other_horizons(self, client):
        assert client.get("/api/overview?horizon=10").status_code == 422

    def test_api_docs_open_without_internet(self, client):
        """Phòng bảo vệ có thể không có wifi: trang /docs chỉ được dùng tệp nằm sẵn trên máy."""
        page = client.get("/docs")
        assert page.status_code == 200
        assert "https://" not in page.text and "http://" not in page.text
        for name in ("swagger-ui-bundle.js", "swagger-ui.css", "favicon-32x32.png"):
            assert f"/swagger-static/{name}" in page.text
            assert client.get(f"/swagger-static/{name}").status_code == 200


# ---------------------------------------------------- Vai trò Quản lý Kho & Kinh doanh
class TestCatalog:
    def test_all(self, client):
        body = client.get("/api/catalog").json()
        assert body["total"] == 120
        assert len(body["options"]["stores"]) == 6
        assert {o["value"] for o in body["options"]["regimes"]} == {"Smooth", "Erratic", "Intermittent", "Lumpy"}

    @pytest.mark.parametrize("field,value", [("store_id", "TX_2"), ("cat_id", "FOODS"), ("demand_regime", "Lumpy")])
    def test_single_filter(self, client, field, value):
        body = client.get("/api/catalog", params={field: value}).json()
        assert 0 < body["total"] < 120
        assert all(item[field] == value for item in body["items"])

    def test_status_filter(self, client):
        body = client.get("/api/catalog", params={"status": "CRITICAL_REORDER"}).json()
        assert all(item["status"] == "CRITICAL_REORDER" for item in body["items"])

    def test_search_is_case_insensitive(self, client):
        body = client.get("/api/catalog", params={"q": "foods_1_004"}).json()
        assert body["total"] >= 1
        assert all("FOODS_1_004" in item["sku_store_id"] for item in body["items"])

    def test_no_match(self, client):
        assert client.get("/api/catalog", params={"q": "khong-co-ma-nay"}).json()["total"] == 0


class TestForecastExplain:
    @pytest.mark.parametrize("horizon", [7, 14, 28])
    def test_shape(self, client, horizon):
        body = forecast(client, horizon=horizon)
        assert len(body["forecast_daily"]) == horizon
        assert len(body["history_90d"]) == 90
        assert body["history_90d"][-1]["date"] == "2016-05-22"
        assert body["forecast_daily"][0]["date"] == "2016-05-23"
        assert all(0 <= d["p10"] <= d["p90"] for d in body["forecast_daily"])
        assert body["latency_ms"] > 0

    @needs_model
    def test_uses_real_model(self, client):
        body = forecast(client)
        assert body["engine"] == "ml"
        assert body["local_shap"]["method"] == "treeshap"
        assert body["local_shap"]["link"] == "log"
        assert len(body["local_shap"]["contributions"]) == 27

    @needs_model
    def test_contributions_add_up_to_the_forecast(self, client):
        """Tính chất quan trọng nhất: mức nền + tổng đóng góp (sản phẩm) = dự báo ngày đầu."""
        body = forecast(client)
        shap = body["local_shap"]
        total = shap["base_units"] + sum(c["impact_units"] for c in shap["contributions"])
        assert total == pytest.approx(body["forecast_daily"][0]["p50"], rel=1e-6)
        assert shap["predicted_units"] == pytest.approx(body["forecast_daily"][0]["p50"], rel=1e-6)

    @needs_model
    @pytest.mark.parametrize("sku_index", [0, 17, 45, 73, 101, 119])
    def test_additivity_on_several_skus(self, client, sku_index):
        sku = client.get("/api/catalog").json()["items"][sku_index]["sku_store_id"]
        body = forecast(client, sku_store_id=sku, horizon=7)
        shap = body["local_shap"]
        assert shap["link"] == "log"
        total = shap["base_units"] + sum(c["impact_units"] for c in shap["contributions"])
        assert total == pytest.approx(body["forecast_daily"][0]["p50"], rel=1e-5)

    def test_waterfall_is_continuous(self, client):
        steps = forecast(client)["local_shap"]["waterfall"]
        assert steps[0]["kind"] == "base" and steps[-1]["kind"] == "total"
        for previous, current in zip(steps[:-2], steps[1:-1]):
            assert current["start"] == pytest.approx(previous["end"])
        assert steps[-2]["end"] == pytest.approx(steps[-1]["end"])

    def test_top_factors_have_vietnamese_labels_and_correct_sign(self, client):
        shap = forecast(client)["local_shap"]
        assert len(shap["top_increase"]) <= 5 and len(shap["top_decrease"]) <= 5
        assert all(c["impact_units"] > 0 and c["direction"] == "tăng" and c["label_vi"] for c in shap["top_increase"])
        assert all(c["impact_units"] < 0 and c["direction"] == "giảm" and c["label_vi"] for c in shap["top_decrease"])
        assert "dự báo" in shap["summary_text_vi"]

    def test_unknown_sku_is_404_in_vietnamese(self, client):
        response = client.post("/api/forecast-explain", json={"sku_store_id": "KHONG_TON_TAI"})
        assert response.status_code == 404
        assert "Không tìm thấy" in response.json()["detail"]

    def test_sql_injection_attempt_is_just_an_unknown_sku(self, client):
        response = client.post("/api/forecast-explain", json={"sku_store_id": "x' OR '1'='1"})
        assert response.status_code == 404

    @pytest.mark.parametrize("bad", [{"horizon": 10}, {"current_stock": -1}, {"lead_time_days": 0},
                                     {"service_level": 1.5}, {"price_change_pct": -99}])
    def test_invalid_input_is_422(self, client, bad):
        response = client.post("/api/forecast-explain", json={"sku_store_id": SKU, **bad})
        assert response.status_code == 422


class TestWhatIf:
    def test_no_baseline_without_changes(self, client):
        assert forecast(client)["baseline"] is None

    def test_more_stock_means_smaller_order(self, client):
        low, high = forecast(client, current_stock=0), forecast(client, current_stock=5000)
        assert high["inventory_plan"]["recommended_order_qty"] < low["inventory_plan"]["recommended_order_qty"]
        assert low["inventory_plan"]["status"] == "CRITICAL_REORDER"
        assert high["inventory_plan"]["status"] == "OVERSTOCK"
        assert high["baseline"] is not None

    def test_higher_service_level_means_more_safety_stock(self, client):
        values = [forecast(client, service_level=s)["inventory_plan"]["safety_stock"] for s in (0.90, 0.95, 0.99)]
        assert values[0] < values[1] < values[2]

    def test_longer_lead_time_raises_reorder_point(self, client):
        short, long = forecast(client, lead_time_days=3), forecast(client, lead_time_days=21)
        assert long["inventory_plan"]["reorder_point"] > short["inventory_plan"]["reorder_point"]

    @needs_model
    def test_price_cut_changes_the_model_forecast(self, client):
        body = forecast(client, price_change_pct=-30)
        assert body["forecast_summary"]["total_p50"] != pytest.approx(body["baseline"]["total_p50"])
        assert body["what_if_notes"]

    @needs_model
    def test_promo_on_non_food_is_flagged_as_extrapolation(self, client):
        items = client.get("/api/catalog", params={"cat_id": "HOBBIES"}).json()["items"]
        body = forecast(client, sku_store_id=items[0]["sku_store_id"], force_promo=True)
        assert any("ngoại suy" in note for note in body["what_if_notes"])


class TestReplenishment:
    @pytest.mark.parametrize("horizon", [7, 14, 28])
    def test_all_skus_sorted_by_urgency(self, client, horizon):
        body = client.get(f"/api/replenishment-plan?horizon={horizon}").json()
        assert body["total"] == 120
        order = ["CRITICAL_REORDER", "REORDER_SOON", "HEALTHY", "OVERSTOCK"]
        ranks = [order.index(item["status"]) for item in body["items"]]
        assert ranks == sorted(ranks)

    def test_filters_combine(self, client):
        body = client.get("/api/replenishment-plan", params={"store_id": "TX_2", "cat_id": "FOODS"}).json()
        assert all(i["store_id"] == "TX_2" and i["cat_id"] == "FOODS" for i in body["items"])
        assert sum(body["status_counts"].values()) == body["total"]

    def test_export_has_bom_and_vietnamese_headers(self, client):
        response = client.get("/api/replenishment-plan/export-csv")
        assert response.status_code == 200
        assert response.content.startswith(b"\xef\xbb\xbf")
        assert "attachment" in response.headers["content-disposition"]
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        assert len(rows) == 121
        assert rows[0][0] == "Mã hàng - cửa hàng" and "Đề xuất nhập (sp)" in rows[0]
        assert all(len(row) == len(rows[0]) for row in rows)

    def test_export_semicolon_for_vietnamese_excel(self, client):
        response = client.get("/api/replenishment-plan/export-csv", params={"delimiter": "semicolon", "store_id": "TX_2"})
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";"))
        forecast_column = rows[0].index("Dự báo nhu cầu (sp)")
        assert all("." not in row[forecast_column] for row in rows[1:])
        assert all(row[2] == "TX_2" for row in rows[1:])


# --------------------------------------------------------- Vai trò Chuyên viên phân tích
@needs_model
class TestAnalytics:
    def test_backtest_has_all_point_models(self, client):
        body = client.get("/api/analytics/backtest").json()
        assert body["available"]
        raw = json.loads((ARTIFACTS / "metrics" / "backtest_summary.json").read_text(encoding="utf-8"))
        keys = {m["key"] for m in body["point_models"]}
        assert keys == {k for k in raw["overall_by_model"] if "Quantile" not in k}
        assert sum(m["is_best"] for m in body["point_models"]) == 1
        for model in body["point_models"]:
            for metric in ("MAE", "RMSE", "WAPE", "sMAPE", "MASE"):
                assert model[metric] == pytest.approx(raw["overall_by_model"][model["key"]][metric])

    def test_quantile_models_are_kept_apart(self, client):
        body = client.get("/api/analytics/backtest").json()
        assert all("Quantile" not in m["key"] for m in body["point_models"])
        assert all("Quantile" in m["key"] for m in body["interval_models"])

    def test_regimes_folds_and_failures(self, client):
        body = client.get("/api/analytics/backtest").json()
        assert set(body["by_demand_regime"]) == {"Smooth", "Erratic", "Intermittent", "Lumpy"}
        assert len(body["folds"]) == 4
        assert body["folds"][-1]["test_start"] == "2016-04-25"
        assert body["failure_cases"]
        assert all(case["predicted"] is not None and case["actual"] is not None for case in body["failure_cases"])

    def test_honest_notes_mention_smape(self, client):
        notes = client.get("/api/analytics/backtest").json()["honest_notes"]
        assert any("sMAPE" in note for note in notes)

    def test_global_shap(self, client):
        body = client.get("/api/analytics/global-shap").json()
        assert body["available"]
        values = [f["mean_abs_shap"] for f in body["importance"]]
        assert values == sorted(values, reverse=True)
        assert body["beeswarm_samples"]
        assert -1 <= body["stability"]["spearman_rank_corr_mean"] <= 1
        assert len(body["group_importance_by_fold"]) >= 3


class TestUpload:
    def test_sample_csv_download_is_the_exact_file(self, client):
        response = client.get("/api/sample-csv")
        assert response.status_code == 200
        assert response.content == (PROJECT_ROOT / "data" / "sample_enterprise_upload.csv").read_bytes()

    def test_sample_csv_end_to_end(self, client):
        response = upload(client, client.get("/api/sample-csv").content, horizon=14)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["quality"]["rows_in"] == 900
        assert len(body["forecasts"]) == 5
        for item in body["forecasts"]:
            assert len(item["forecast_daily"]) == 14
            assert item["local_shap"]["waterfall"]
            assert item["history_90d"]
        if HAS_MODEL:
            assert body["engine"] == "ml"

    def test_missing_column(self, client):
        response = upload(client, b"date,units_sold\n2016-01-01,3\n")
        assert response.status_code == 422
        assert "thiếu cột" in response.json()["detail"]

    def test_empty_file(self, client):
        assert upload(client, b"").status_code == 422

    def test_header_only(self, client):
        assert upload(client, b"date,sku_store_id,cat_id,store_id,units_sold,sell_price\n").status_code == 422

    def test_not_utf8(self, client):
        response = upload(client, "date,ghi chú\n".encode("utf-16"))
        assert response.status_code == 422

    def test_history_too_short(self, client):
        response = upload(client, make_csv(days=10).encode())
        assert response.status_code == 422
        assert "10 ngày" in response.json()["quality"]["skipped"][0]["reason"]

    def test_dirty_rows_are_reported_not_fatal(self, client):
        lines = make_csv(days=80).splitlines()
        del lines[40]                                                   # thiếu hẳn một ngày
        lines.append(lines[10])                                         # một dòng trùng
        lines.append("khong-phai-ngay,TEST_1__SHOP_A,FOODS,SHOP_A,4,2.5")  # ngày sai
        lines.append("2016-03-25,TEST_1__SHOP_A,FOODS,SHOP_A,-7,2.5")      # số âm
        lines.append("2016-03-26,TEST_1__SHOP_A,FOODS,SHOP_A,abc,2.5")     # chữ
        response = upload(client, "\n".join(lines).encode())
        assert response.status_code == 200, response.text
        quality = response.json()["quality"]
        assert quality["invalid_dates"] == 1
        assert quality["negative_units"] == 1
        assert quality["invalid_units"] == 1
        assert quality["duplicate_rows"] == 1
        assert quality["missing_days_filled"] == 1

    def test_semicolon_and_vietnamese_dates(self, client):
        response = upload(client, make_csv(sep=";", date_format="%d/%m/%Y").encode("utf-8-sig"))
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["quality"]["invalid_dates"] == 0
        assert body["quality"]["date_min"] == "2016-01-01"

    def test_good_and_short_sku_in_one_file(self, client):
        short_rows = "\n".join(make_csv(days=12, sku="NGAN__SHOP_A").splitlines()[1:])
        response = upload(client, (make_csv(days=60) + short_rows).encode())
        assert response.status_code == 200, response.text
        body = response.json()
        assert [f["sku_store_id"] for f in body["forecasts"]] == ["TEST_1__SHOP_A"]
        assert [s["sku_store_id"] for s in body["quality"]["skipped"]] == ["NGAN__SHOP_A"]

    def test_snap_column_is_kept_when_the_file_has_it(self):
        lines = make_csv(days=40).splitlines()
        rows = [line + ",snap_state_day" if i == 0 else line + f",{int(i <= 10)}" for i, line in enumerate(lines)]
        del rows[20]  # ngày thiếu được điền thêm thì SNAP = 0
        clean, _ = clean_upload("\n".join(rows).encode())
        assert clean["snap_state_day"].tolist() == [1] * 10 + [0] * 30

    def test_snap_column_is_not_invented_when_the_file_lacks_it(self):
        clean, _ = clean_upload(make_csv(days=40).encode())
        assert "snap_state_day" not in clean.columns

    def test_bad_horizon(self, client):
        assert upload(client, make_csv().encode(), horizon=9).status_code == 422

    def test_too_large(self, client):
        assert upload(client, b"x" * (10 * 1024 * 1024 + 1)).status_code == 413


# ------------------------------------------------- Độ bền: dự phòng, hot reload, tốc độ
class TestFallbackMode:
    def test_health_says_fallback(self, fallback_client):
        body = fallback_client.get("/api/health").json()
        assert body["ml"]["mode"] == "fallback" and body["ml"]["error"]

    @pytest.mark.parametrize("horizon", [7, 14, 28])
    def test_forecast_still_works_and_is_labelled(self, fallback_client, horizon):
        body = forecast(fallback_client, horizon=horizon)
        assert body["engine"] == "fallback"
        assert body["local_shap"]["method"] == "thong_ke_du_phong"
        assert "dự phòng" in body["local_shap"]["summary_text_vi"]
        assert len(body["forecast_daily"]) == horizon

    def test_replenishment_still_works(self, fallback_client):
        body = fallback_client.get("/api/replenishment-plan").json()
        assert body["source"] == "fallback" and body["total"] == 120

    def test_analytics_say_unavailable_instead_of_inventing_numbers(self, fallback_client):
        assert fallback_client.get("/api/analytics/backtest").json()["available"] is False
        assert fallback_client.get("/api/analytics/global-shap").json()["available"] is False
        assert fallback_client.get("/api/overview").json()["model"] == {"available": False}

    def test_upload_still_works(self, fallback_client):
        response = upload(fallback_client, make_csv().encode())
        assert response.status_code == 200
        assert response.json()["engine"] == "fallback"


def test_json_artifacts_are_hot_reloaded(work_dir):
    target = work_dir / "metrics" / "backtest_summary.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps({"version": 1}), encoding="utf-8")
    adapter = ServiceAdapter(artifacts_dir=work_dir)
    assert adapter.load_json("backtest_summary") == {"version": 1}

    target.write_text(json.dumps({"version": 2}), encoding="utf-8")
    os.utime(target, ns=(time.time_ns() + 10**9, time.time_ns() + 10**9))
    assert adapter.load_json("backtest_summary") == {"version": 2}

    target.write_text('{"version": ', encoding="utf-8")  # tệp đang ghi dở -> giữ bản cũ
    assert adapter.load_json("backtest_summary") == {"version": 2}


def test_web_never_writes_to_duckdb(client):
    def digest() -> str:
        return hashlib.sha256(DB_PATH.read_bytes()).hexdigest()

    before = digest()
    client.get("/api/overview")
    client.get("/api/catalog")
    forecast(client, current_stock=7, price_change_pct=-10)
    client.get("/api/replenishment-plan/export-csv")
    assert digest() == before


@needs_model
def test_p95_latency_under_2_seconds_over_100_requests(client):
    """Tiêu chí 4 của Đề cương: p95 <= 2,0 giây với N = 100 lượt dự báo + SHAP cục bộ."""
    skus = [item["sku_store_id"] for item in client.get("/api/catalog").json()["items"][:100]]
    durations = []
    for sku in skus:
        started = time.perf_counter()
        response = client.post("/api/forecast-explain", json={"sku_store_id": sku, "horizon": 28})
        durations.append(time.perf_counter() - started)
        assert response.status_code == 200
    p95 = float(np.percentile(durations, 95))
    print(f"\n  N={len(durations)}  p50={np.median(durations)*1000:.0f} ms  p95={p95*1000:.0f} ms  max={max(durations)*1000:.0f} ms")
    assert p95 <= 2.0


# --------------------------------------------------------- Công thức thuần (unit test)
class TestMath:
    def test_logarithmic_mean(self):
        assert logarithmic_mean(5.0, 5.0) == 5.0
        assert logarithmic_mean(math.e, 1.0) == pytest.approx(math.e - 1)

    def test_detect_link(self):
        assert detect_link(1.9404, math.exp(1.9404)) == "log"
        assert detect_link(6.5, 6.5) == "identity"
        assert detect_link(6.5, 2.0) == "unknown"

    def test_lmdi_is_exact_and_keeps_signs(self):
        base, phis = 0.5, [0.9, -0.4, 0.3, -0.05]
        predicted = math.exp(base + sum(phis))
        local = {"base_value": base, "contributions": [
            {"feature": f"f{i}", "label_vi": f"Yếu tố {i}", "group": "Thử", "feature_value": 1.0, "shap_value": p}
            for i, p in enumerate(phis)]}
        daily = [{"date": "2016-05-23", "p50": predicted}]
        result = build_explanation(local, daily, {})
        impacts = {c["feature"]: c["impact_units"] for c in result["contributions"]}
        assert result["base_units"] + sum(impacts.values()) == pytest.approx(predicted)
        assert [np.sign(impacts[f"f{i}"]) for i in range(4)] == [1, -1, 1, -1]

    @pytest.mark.parametrize("series,expected", [
        ([5] * 100, "Smooth"),
        ([1, 1, 1, 40] * 25, "Erratic"),
        ([0, 0, 3] * 40, "Intermittent"),
        ([0, 0, 1, 0, 0, 40] * 25, "Lumpy"),
    ])
    def test_syntetos_boylan(self, series, expected):
        assert classify_demand(np.array(series, dtype=float)) == expected


# ------------------------------------------- Huấn luyện lại (dùng lệnh giả cho nhanh)
def wait_for(manager: RetrainManager, seconds: float = 60) -> dict:
    deadline = time.time() + seconds
    while manager.status()["state"] == "running" and time.time() < deadline:
        time.sleep(0.2)
    return manager.status()


class TestRetrain:
    def test_runs_in_a_sandbox_and_compares(self, work_dir):
        official = ARTIFACTS / "metrics" / "backtest_summary.json"
        if not official.exists():
            pytest.skip("Chưa có backtest chính thức")
        before = official.read_bytes()
        fake = ("import json, pathlib; p = pathlib.Path('artifacts/metrics'); p.mkdir(parents=True, exist_ok=True); "
                "(p / 'backtest_summary.json').write_text(json.dumps({'best_model_name': 'XGBoost', "
                "'overall_by_model': {'XGBoost': {'WAPE': 1.5, 'RMSE': 2.5, 'MAE': 3.5}}}), encoding='utf-8')")
        manager = RetrainManager(PROJECT_ROOT, runs_dir=work_dir, command=[sys.executable, "-B", "-c", fake])
        manager.start()
        state = wait_for(manager)
        assert state["state"] == "done", state
        assert state["comparison"]["retrained"] == {"model": "XGBoost", "WAPE": 1.5, "RMSE": 2.5, "MAE": 3.5}
        assert official.read_bytes() == before

    def test_sandbox_gets_the_m5_calendar(self, work_dir):
        """Thiếu lịch M5 thì bản huấn luyện lại sẽ âm thầm coi mọi ngày tương lai là ngày thường."""
        if not (ARTIFACTS / "metrics" / "backtest_summary.json").exists():
            pytest.skip("Chưa có backtest chính thức")
        fake = ("import json, pathlib; assert pathlib.Path('data/m5_calendar.csv').stat().st_size > 0; "
                "p = pathlib.Path('artifacts/metrics'); p.mkdir(parents=True, exist_ok=True); "
                "(p / 'backtest_summary.json').write_text(json.dumps({'best_model_name': 'XGBoost', "
                "'overall_by_model': {'XGBoost': {'WAPE': 1.5, 'RMSE': 2.5, 'MAE': 3.5}}}), encoding='utf-8')")
        manager = RetrainManager(PROJECT_ROOT, runs_dir=work_dir, command=[sys.executable, "-B", "-c", fake])
        manager.start()
        state = wait_for(manager)
        assert state["state"] == "done", state

    def test_failure_is_reported(self, work_dir):
        manager = RetrainManager(PROJECT_ROOT, runs_dir=work_dir, command=[sys.executable, "-B", "-c", "raise SystemExit(3)"])
        manager.start()
        state = wait_for(manager)
        assert state["state"] == "failed" and "mã 3" in state["message"]

    def test_api_refuses_a_second_run(self, work_dir):
        adapter = ServiceAdapter()
        adapter.retrain = RetrainManager(PROJECT_ROOT, runs_dir=work_dir, command=[sys.executable, "-B", "-c", "import time; time.sleep(3)"])
        c = TestClient(create_app(adapter))
        assert c.get("/api/admin/retrain").json()["state"] == "idle"
        assert c.post("/api/admin/retrain").status_code == 202
        assert c.post("/api/admin/retrain").status_code == 409
        wait_for(adapter.retrain)


# --------------------------------------------------------------- Giao diện tĩnh tại "/"
class TestStaticFrontend:
    def test_serves_index_and_assets(self, work_dir):
        (work_dir / "assets").mkdir()
        (work_dir / "index.html").write_text("<!doctype html><div id='root'>DATN353</div>", encoding="utf-8")
        (work_dir / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
        c = TestClient(create_app(ServiceAdapter(), dist_dir=work_dir))
        root = c.get("/")
        assert root.status_code == 200 and "DATN353" in root.text
        script = c.get("/assets/app.js")
        assert script.status_code == 200 and "javascript" in script.headers["content-type"]
        assert c.get("/api/health").json()["frontend_built"] is True  # "/" không nuốt mất /api

    def test_helpful_page_when_not_built(self, work_dir):
        c = TestClient(create_app(ServiceAdapter(), dist_dir=work_dir / "chua-co"))
        response = c.get("/")
        assert response.status_code == 200 and "npm run build" in response.text

    def test_real_build_is_served(self):
        dist = PROJECT_ROOT / "frontend" / "dist"
        if not (dist / "index.html").exists():
            pytest.skip("frontend/dist chưa được build")
        c = TestClient(create_app(ServiceAdapter()))
        root = c.get("/")
        assert root.status_code == 200 and 'id="root"' in root.text
        assets = [p for p in (dist / "assets").iterdir() if p.suffix == ".js"]
        assert assets
        for asset in assets:
            response = c.get(f"/assets/{asset.name}")
            assert response.status_code == 200 and "javascript" in response.headers["content-type"]
