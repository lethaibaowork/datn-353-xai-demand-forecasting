"""
TẦNG CHUYỂN TIẾP (Adapter) giữa Web API và phần Học máy.

Bức tranh tổng thể - một lượt bấm trên Web đi qua 4 tầng:

    Trình duyệt (React)  -->  main.py (FastAPI)  -->  service_adapter.py  -->  ml_pipeline + DuckDB
         vẽ biểu đồ            nhận / trả HTTP        ghép & làm đẹp dữ liệu     dự báo + TreeSHAP

Vì sao tách riêng tầng adapter?
  1. `main.py` chỉ lo HTTP, không cần biết mô hình là LightGBM hay gì khác.
  2. Nếu nhóm ML huấn luyện lại (tệp trong `artifacts/` thay đổi), adapter tự nạp bản mới,
     không phải sửa Web (gọi là "hot reload").
  3. Nếu `artifacts/` chưa có, adapter chuyển sang CHẾ ĐỘ DỰ PHÒNG (thống kê đơn giản từ DuckDB)
     và nói rõ điều đó trên giao diện, không bịa số của mô hình.

Đọc tệp này theo thứ tự các mục:
  Mục 1. Hằng số & nhãn tiếng Việt
  Mục 2. Quy đổi SHAP ra "số sản phẩm" để vẽ biểu đồ thác nước  (phần hay bị Hội đồng hỏi)
  Mục 3. Dự báo dự phòng bằng thống kê
  Mục 4. Kiểm tra chất lượng tệp CSV người dùng tải lên
  Mục 5. Lớp ServiceAdapter: các hàm mà main.py gọi
  Mục 6. Lớp RetrainManager: nút "Huấn luyện lại" của vai trò Chuyên viên phân tích
"""
from __future__ import annotations

import csv
import importlib
import io
import json
import logging
import math
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import date as Date
from pathlib import Path
from statistics import NormalDist
from typing import Any

import duckdb
import numpy as np
import pandas as pd

logger = logging.getLogger("datn353.backend")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))  # để `import ml_pipeline` chạy được từ bất kỳ đâu


# ======================================================================================
# MỤC 1. HẰNG SỐ & NHÃN TIẾNG VIỆT
# ======================================================================================
STATUS_VI = {
    "CRITICAL_REORDER": "Cần nhập gấp",
    "REORDER_SOON": "Sắp phải nhập",
    "HEALTHY": "Đủ hàng",
    "OVERSTOCK": "Dư hàng",
}
# Thứ tự ưu tiên khi sắp xếp bảng cảnh báo: việc gấp nhất nằm trên cùng.
STATUS_PRIORITY = {code: i for i, code in enumerate(STATUS_VI)}

CATEGORY_VI = {"FOODS": "Thực phẩm", "HOUSEHOLD": "Gia dụng", "HOBBIES": "Giải trí"}

REGIME_VI = {
    "Smooth": "Bán đều (Smooth)",
    "Erratic": "Bán thất thường (Erratic)",
    "Intermittent": "Bán ngắt quãng (Intermittent)",
    "Lumpy": "Ngắt quãng, biến động cao (Lumpy)",
}

# Tên hiển thị + họ mô hình, dùng cho bảng đối sánh.
MODEL_META = {
    "Seasonal_Naive_7d": ("Seasonal Naive", "Baseline thống kê"),
    "Statsmodels_ETS_Weekly": ("ETS mùa vụ tuần", "Thống kê"),
    "Random_Forest": ("Random Forest", "Rừng cây"),
    "XGBoost": ("XGBoost", "Gradient Boosting"),
    "LightGBM_L2": ("LightGBM (L2)", "Gradient Boosting"),
    "LightGBM_Tweedie": ("LightGBM (Tweedie)", "Gradient Boosting"),
    "LightGBM_Quantile_P10": ("LightGBM phân vị P10", "Dải bất định"),
    "LightGBM_Quantile_P90": ("LightGBM phân vị P90", "Dải bất định"),
}
# Hai mô hình phân vị chỉ để vẽ dải P10-P90, KHÔNG đem so sai số với mô hình dự báo điểm.
INTERVAL_MODELS = {"LightGBM_Quantile_P10", "LightGBM_Quantile_P90"}
BASELINE_MODEL = "Seasonal_Naive_7d"

WEEKDAY_VI = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
# Tên tiếng Việt của các lễ/sự kiện hay gặp trong lịch M5. Tên không có ở đây thì hiện nguyên văn.
EVENT_VI = {
    "MemorialDay": "Lễ Tưởng niệm (Memorial Day)",
    "NBAFinalsStart": "Chung kết NBA bắt đầu",
    "NBAFinalsEnd": "Chung kết NBA kết thúc",
    "Ramadan starts": "Bắt đầu tháng Ramadan",
    "Eid al-Fitr": "Lễ Eid al-Fitr",
    "Father's day": "Ngày của Cha",
    "Mother's day": "Ngày của Mẹ",
    "IndependenceDay": "Quốc khánh Mỹ",
    "LaborDay": "Ngày Lao động Mỹ",
    "Thanksgiving": "Lễ Tạ ơn",
    "Christmas": "Giáng sinh",
    "NewYear": "Tết Dương lịch",
    "SuperBowl": "Super Bowl",
    "ValentinesDay": "Lễ Tình nhân",
    "Easter": "Lễ Phục sinh",
}
YES_NO_FEATURES = {"is_weekend", "is_holiday_event", "snap_state_day", "promo_snap_foods", "is_price_markdown"}


def so_vi(value: float, digits: int = 1) -> str:
    """Viết số theo kiểu Việt Nam: 1234.5 -> '1.234,5'."""
    text = f"{value:,.{digits}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def describe_feature_value(feature: str, value: float | None, sku: dict) -> str:
    """Đổi giá trị thô của một đặc trưng thành chữ cho người không chuyên đọc được."""
    if value is None or not math.isfinite(value):
        return "không có"
    if feature.startswith(("lag_", "rolling_mean_")):
        return f"{so_vi(value)} sp"
    if feature.startswith("rolling_std_"):
        return f"±{so_vi(value)} sp"
    if feature == "nonzero_rate_28":
        return f"{so_vi(value * 100, 0)}% số ngày"
    if feature == "step":
        return f"{int(value)} ngày"
    if feature == "wday" and 1 <= int(value) <= 7:
        return WEEKDAY_VI[int(value) - 1]
    if feature == "month":
        return f"Tháng {int(value)}"
    if feature in YES_NO_FEATURES:
        return "Có" if value >= 0.5 else "Không"
    if feature == "sell_price":
        return f"{so_vi(value, 2)} USD"
    if feature == "price_discount_pct":
        return f"{so_vi(value)}%"
    if feature == "cat_code" and sku.get("cat_id"):
        return CATEGORY_VI.get(sku["cat_id"], str(sku["cat_id"]))
    if feature == "store_code" and sku.get("store_id"):
        return str(sku["store_id"])
    if feature == "regime_code" and sku.get("demand_regime"):
        return REGIME_VI.get(sku["demand_regime"], str(sku["demand_regime"]))
    return so_vi(value, 2)


# ======================================================================================
# MỤC 2. QUY ĐỔI SHAP RA "SỐ SẢN PHẨM" ĐỂ VẼ THÁC NƯỚC
# ======================================================================================
#
# TreeSHAP luôn thoả:   mức_nền + tổng(shap_i) = đầu ra THÔ của mô hình
#
# Nhưng mô hình tốt nhất của đề tài là LightGBM với hàm mục tiêu TWEEDIE, loại này dùng
# "liên kết log": đầu ra thô là log(nhu cầu), còn dự báo thật = exp(đầu ra thô).
# Ví dụ có thật: mức nền 0,5169 + tổng shap 1,4235 = 1,9404  ->  exp(1,9404) = 6,96 sản phẩm.
# Nếu vẽ thẳng SHAP lên biểu đồ, Web sẽ ghi "dự báo 1,94 sản phẩm" => SAI.
#
# Cách quy đổi: phương pháp "trung bình logarit" (LMDI).
#       L(a, b) = (a - b) / (ln a - ln b)
#       đóng_góp_i (sản phẩm) = L(dự_báo, e^mức_nền) x shap_i
# Vì tổng(shap_i) = ln(dự_báo) - mức_nền, nhân với L ta được:
#       tổng(đóng_góp_i) = dự_báo - e^mức_nền      (khớp tuyệt đối, không dư số nào)
# Ưu điểm: giữ nguyên dấu (+/-) của từng SHAP và không phụ thuộc thứ tự các đặc trưng.


def logarithmic_mean(a: float, b: float) -> float:
    """Trung bình logarit của hai số dương."""
    if abs(a - b) <= 1e-12 * max(a, b):
        return a
    return (a - b) / (math.log(a) - math.log(b))


def detect_link(raw_total: float, predicted: float) -> str:
    """Tự nhận ra mô hình đang dùng thang nào, bằng cách so với dự báo thật của ngày đầu."""
    if predicted > 0 and raw_total < 50 and math.isclose(math.exp(raw_total), predicted, rel_tol=1e-3, abs_tol=1e-6):
        return "log"
    if math.isclose(max(raw_total, 0.0), predicted, rel_tol=1e-3, abs_tol=1e-6):
        return "identity"
    return "unknown"


def _waterfall_steps(base: float, predicted: float, contributions: list[dict], top_n: int = 8) -> list[dict]:
    """Xếp các bậc thác nước: mức nền -> các bậc tăng -> các bậc giảm -> dự báo cuối.

    Chỉ vẽ `top_n` yếu tố mạnh nhất, phần còn lại gộp thành một bậc "Các yếu tố khác"
    để biểu đồ không rối khi chiếu lên máy chiếu.
    """
    ranked = sorted(contributions, key=lambda c: abs(c["impact_units"]), reverse=True)
    shown = [(c["label_vi"], c["impact_units"]) for c in ranked[:top_n]]
    rest = ranked[top_n:]
    # Phần chênh còn lại = mọi yếu tố nhỏ (+ phần chặn dưới 0 nếu có) -> tổng luôn khớp.
    remainder = predicted - base - sum(v for _, v in shown)
    if rest or abs(remainder) > 1e-9:
        shown.append((f"Các yếu tố khác ({len(rest)})", remainder))

    ordered = sorted([s for s in shown if s[1] >= 0], key=lambda s: -s[1])
    ordered += sorted([s for s in shown if s[1] < 0], key=lambda s: s[1])

    steps = [{"kind": "base", "label": "Mức nền của mô hình", "start": 0.0, "end": base,
              "impact": base, "value_text": so_vi(base, 2)}]
    running = base
    for label, impact in ordered:
        sign = "+" if impact >= 0 else "−"
        steps.append({"kind": "up" if impact >= 0 else "down", "label": label, "start": running,
                      "end": running + impact, "impact": impact, "value_text": f"{sign}{so_vi(abs(impact), 2)}"})
        running += impact
    steps.append({"kind": "total", "label": "Dự báo cuối cùng", "start": 0.0, "end": predicted,
                  "impact": predicted, "value_text": so_vi(predicted, 2)})
    return steps


def _summary_sentence(sku: dict, day1: dict, base: float, predicted: float,
                      ups: list[dict], downs: list[dict], method: str) -> str:
    """Viết lời giải trình bằng tiếng Việt từ chính các con số SHAP (không dùng LLM)."""
    d = Date.fromisoformat(day1["date"])
    name = sku.get("item_id") or sku.get("sku_store_id", "này")
    where = f" tại cửa hàng {sku['store_id']}" if sku.get("store_id") else ""
    parts = [f"Ngày {WEEKDAY_VI[d.weekday()]} {d:%d/%m/%Y}, dự báo mã {name}{where} bán khoảng {so_vi(predicted)} sản phẩm."]
    if method == "treeshap":
        parts.append(f"Mô hình xuất phát từ mức nền {so_vi(base)} sản phẩm/ngày, rồi điều chỉnh theo tình hình riêng của mã này.")
    else:
        parts.append(f"Đây là phân rã thống kê dự phòng (chưa phải TreeSHAP), xuất phát từ mức bán trung bình {so_vi(base)} sản phẩm/ngày.")

    def phrase(c: dict) -> str:
        sign = "+" if c["impact_units"] >= 0 else "−"
        return f"{c['label_vi'].lower()} là {c['feature_value_text']} ({sign}{so_vi(abs(c['impact_units']))} sp)"

    strong_ups = [c for c in ups if c["impact_units"] >= 0.05][:3]
    strong_downs = [c for c in downs if c["impact_units"] <= -0.05][:2]
    if strong_ups:
        parts.append("Đẩy nhu cầu lên nhiều nhất: " + "; ".join(phrase(c) for c in strong_ups) + ".")
    if strong_downs:
        parts.append("Kéo nhu cầu xuống nhiều nhất: " + "; ".join(phrase(c) for c in strong_downs) + ".")
    if not strong_ups and not strong_downs:
        parts.append("Không có yếu tố nào tác động đáng kể, dự báo nằm sát mức nền.")
    if method == "treeshap":
        parts.append("Lưu ý: SHAP cho biết mô hình đã tính ra con số này như thế nào, chưa phải bằng chứng nhân quả ngoài thực tế.")
    return " ".join(parts)


def build_explanation(local: dict, forecast_daily: list[dict], sku: dict,
                      method: str = "treeshap", target_scope: str | None = None) -> dict:
    """Biến kết quả SHAP thô của ml_pipeline thành gói dữ liệu sẵn sàng cho giao diện."""
    raw_items = local.get("contributions") or []
    base_raw = float(local.get("base_value", 0.0))
    phis = [float(c.get("shap_value", 0.0)) for c in raw_items]
    raw_total = base_raw + sum(phis)
    predicted = float(forecast_daily[0]["p50"])

    link = "identity" if method != "treeshap" else detect_link(raw_total, predicted)
    percents: list[float | None] = [None] * len(phis)
    if link == "log":
        base_units = math.exp(base_raw)
        scale = logarithmic_mean(predicted, base_units)
        impacts = [scale * phi for phi in phis]
        percents = [(math.exp(phi) - 1) * 100 for phi in phis]
    else:
        base_units = base_raw
        impacts = phis
        if link == "unknown":  # không nhận ra thang đo: hiển thị đúng đầu ra thô
            predicted = raw_total

    contributions = []
    for item, phi, impact, pct in zip(raw_items, phis, impacts, percents):
        feature = str(item.get("feature", ""))
        value = item.get("feature_value")
        value = float(value) if value is not None and math.isfinite(float(value)) else None
        contributions.append({
            "feature": feature,
            "label_vi": item.get("label_vi") or feature,
            "group": item.get("group") or "Khác",
            "feature_value": value,
            "feature_value_text": item.get("feature_value_text") or describe_feature_value(feature, value, sku),
            "shap_value": phi,
            "impact_units": impact,
            "impact_pct": pct,
            "direction": "tăng" if impact >= 0 else "giảm",
        })
    contributions.sort(key=lambda c: abs(c["impact_units"]), reverse=True)
    ups = sorted([c for c in contributions if c["impact_units"] > 0], key=lambda c: -c["impact_units"])
    downs = sorted([c for c in contributions if c["impact_units"] < 0], key=lambda c: c["impact_units"])

    return {
        "method": method,
        "link": link,
        "target_scope": target_scope or local.get("target_scope") or "Ngày đầu tiên sau mốc dự báo",
        "target_date": forecast_daily[0]["date"],
        "base_value_raw": base_raw,
        "base_units": base_units,
        "predicted_units": predicted,
        "contributions": contributions,
        "top_increase": ups[:5],
        "top_decrease": downs[:5],
        "waterfall": _waterfall_steps(base_units, predicted, contributions),
        "summary_text_vi": _summary_sentence(sku, forecast_daily[0], base_units, predicted, ups, downs, method),
    }


# ======================================================================================
# MỤC 3. DỰ BÁO DỰ PHÒNG BẰNG THỐNG KÊ (chỉ dùng khi chưa có mô hình)
# ======================================================================================
def statistical_forecast(history: pd.DataFrame, horizon: int) -> tuple[list[dict], dict]:
    """Dự báo mỗi ngày = trung bình 4 lần gần nhất của đúng thứ đó trong tuần.

    Trả về (danh sách dự báo từng ngày, phân rã kiểu 'mức nền + điều chỉnh' cho ngày đầu).
    """
    series = pd.Series(history["units_sold"].to_numpy(dtype=float),
                       index=pd.to_datetime(history["date"])).sort_index()
    recent = series.iloc[-56:]
    last_day = series.index[-1]
    daily = []
    for step in range(1, horizon + 1):
        day = last_day + pd.Timedelta(days=step)
        same_weekday = recent[recent.index.day_of_week == day.day_of_week].to_numpy()
        if same_weekday.size == 0:
            same_weekday = recent.to_numpy()
        p50 = float(same_weekday[-4:].mean())
        daily.append({
            "date": str(day.date()),
            "p50": p50,
            "p10": float(min(np.quantile(same_weekday, 0.10), p50)),
            "p90": float(max(np.quantile(same_weekday, 0.90), p50)),
            "is_weekend": bool(day.day_of_week >= 5),
            "is_holiday_event": False,
        })
    mean_90 = float(series.iloc[-90:].mean())
    mean_28 = float(series.iloc[-28:].mean())
    local = {
        "base_value": mean_90,
        "contributions": [
            {"feature": "xu_huong_28_ngay", "label_vi": "Mức bán 28 ngày gần nhất so với 90 ngày", "group": "Lịch sử tiêu thụ",
             "feature_value": mean_28, "feature_value_text": f"{so_vi(mean_28)} sp/ngày", "shap_value": mean_28 - mean_90},
            {"feature": "hieu_ung_thu", "label_vi": "Chênh lệch của đúng thứ trong tuần", "group": "Lịch",
             "feature_value": daily[0]["p50"], "feature_value_text": f"{so_vi(daily[0]['p50'])} sp",
             "shap_value": daily[0]["p50"] - mean_28},
        ],
    }
    return daily, local


def statistical_inventory(daily: list[dict], history: pd.DataFrame, stock: int,
                          lead_time: int, service_level: float) -> dict:
    """Công thức tồn kho sách giáo khoa: SS = z x sigma_ngày x căn(lead time)."""
    horizon = len(daily)
    mean_daily = sum(d["p50"] for d in daily) / horizon
    sigma_daily = float(np.std(history["units_sold"].to_numpy(dtype=float)[-28:]))
    safety = max(0, math.ceil(NormalDist().inv_cdf(service_level) * sigma_daily * math.sqrt(lead_time)))
    reorder = math.ceil(mean_daily * lead_time + safety)
    quantity = max(0, math.ceil(mean_daily * (lead_time + horizon) + safety - stock))
    days_of_supply = stock / max(mean_daily, 0.001)
    if stock < mean_daily * lead_time:
        status = "CRITICAL_REORDER"
    elif stock <= reorder:
        status = "REORDER_SOON"
    elif days_of_supply > 2 * (lead_time + horizon):
        status = "OVERSTOCK"
    else:
        status = "HEALTHY"
    return {"current_stock": stock, "lead_time_days": lead_time, "safety_stock": safety, "reorder_point": reorder,
            "recommended_order_qty": quantity, "days_of_supply": round(days_of_supply, 2), "status": status}


def normalize_inventory(plan: dict, service_level: float) -> dict:
    """Chấp nhận vài cách đặt tên trường khác nhau từ ml_pipeline và trả về một dạng duy nhất."""
    status = str(plan.get("status", "HEALTHY"))
    dos = plan.get("days_of_supply")
    return {
        "current_stock": int(plan.get("current_stock", plan.get("current_stock_units", 0))),
        "lead_time_days": int(plan.get("lead_time_days", plan.get("default_lead_time_days", 0))),
        "service_level": float(service_level),
        "safety_stock": float(plan.get("safety_stock", 0)),
        "reorder_point": float(plan.get("reorder_point", 0)),
        "recommended_order_qty": float(plan.get("recommended_order_qty", 0)),
        "days_of_supply": float(dos) if dos is not None else None,
        "status": status,
        "status_vi": STATUS_VI.get(status, status),
    }


def normalize_daily(rows: list[dict]) -> list[dict]:
    """Chuẩn hoá danh sách dự báo từng ngày (tên trường + bảo đảm p10 <= p90, không âm)."""
    out = []
    for row in rows:
        p50 = float(row.get("p50", row.get("forecast", row.get("prediction", 0.0))))
        p10 = max(0.0, float(row.get("p10", p50)))
        p90 = max(p10, float(row.get("p90", p50)))
        out.append({"date": str(row["date"])[:10], "p50": p50, "p10": p10, "p90": p90,
                    "is_weekend": bool(row.get("is_weekend", False)),
                    "is_holiday_event": bool(row.get("is_holiday_event", False))})
    return out


def history_points(frame: pd.DataFrame, days: int = 90) -> list[dict]:
    tail = frame.sort_values("date").tail(days)
    return [{"date": str(pd.Timestamp(r.date).date()), "units_sold": float(r.units_sold),
             "sell_price": float(r.sell_price), "is_holiday_event": bool(r.is_holiday_event)}
            for r in tail.itertuples()]


# ======================================================================================
# MỤC 4. KIỂM TRA CHẤT LƯỢNG TỆP CSV TẢI LÊN
# ======================================================================================
REQUIRED_COLUMNS = ["date", "sku_store_id", "cat_id", "store_id", "units_sold", "sell_price"]
MIN_HISTORY_DAYS = 29       # mô hình cần lag_28, tức ít nhất 29 ngày lịch sử
MAX_SPAN_DAYS = 3660        # chặn tệp có ngày gõ nhầm (vd năm 1900) làm phình dữ liệu
MAX_SKUS_PER_UPLOAD = 200


class SkuNotFound(Exception):
    """Mã hàng - cửa hàng không có trong danh mục."""


class UploadError(Exception):
    """Tệp tải lên không dùng được. `message` là câu tiếng Việt hiển thị cho người dùng."""

    def __init__(self, message: str, report: dict | None = None):
        super().__init__(message)
        self.message = message
        self.report = report or {}


def classify_demand(units: np.ndarray) -> str:
    """Phân nhóm Syntetos-Boylan bằng 2 con số: ADI (khoảng cách giữa hai ngày có bán)
    và CV² (độ biến động của lượng bán trong những ngày có bán). Ngưỡng chuẩn: 1,32 và 0,49."""
    nonzero = units[units > 0]
    if nonzero.size == 0:
        return "Intermittent"
    adi = units.size / nonzero.size
    cv2 = float((nonzero.std() / nonzero.mean()) ** 2)
    if adi < 1.32:
        return "Smooth" if cv2 < 0.49 else "Erratic"
    return "Intermittent" if cv2 < 0.49 else "Lumpy"


def _read_csv_bytes(content: bytes) -> pd.DataFrame:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UploadError("Tệp không phải văn bản UTF-8. Trong Excel hãy chọn Lưu dưới dạng > CSV UTF-8.") from exc
    if not text.strip():
        raise UploadError("Tệp rỗng, không có dòng dữ liệu nào.")
    header = text.lstrip().splitlines()[0]
    separator = ";" if header.count(";") > header.count(",") else ","
    try:
        frame = pd.read_csv(io.StringIO(text), sep=separator, dtype=str)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise UploadError(f"Không đọc được tệp CSV: {exc}") from exc
    frame.columns = [str(c).strip().lower() for c in frame.columns]
    return frame


def _parse_dates(column: pd.Series) -> pd.Series:
    """Ưu tiên dạng 2016-05-22; nếu không khớp thì thử dạng Việt Nam 22/05/2016."""
    text = column.astype("string").str.strip()
    parsed = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        missing = parsed.isna()
        if not missing.any():
            break
        parsed.loc[missing] = pd.to_datetime(text[missing], format=fmt, errors="coerce")
    return parsed


def clean_upload(content: bytes) -> tuple[pd.DataFrame, dict]:
    """Đọc + làm sạch CSV. Trả về (bảng sạch, báo cáo chất lượng để hiển thị cho người dùng)."""
    raw = _read_csv_bytes(content)
    missing_columns = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing_columns:
        raise UploadError("Tệp thiếu cột bắt buộc: " + ", ".join(missing_columns) + ". Hãy tải tệp mẫu để xem đúng định dạng.",
                          {"missing_columns": missing_columns})
    if raw.empty:
        raise UploadError("Tệp chỉ có dòng tiêu đề, chưa có dữ liệu bán hàng.")

    data = pd.DataFrame({
        "date": _parse_dates(raw["date"]),
        "sku_store_id": raw["sku_store_id"].astype("string").str.strip(),
        "cat_id": raw["cat_id"].astype("string").str.strip(),
        "store_id": raw["store_id"].astype("string").str.strip(),
        "units_sold": pd.to_numeric(raw["units_sold"], errors="coerce"),
        "sell_price": pd.to_numeric(raw["sell_price"], errors="coerce"),
        "is_holiday_event": (pd.to_numeric(raw["is_holiday_event"], errors="coerce").fillna(0)
                             if "is_holiday_event" in raw.columns else 0),
    })
    # Cột không bắt buộc: tệp có ghi ngày trợ cấp SNAP thì giữ nguyên, không có thì để mô hình tự tra lịch M5.
    optional_flags = [c for c in ("snap_state_day",) if c in raw.columns]
    for col in optional_flags:
        data[col] = pd.to_numeric(raw[col], errors="coerce").fillna(0)

    bad_date = data["date"].isna()
    bad_units = ~np.isfinite(data["units_sold"].astype(float))
    negative = (data["units_sold"] < 0).fillna(False)
    no_sku = data["sku_store_id"].isna() | (data["sku_store_id"] == "")
    keep = ~(bad_date | bad_units | negative | no_sku)
    report: dict[str, Any] = {
        "rows_in": int(len(raw)),
        "invalid_dates": int(bad_date.sum()),
        "invalid_units": int((bad_units & ~bad_date).sum()),
        "negative_units": int(negative.sum()),
        "missing_sku": int(no_sku.sum()),
    }
    data = data[keep].copy()
    if data.empty:
        raise UploadError("Không còn dòng nào dùng được sau khi loại ngày sai, số lượng sai hoặc số lượng âm.", report)

    # Cùng một mã, cùng một ngày mà xuất hiện nhiều dòng -> cộng số bán, lấy giá trung bình.
    report["duplicate_rows"] = int(data.duplicated(["sku_store_id", "date"]).sum())
    data = data.groupby(["sku_store_id", "date"], as_index=False).agg(
        cat_id=("cat_id", "first"), store_id=("store_id", "first"), units_sold=("units_sold", "sum"),
        sell_price=("sell_price", "mean"), is_holiday_event=("is_holiday_event", "max"),
        **{col: (col, "max") for col in optional_flags})

    sku_ids = sorted(data["sku_store_id"].unique())
    report["sku_in"] = len(sku_ids)
    if len(sku_ids) > MAX_SKUS_PER_UPLOAD:
        raise UploadError(f"Tệp có {len(sku_ids)} mã hàng, bản demo nhận tối đa {MAX_SKUS_PER_UPLOAD} mã mỗi lần.", report)

    frames, skipped = [], []
    filled_days = filled_prices = 0
    for sku in sku_ids:
        g = data[data["sku_store_id"] == sku].sort_values("date").set_index("date")
        span = (g.index.max() - g.index.min()).days + 1
        if span > MAX_SPAN_DAYS:
            skipped.append({"sku_store_id": str(sku), "reason": f"khoảng ngày dài bất thường ({span} ngày), có thể có ngày gõ nhầm"})
            continue
        if span < MIN_HISTORY_DAYS:
            skipped.append({"sku_store_id": str(sku), "reason": f"chỉ có {span} ngày lịch sử, cần ít nhất {MIN_HISTORY_DAYS} ngày"})
            continue
        prices = g["sell_price"].where(g["sell_price"] > 0)
        if prices.isna().all():
            skipped.append({"sku_store_id": str(sku), "reason": "không có giá bán hợp lệ"})
            continue

        # Mô hình đếm lùi 7, 14, 28 DÒNG, nên chuỗi phải liền ngày: ngày thiếu được điền là bán 0.
        full = pd.date_range(g.index.min(), g.index.max(), freq="D")
        filled_days += int(len(full) - len(g))
        g = g.assign(sell_price=prices).reindex(full)
        filled_prices += int(g["sell_price"].isna().sum())
        g["sell_price"] = g["sell_price"].ffill().bfill()
        g["units_sold"] = g["units_sold"].fillna(0.0)
        for col in ("is_holiday_event", *optional_flags):
            g[col] = g[col].fillna(0).astype(int)
        for col in ("cat_id", "store_id"):
            g[col] = g[col].ffill().bfill().fillna("UNKNOWN").astype(object)
        g["sku_store_id"] = str(sku)
        # Giá tham chiếu chỉ nhìn về quá khứ (cummax), giống hệt cách chuẩn bị dữ liệu M5.
        g["causal_ref_price"] = g["sell_price"].cummax()
        g["price_discount_pct"] = (g["causal_ref_price"] - g["sell_price"]) / g["causal_ref_price"] * 100
        g["demand_regime"] = classify_demand(g["units_sold"].to_numpy(dtype=float))
        frames.append(g.rename_axis("date").reset_index())

    report["skipped"] = skipped
    report["missing_days_filled"] = filled_days
    report["missing_prices_filled"] = filled_prices
    if not frames:
        raise UploadError("Không có mã hàng nào đủ điều kiện dự báo (cần ít nhất 29 ngày lịch sử và có giá bán).", report)

    clean = pd.concat(frames, ignore_index=True)
    report["rows_used"] = int(len(clean))
    report["sku_forecasted"] = len(frames)
    report["date_min"] = str(clean["date"].min().date())
    report["date_max"] = str(clean["date"].max().date())

    def check(label: str, count: int, ok_text: str, warn_text: str) -> dict:
        return {"label": label, "status": "ok" if count == 0 else "warn",
                "detail": ok_text if count == 0 else warn_text.format(n=so_vi(count, 0))}

    report["checks"] = [
        {"label": "Đủ các cột bắt buộc", "status": "ok", "detail": ", ".join(REQUIRED_COLUMNS)},
        check("Định dạng ngày", report["invalid_dates"], "Tất cả ngày đọc được", "Đã bỏ {n} dòng có ngày không đọc được"),
        check("Số lượng bán là số", report["invalid_units"], "Không có ô trống hay chữ", "Đã bỏ {n} dòng có số lượng trống hoặc không phải số"),
        check("Số lượng không âm", report["negative_units"], "Không có số âm", "Đã bỏ {n} dòng có số lượng âm"),
        check("Trùng mã + ngày", report["duplicate_rows"], "Không có dòng trùng", "Đã gộp {n} dòng trùng (cộng số bán)"),
        check("Chuỗi ngày liên tục", filled_days, "Không thiếu ngày nào", "Đã điền {n} ngày thiếu với số bán = 0"),
        check("Giá bán", filled_prices, "Đủ giá cho mọi ngày", "Đã điền {n} ô giá bằng giá gần nhất"),
        check("Đủ lịch sử để dự báo", len(skipped), f"Cả {len(frames)} mã đều đủ điều kiện", "Bỏ qua {n} mã (xem lý do bên dưới)"),
    ]
    return clean, report


# ======================================================================================
# MỤC 5. LỚP SERVICE ADAPTER
# ======================================================================================
class ServiceAdapter:
    """Cổng duy nhất để main.py lấy dữ liệu, dự báo và giải thích.

    Tham số `artifacts_dir` cho phép bài kiểm thử trỏ sang thư mục rỗng để thử chế độ dự phòng.
    """

    ARTIFACT_FILES = {
        "feature_metadata": "feature_metadata.json",
        "backtest_summary": "metrics/backtest_summary.json",
        "global_shap_summary": "shap/global_shap_summary.json",
        "replenishment_plan_28d": "inventory/replenishment_plan_28d.json",
        "best_point_model": "models/best_point_model.joblib",
    }

    def __init__(self, root: Path = PROJECT_ROOT, artifacts_dir: Path | None = None):
        self.root = Path(root)
        self.data_dir = self.root / "data"
        self.db_path = self.data_dir / "retail_forecast.duckdb"
        self.sample_csv_path = self.data_dir / "sample_enterprise_upload.csv"
        self.official_artifacts_dir = self.root / "artifacts"
        self.artifacts_dir = Path(artifacts_dir) if artifacts_dir else self.official_artifacts_dir

        self._db_lock = threading.Lock()
        self._ml_lock = threading.RLock()
        self._ml_service: Any = None
        self._ml_signature: tuple | None = None
        self._ml_error: str | None = None
        self._json_cache: dict[str, tuple[tuple, Any]] = {}
        self._catalog: list[dict] | None = None
        self._dataset_stats: dict | None = None
        self._fallback_plans: dict[int, list[dict]] = {}
        self._event_names: dict[str, str] | None = None
        self.retrain = RetrainManager(self.root)

    def with_event_names(self, daily: list[dict]) -> list[dict]:
        """Ghi tên lễ/sự kiện vào những ngày dự báo đã được mô hình đánh dấu is_holiday_event."""
        if self._event_names is None:
            names: dict[str, str] = {}
            try:
                calendar = pd.read_csv(self.data_dir / "m5_calendar.csv",
                                       usecols=["date", "event_name_1", "event_name_2"], dtype=str)
            except (FileNotFoundError, ValueError) as exc:
                logger.warning("Không đọc được tên sự kiện từ m5_calendar.csv: %s", exc)
            else:
                for day, first, second in calendar.itertuples(index=False):
                    events = [EVENT_VI.get(e, e) for e in (first, second) if isinstance(e, str) and e]
                    if events:
                        names[day] = ", ".join(events)
            self._event_names = names
        for row in daily:
            if row.get("is_holiday_event"):
                row["event_name_vi"] = self._event_names.get(row["date"])
        return daily

    # ---------------------------------------------------------------- DuckDB (chỉ đọc)
    def query(self, sql: str, params: list | None = None) -> pd.DataFrame:
        """Chạy một câu SELECT. Mở kết nối read_only rồi ĐÓNG NGAY để không giữ khoá tệp."""
        with self._db_lock:
            con = duckdb.connect(str(self.db_path), read_only=True)
            try:
                return con.execute(sql, params or []).df()
            finally:
                con.close()

    def catalog(self) -> list[dict]:
        if self._catalog is None:
            frame = self.query("SELECT * FROM sku_catalog ORDER BY sku_store_id")
            self._catalog = json.loads(frame.to_json(orient="records"))
        return self._catalog

    def sku_info(self, sku_store_id: str) -> dict:
        for row in self.catalog():
            if row["sku_store_id"] == sku_store_id:
                return dict(row)
        raise SkuNotFound(sku_store_id)

    def history(self, sku_store_id: str) -> pd.DataFrame:
        return self.query(
            "SELECT date, units_sold, sell_price, is_holiday_event FROM daily_sales "
            "WHERE sku_store_id = ? ORDER BY date", [sku_store_id])

    # ---------------------------------------------------------- Artifacts (hot reload)
    def load_json(self, key: str) -> Any:
        """Đọc một tệp JSON trong artifacts/. Tệp đổi trên đĩa thì tự đọc lại; chưa có thì trả None."""
        path = self.artifacts_dir / self.ARTIFACT_FILES[key]
        try:
            stat = path.stat()
        except FileNotFoundError:
            self._json_cache.pop(key, None)
            return None
        stamp = (stat.st_mtime_ns, stat.st_size)
        cached = self._json_cache.get(key)
        if cached and cached[0] == stamp:
            return cached[1]
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            # Có thể nhóm ML đang ghi dở tệp: giữ bản cũ nếu có, lần sau đọc lại.
            logger.warning("Chưa đọc được %s: %s", path, exc)
            return cached[1] if cached else None
        self._json_cache[key] = (stamp, value)
        return value

    def get_ml_service(self) -> Any:
        """Trả về ForecastExplainService thật, hoặc None nếu chưa nạp được.

        "Chữ ký" = thời điểm sửa của mã nguồn ml_pipeline + các tệp mô hình. Chữ ký đổi -> nạp lại.
        """
        with self._ml_lock:
            model_dir = self.artifacts_dir / "models"
            if not (model_dir / "best_point_model.joblib").exists():
                self._ml_service, self._ml_signature = None, None
                self._ml_error = "Chưa có artifacts/models/best_point_model.joblib"
                return None
            if self.artifacts_dir.resolve() != self.official_artifacts_dir.resolve():
                self._ml_error = "Mô hình thật chỉ nạp từ thư mục artifacts/ chính thức"
                return None

            files = sorted((self.root / "ml_pipeline").glob("*.py")) + sorted(model_dir.glob("*.joblib"))
            signature = tuple((f.name, f.stat().st_mtime_ns, f.stat().st_size) for f in files)
            if signature == self._ml_signature:
                return self._ml_service
            try:
                importlib.invalidate_caches()
                for name in ("ml_pipeline.features", "ml_pipeline.inventory_policy", "ml_pipeline.inference_service"):
                    if name in sys.modules:
                        importlib.reload(sys.modules[name])
                module = importlib.import_module("ml_pipeline.inference_service")
                self._ml_service = module.ForecastExplainService()
                self._ml_error = None
            except Exception as exc:  # thiếu thư viện, mã đang sửa dở, tệp mô hình hỏng...
                logger.exception("Không nạp được mô hình ML, chuyển sang chế độ dự phòng")
                self._ml_service = None
                self._ml_error = f"{type(exc).__name__}: {exc}"
            self._ml_signature = signature
            return self._ml_service

    # ------------------------------------------------------------------------- /health
    def health(self) -> dict:
        database = {"ok": True, "read_only": True, "rows": 0, "error": None}
        sku_count = 0
        try:
            database["rows"] = int(self.query("SELECT count(*) AS n FROM daily_sales")["n"][0])
            sku_count = len(self.catalog())
        except Exception as exc:
            database.update(ok=False, error=f"{type(exc).__name__}: {exc}")
        service = self.get_ml_service()
        return {
            "status": "ok" if database["ok"] else "degraded",
            "database": database,
            "ml": {"mode": "ml" if service is not None else "fallback",
                   "model_name": getattr(service, "model_name", None),
                   "error": None if service is not None else self._ml_error},
            "artifacts": {key: (self.artifacts_dir / rel).exists() for key, rel in self.ARTIFACT_FILES.items()},
            "sku_count": sku_count,
        }

    # ----------------------------------------------------------------------- /overview
    def dataset_stats(self) -> dict:
        if self._dataset_stats is None:
            row = self.query(
                "SELECT count(*) AS total_rows, count(DISTINCT sku_store_id) AS sku_count, "
                "count(DISTINCT store_id) AS store_count, count(DISTINCT item_id) AS item_count, "
                "min(date) AS date_min, max(date) AS date_max, "
                "avg(CASE WHEN units_sold = 0 THEN 1.0 ELSE 0.0 END) * 100 AS zero_day_pct "
                "FROM daily_sales").iloc[0]
            self._dataset_stats = {
                "name": "M5 Forecasting - Walmart (tập con phân tầng)",
                "total_rows": int(row["total_rows"]),
                "sku_count": int(row["sku_count"]),
                "store_count": int(row["store_count"]),
                "item_count": int(row["item_count"]),
                "date_min": str(pd.Timestamp(row["date_min"]).date()),
                "date_max": str(pd.Timestamp(row["date_max"]).date()),
                "zero_day_pct": float(row["zero_day_pct"]),
            }
        return dict(self._dataset_stats)

    def overview(self, horizon: int) -> dict:
        backtest = self.load_json("backtest_summary")
        model: dict[str, Any] = {"available": False}
        if backtest:
            best = backtest.get("best_model_name")
            table = backtest.get("overall_by_model", {})
            if best in table and BASELINE_MODEL in table:
                m, b = table[best], table[BASELINE_MODEL]
                model = {
                    "available": True,
                    "best_model_name": best,
                    "best_model_label": MODEL_META.get(best, (best, ""))[0],
                    "wape": m["WAPE"], "baseline_wape": b["WAPE"],
                    "wape_improvement_pct": m.get("improvement_vs_seasonal_naive_wape_pct",
                                                  (b["WAPE"] - m["WAPE"]) / b["WAPE"] * 100),
                    "rmse": m["RMSE"], "baseline_rmse": b["RMSE"],
                    "rmse_improvement_pct": m.get("improvement_vs_seasonal_naive_rmse_pct",
                                                  (b["RMSE"] - m["RMSE"]) / b["RMSE"] * 100),
                    "mase": m.get("MASE"),
                    "accuracy_100_minus_wape": 100 - m["WAPE"],
                    "evaluation_scope": backtest.get("evaluation_scope", ""),
                }
        source, rows = self.replenishment_rows(horizon)
        counts = self.count_statuses(rows)
        return {
            "horizon": horizon,
            "dataset": self.dataset_stats(),
            "model": model,
            "inventory": {
                "source": source,
                "status_counts": counts,
                "need_reorder": counts["CRITICAL_REORDER"] + counts["REORDER_SOON"],
                "total_forecast_units": float(sum(r["forecast_sum"] for r in rows)),
                "total_recommended_order_qty": float(sum(r["recommended_order_qty"] for r in rows)),
            },
        }

    # -------------------------------------------- /catalog  và  /replenishment-plan
    def replenishment_rows(self, horizon: int) -> tuple[str, list[dict]]:
        """Bảng kế hoạch nhập hàng cho cả 120 mã, đã sắp xếp việc gấp lên đầu."""
        plans = self.load_json("replenishment_plan_28d")
        if isinstance(plans, dict):
            plans = plans.get("plans") or plans.get("items")
        rows: list[dict] = []
        source = "artifacts"
        if plans:
            by_id = {item["sku_store_id"]: item for item in self.catalog()}
            for plan in plans:
                info = by_id.get(plan.get("sku_store_id"))
                values = (plan.get("by_horizon") or {}).get(str(horizon))
                if values is None and horizon == 28:
                    values = plan
                if info is None or values is None:
                    continue
                rows.append(self._plan_row(info, values, horizon,
                                           values.get("forecast_sum", 0.0), values.get("p10_sum", 0.0), values.get("p90_sum", 0.0),
                                           plan.get("top_positive_drivers_vi") or [], plan.get("top_negative_drivers_vi") or []))
        if not rows:
            source = "fallback"
            rows = self._fallback_rows(horizon)
        rows.sort(key=lambda r: (STATUS_PRIORITY.get(r["status"], 99), -r["recommended_order_qty"]))
        return source, rows

    @staticmethod
    def _plan_row(info: dict, values: dict, horizon: int, forecast_sum: float, p10_sum: float, p90_sum: float,
                  ups: list[str], downs: list[str]) -> dict:
        inventory = normalize_inventory(values, info.get("default_service_level", 0.95))
        return {
            "sku_store_id": info["sku_store_id"], "item_id": info["item_id"], "store_id": info["store_id"],
            "cat_id": info["cat_id"], "cat_name_vi": info.get("cat_name_vi"),
            "demand_regime": info["demand_regime"], "demand_regime_vi": info.get("demand_regime_vi"),
            "horizon": horizon,
            "forecast_sum": float(forecast_sum), "p10_sum": float(p10_sum), "p90_sum": float(p90_sum),
            **inventory,
            "top_positive_drivers_vi": list(ups), "top_negative_drivers_vi": list(downs),
        }

    def _fallback_rows(self, horizon: int) -> list[dict]:
        if horizon not in self._fallback_plans:
            frame = self.query("SELECT sku_store_id, date, units_sold FROM daily_sales "
                               "WHERE date > (SELECT max(date) FROM daily_sales) - INTERVAL 90 DAY "
                               "ORDER BY sku_store_id, date")
            groups = dict(tuple(frame.groupby("sku_store_id")))
            rows = []
            for info in self.catalog():
                history = groups.get(info["sku_store_id"])
                if history is None:
                    continue
                daily, _ = statistical_forecast(history, horizon)
                values = statistical_inventory(daily, history, int(info["current_stock_units"]),
                                               int(info["default_lead_time_days"]), float(info["default_service_level"]))
                rows.append(self._plan_row(info, values, horizon, sum(d["p50"] for d in daily),
                                           sum(d["p10"] for d in daily), sum(d["p90"] for d in daily), [], []))
            self._fallback_plans[horizon] = rows
        return [dict(r) for r in self._fallback_plans[horizon]]

    @staticmethod
    def count_statuses(rows: list[dict]) -> dict[str, int]:
        counts = {code: 0 for code in STATUS_VI}
        for row in rows:
            counts[row["status"]] = counts.get(row["status"], 0) + 1
        return counts

    @staticmethod
    def matches(row: dict, store_id: str | None, cat_id: str | None, demand_regime: str | None,
                status: str | None, q: str | None) -> bool:
        if store_id and row.get("store_id") != store_id:
            return False
        if cat_id and row.get("cat_id") != cat_id:
            return False
        if demand_regime and row.get("demand_regime") != demand_regime:
            return False
        if status and row.get("status") not in status.split(","):
            return False
        if q and q.strip().lower() not in str(row.get("sku_store_id", "")).lower():
            return False
        return True

    def list_catalog(self, horizon: int, **filters: str | None) -> dict:
        _, plan_rows = self.replenishment_rows(horizon)
        status_by_id = {r["sku_store_id"]: r["status"] for r in plan_rows}
        items = []
        for info in self.catalog():
            status = status_by_id.get(info["sku_store_id"], "")
            row = {**info, "status": status, "status_vi": STATUS_VI.get(status, status)}
            if self.matches(row, **filters):
                items.append(row)

        def options(field: str, label) -> list[dict]:
            counts: dict[str, int] = {}
            for info in self.catalog():
                counts[info[field]] = counts.get(info[field], 0) + 1
            return [{"value": v, "label": label(v), "count": n} for v, n in sorted(counts.items())]

        status_counts = self.count_statuses(plan_rows)
        return {
            "total": len(items),
            "items": items,
            "options": {
                "stores": options("store_id", str),
                "categories": options("cat_id", lambda v: CATEGORY_VI.get(v, v)),
                "regimes": options("demand_regime", lambda v: REGIME_VI.get(v, v)),
                "statuses": [{"value": code, "label": label, "count": status_counts.get(code, 0)}
                             for code, label in STATUS_VI.items()],
            },
        }

    def replenishment_plan(self, horizon: int, **filters: str | None) -> dict:
        source, rows = self.replenishment_rows(horizon)
        rows = [r for r in rows if self.matches(r, **filters)]
        return {"horizon": horizon, "source": source, "total": len(rows),
                "status_counts": self.count_statuses(rows), "items": rows}

    @staticmethod
    def rows_to_csv(rows: list[dict], delimiter: str = ",") -> bytes:
        """Xuất CSV có BOM (3 byte đánh dấu UTF-8) để Excel hiển thị đúng tiếng Việt có dấu.

        Excel cài vùng Việt Nam dùng dấu ';' ngăn cột và dấu ',' cho số lẻ, nên có 2 kiểu xuất.
        """
        def num(value: float | None, digits: int = 1) -> str:
            if value is None:
                return ""
            text = f"{value:.{digits}f}"
            return text.replace(".", ",") if delimiter == ";" else text

        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\r\n")
        writer.writerow(["Mã hàng - cửa hàng", "Mã sản phẩm", "Cửa hàng", "Ngành hàng", "Nhóm nhu cầu",
                         "Tầm nhìn (ngày)", "Dự báo nhu cầu (sp)", "Tổng cận dưới P10 (sp)", "Tổng cận trên P90 (sp)",
                         "Tồn kho hiện tại (sp)", "Thời gian chờ hàng (ngày)", "Mức phục vụ (%)", "Tồn kho an toàn (sp)",
                         "Điểm đặt hàng lại (sp)", "Đề xuất nhập (sp)", "Số ngày đủ bán", "Mức cảnh báo",
                         "Yếu tố đẩy nhu cầu tăng", "Yếu tố kéo nhu cầu giảm"])
        for r in rows:
            writer.writerow([r["sku_store_id"], r["item_id"], r["store_id"],
                             CATEGORY_VI.get(r["cat_id"], r["cat_id"]), REGIME_VI.get(r["demand_regime"], r["demand_regime"]),
                             r["horizon"], num(r["forecast_sum"]), num(r["p10_sum"]), num(r["p90_sum"]),
                             r["current_stock"], r["lead_time_days"], num(r["service_level"] * 100, 0),
                             num(r["safety_stock"], 0), num(r["reorder_point"], 0), num(r["recommended_order_qty"], 0),
                             num(r["days_of_supply"]), r["status_vi"],
                             " | ".join(r["top_positive_drivers_vi"]), " | ".join(r["top_negative_drivers_vi"])])
        return ("\ufeff" + buffer.getvalue()).encode("utf-8")

    # --------------------------------------------------------------- /forecast-explain
    def forecast_explain(self, request: Any) -> dict:
        started = time.perf_counter()
        sku = self.sku_info(request.sku_store_id)

        # Trường nào người dùng không chỉnh thì lấy mặc định trong danh mục.
        defaults = {"current_stock": int(sku["current_stock_units"]),
                    "lead_time_days": int(sku["default_lead_time_days"]),
                    "service_level": float(sku.get("default_service_level") or 0.95)}
        chosen = {key: (getattr(request, key) if getattr(request, key) is not None else value)
                  for key, value in defaults.items()}
        is_what_if = chosen != defaults or request.price_change_pct != 0 or request.force_promo is not None

        engine, raw, raw_baseline = "fallback", None, None
        service = self.get_ml_service()
        if service is not None:
            try:
                with self._ml_lock:
                    raw = service.forecast_sku(request.sku_store_id, horizon=request.horizon,
                                               price_change_pct=request.price_change_pct,
                                               force_promo=request.force_promo, **chosen)
                    if is_what_if:
                        raw_baseline = service.forecast_sku(request.sku_store_id, horizon=request.horizon, **defaults)
                engine = "ml"
            except Exception as exc:
                logger.exception("forecast_sku lỗi, dùng dự phòng cho lượt này")
                self._ml_error = f"{type(exc).__name__}: {exc}"
                raw = raw_baseline = None

        history = self.history(request.sku_store_id)
        if engine == "ml":
            daily = self.with_event_names(normalize_daily(raw["forecast_daily"]))
            inventory = normalize_inventory(raw["inventory_plan"], chosen["service_level"])
            explanation = build_explanation(raw["local_shap"], daily, sku)
            model_name = (raw.get("forecast_summary") or {}).get("model_name") or getattr(service, "model_name", "ML")
        else:
            daily, local = statistical_forecast(history, request.horizon)
            inventory = normalize_inventory(
                statistical_inventory(daily, history, chosen["current_stock"], chosen["lead_time_days"], chosen["service_level"]),
                chosen["service_level"])
            explanation = build_explanation(local, daily, sku, method="thong_ke_du_phong")
            model_name = "Dự phòng thống kê"

        baseline = None
        if is_what_if:
            if raw_baseline is not None:
                base_daily = normalize_daily(raw_baseline["forecast_daily"])
                base_inventory = normalize_inventory(raw_baseline["inventory_plan"], defaults["service_level"])
            else:
                base_daily, _ = statistical_forecast(history, request.horizon)
                base_inventory = normalize_inventory(
                    statistical_inventory(base_daily, history, defaults["current_stock"], defaults["lead_time_days"], defaults["service_level"]),
                    defaults["service_level"])
            baseline = {"total_p50": sum(d["p50"] for d in base_daily),
                        "p50_daily": [d["p50"] for d in base_daily], "inventory_plan": base_inventory}

        summary = {"horizon": request.horizon, "model_name": model_name,
                   "total_p50": sum(d["p50"] for d in daily),
                   "total_p10": sum(d["p10"] for d in daily),
                   "total_p90": sum(d["p90"] for d in daily)}
        return {
            "engine": engine,
            "sku_info": sku,
            "history_90d": history_points(history, 90),
            "forecast_daily": daily,
            "forecast_summary": summary,
            "inventory_plan": inventory,
            "local_shap": explanation,
            "baseline": baseline,
            "what_if_notes": self._what_if_notes(request, sku, engine, summary["total_p50"], baseline),
            "historical_error": self._historical_error(sku["demand_regime"]) if engine == "ml" else None,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }

    @staticmethod
    def _what_if_notes(request: Any, sku: dict, engine: str, total: float, baseline: dict | None) -> list[str]:
        notes = []
        touches_model = request.price_change_pct != 0 or request.force_promo is not None
        if not touches_model or baseline is None:
            return notes
        if engine != "ml":
            return ["Đang ở chế độ dự phòng thống kê nên giá và khuyến mãi chưa tác động tới dự báo."]
        delta = total - baseline["total_p50"]
        if abs(delta) < 0.05:
            notes.append("Với mã này, thay đổi vừa chọn gần như không làm mô hình đổi dự báo. "
                         "Mô hình cây chỉ phản ứng khi giá trị vượt qua một ngưỡng nó đã học.")
        else:
            verb = "tăng" if delta > 0 else "giảm"
            notes.append(f"Với kịch bản này, mô hình dự báo tổng nhu cầu {verb} {so_vi(abs(delta))} sản phẩm so với kịch bản gốc. "
                         "Đây là phản ứng của mô hình, chưa phải độ co giãn giá đã kiểm chứng.")
        if request.force_promo is True and sku.get("cat_id") != "FOODS":
            notes.append("Cờ khuyến mãi trong bộ M5 là ngày trợ cấp SNAP cho thực phẩm. Bật cờ này cho ngành hàng khác là ngoại suy.")
        return notes

    def _historical_error(self, regime: str) -> dict | None:
        """Sai số lịch sử của mô hình trên nhóm nhu cầu chứa mã đang xem (từ tập kiểm thử cuối)."""
        backtest = self.load_json("backtest_summary")
        if not backtest:
            return None
        best = backtest.get("best_model_name")
        metrics = (backtest.get("by_demand_regime", {}).get(regime) or {}).get(best)
        if not metrics:
            return None
        return {"demand_regime": regime, "demand_regime_label": REGIME_VI.get(regime, regime),
                "model_label": MODEL_META.get(best, (best, ""))[0],
                "WAPE": metrics["WAPE"], "MAE": metrics["MAE"], "MASE": metrics.get("MASE")}

    # ----------------------------------------------------- /analytics/backtest, global-shap
    def backtest(self) -> dict:
        data = self.load_json("backtest_summary")
        if not data:
            return {"available": False,
                    "message": "Chưa có artifacts/metrics/backtest_summary.json. Hãy chạy: python -m ml_pipeline.run_all"}
        best = data.get("best_model_name")
        dm_tests = data.get("diebold_mariano_tests", {})

        def describe(key: str, metrics: dict) -> dict:
            label, family = MODEL_META.get(key, (key, "Khác"))
            return {"key": key, "label": label, "family": family, "is_best": key == best,
                    "is_baseline": key == BASELINE_MODEL, "dm": dm_tests.get(key), **metrics}

        overall = data.get("overall_by_model", {})
        point_models = [describe(k, v) for k, v in overall.items() if k not in INTERVAL_MODELS]
        interval_models = [describe(k, v) for k, v in overall.items() if k in INTERVAL_MODELS]

        fold_dates = {}
        try:
            manifest = json.loads((self.data_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
            fold_dates = {f["fold_id"]: f for f in manifest.get("rolling_origin_folds", [])}
        except FileNotFoundError:
            pass
        folds = []
        for index, fold in enumerate(data.get("folds", []), start=1):
            meta = fold_dates.get(fold["fold_id"], {})
            holdout = meta.get("role") == "final_holdout_test"
            folds.append({
                "fold_id": fold["fold_id"],
                "label": f"Cửa sổ {index}" + (" (kiểm thử cuối)" if holdout else ""),
                "train_end": meta.get("train_end"), "test_start": meta.get("test_start"), "test_end": meta.get("test_end"),
                "train_rows": fold.get("train_rows"),
                "metrics": {k: v for k, v in fold.get("metrics", {}).items() if k not in INTERVAL_MODELS},
            })

        failures = []
        for case in data.get("failure_cases", []):
            predicted = case.get("predicted", case.get(best))
            failures.append({"sku_store_id": case.get("sku_store_id"), "date": str(case.get("date"))[:10],
                             "demand_regime": case.get("demand_regime"), "cat_id": case.get("cat_id"),
                             "actual": case.get("y", case.get("actual")), "predicted": predicted,
                             "abs_error": case.get("abs_error")})

        def only_point(section: dict) -> dict:
            return {name: {k: v for k, v in models.items() if k not in INTERVAL_MODELS} for name, models in section.items()}

        return {
            "available": True,
            "evaluation_scope": data.get("evaluation_scope", ""),
            "best_model_name": best,
            "baseline_model_name": BASELINE_MODEL,
            "model_labels": {k: v[0] for k, v in MODEL_META.items()},
            "regime_labels": REGIME_VI,
            "category_labels": CATEGORY_VI,
            "point_models": point_models,
            "interval_models": interval_models,
            "by_horizon": only_point(data.get("by_horizon", {})),
            "by_demand_regime": only_point(data.get("by_demand_regime", {})),
            "by_category": only_point(data.get("by_category", {})),
            "folds": folds,
            "failure_cases": failures,
            "honest_notes": self._honest_notes(data),
            "note": data.get("note", ""),
        }

    @staticmethod
    def _honest_notes(data: dict) -> list[str]:
        """Những điểm KHÔNG đẹp của kết quả, rút tự động từ số liệu, để sinh viên chủ động nói trước Hội đồng."""
        notes = []
        best = data.get("best_model_name")
        overall = data.get("overall_by_model", {})
        label = MODEL_META.get(best, (best, ""))[0]
        base = overall.get(BASELINE_MODEL)
        chosen = overall.get(best)
        if base and chosen and chosen["sMAPE"] > base["sMAPE"]:
            notes.append(f"sMAPE của {label} là {so_vi(chosen['sMAPE'])}%, CAO HƠN Seasonal Naive ({so_vi(base['sMAPE'])}%). "
                         "Lý do: với ngày bán 0, chỉ cần dự báo một số dương rất nhỏ là sMAPE tính sai 200%. "
                         "Vì vậy đề tài lấy WAPE và RMSE làm chỉ số chính.")
        for regime, models in data.get("by_demand_regime", {}).items():
            candidates = {k: v["WAPE"] for k, v in models.items() if k not in INTERVAL_MODELS}
            if not candidates or best not in candidates:
                continue
            winner = min(candidates, key=candidates.get)
            if winner != best:
                notes.append(f"Nhóm {REGIME_VI.get(regime, regime)}: {MODEL_META.get(winner, (winner, ''))[0]} có WAPE "
                             f"{so_vi(candidates[winner], 2)}%, tốt hơn {label} ({so_vi(candidates[best], 2)}%). "
                             "Không có mô hình nào thắng ở mọi nhóm hàng.")
        others = {k: v["WAPE"] for k, v in overall.items() if k not in INTERVAL_MODELS}
        if others and best in others:
            winner = min(others, key=others.get)
            if winner != best:
                notes.append(f"Trên cửa sổ kiểm thử cuối, {MODEL_META.get(winner, (winner, ''))[0]} có WAPE {so_vi(others[winner], 3)}%, "
                             f"nhỉnh hơn {label} ({so_vi(others[best], 3)}%). {label} vẫn được chọn vì việc chọn mô hình "
                             "chỉ dựa trên 3 cửa sổ xác thực, không được nhìn vào cửa sổ kiểm thử cuối.")
        if chosen:
            notes.append(f"WAPE {so_vi(chosen['WAPE'])}% vẫn là mức sai số lớn khi dự báo từng mã, từng ngày. "
                         "Đề tài khẳng định GIẢM sai số so với baseline, không khẳng định dự báo chính xác tuyệt đối.")
        notes.append("Kiểm định Diebold-Mariano ở đây gộp mọi mã và ngày, các quan sát không độc lập với nhau, "
                     "nên p-value chỉ mang tính tham khảo.")
        return notes

    def global_shap(self) -> dict:
        data = self.load_json("global_shap_summary")
        if not data:
            return {"available": False,
                    "message": "Chưa có artifacts/shap/global_shap_summary.json. Hãy chạy: python -m ml_pipeline.run_all"}
        importance = sorted(data.get("global_importance", []), key=lambda f: f.get("mean_abs_shap", 0), reverse=True)
        labels = {f["feature"]: f.get("label_vi", f["feature"]) for f in importance}
        groups = data.get("group_importance_by_fold", {})
        return {
            "available": True,
            "importance": importance,
            "feature_labels": labels,
            "beeswarm_samples": data.get("beeswarm_samples", []),
            "group_importance_by_fold": [{"fold_id": fold, "groups": values} for fold, values in groups.items()],
            "stability": {
                "spearman_rank_corr_mean": data.get("spearman_rank_corr_mean"),
                "top5_jaccard_mean": data.get("top5_jaccard_mean"),
                "group_spearman_rank_corr_mean": data.get("group_spearman_rank_corr_mean"),
            },
            "vif": data.get("vif", {}),
            "note": data.get("note", ""),
            "scale_note": "Với mô hình Tweedie, giá trị SHAP nằm trên thang log: |SHAP| = 0,10 tương ứng "
                          "nhân dự báo với khoảng 1,105 lần (tăng khoảng 10,5%).",
        }

    # --------------------------------------------------------------- /upload-csv-forecast
    def upload_forecast(self, content: bytes, horizon: int) -> dict:
        started = time.perf_counter()
        clean, report = clean_upload(content)

        engine, ml_results = "fallback", {}
        service = self.get_ml_service()
        if service is not None:
            try:
                with self._ml_lock:
                    result = service.forecast_custom_csv(clean.copy(), horizon=horizon)
                ml_results = {str(f["sku_store_id"]): f for f in result.get("forecasts", [])}
                if ml_results:
                    engine = "ml"
            except Exception as exc:
                logger.exception("forecast_custom_csv lỗi, dùng dự phòng cho tệp này")
                self._ml_error = f"{type(exc).__name__}: {exc}"

        forecasts = []
        for sku_id, frame in clean.groupby("sku_store_id", sort=True):
            first = frame.iloc[0]
            info = {"sku_store_id": str(sku_id), "store_id": str(first["store_id"]), "cat_id": str(first["cat_id"]),
                    "demand_regime": str(first["demand_regime"])}
            raw = ml_results.get(str(sku_id))
            if engine == "ml" and raw is None:
                report["skipped"].append({"sku_store_id": str(sku_id), "reason": "mô hình không trả kết quả cho mã này"})
                continue
            if raw is not None:
                daily = self.with_event_names(normalize_daily(raw["forecast_daily"]))
                explanation = build_explanation(raw["local_shap"], daily, info)
                model_name = (raw.get("forecast_summary") or {}).get("model_name") or getattr(service, "model_name", "ML")
            else:
                daily, local = statistical_forecast(frame, horizon)
                explanation = build_explanation(local, daily, info, method="thong_ke_du_phong")
                model_name = "Dự phòng thống kê"
            forecasts.append({
                **info,
                "demand_regime_vi": REGIME_VI.get(info["demand_regime"], info["demand_regime"]),
                "history_90d": history_points(frame, 90),
                "forecast_daily": daily,
                "forecast_summary": {"horizon": horizon, "model_name": model_name,
                                     "total_p50": sum(d["p50"] for d in daily),
                                     "total_p10": sum(d["p10"] for d in daily),
                                     "total_p90": sum(d["p90"] for d in daily)},
                "local_shap": explanation,
            })
        report["sku_forecasted"] = len(forecasts)
        return {"engine": engine, "horizon": horizon, "quality": report, "forecasts": forecasts,
                "note": "Mô hình được huấn luyện trên dữ liệu M5 (Walmart, Mỹ). Với dữ liệu doanh nghiệp khác, "
                        "kết quả chỉ để tham khảo cho tới khi huấn luyện lại trên chính dữ liệu đó.",
                "latency_ms": round((time.perf_counter() - started) * 1000, 1)}


# ======================================================================================
# MỤC 6. HUẤN LUYỆN LẠI (vai trò Chuyên viên phân tích)
# ======================================================================================
class RetrainManager:
    """Chạy lại toàn bộ `ml_pipeline.run_all` ở nền, trong MỘT THƯ MỤC RIÊNG.

    Vì sao chạy ở thư mục riêng? Số liệu trong `artifacts/` là số đã ghi vào quyển báo cáo.
    Bấm nút trên Web không được phép âm thầm ghi đè chúng. Ta copy mã + dữ liệu sang
    `backend/.retrain_runs/latest/`, huấn luyện ở đó, rồi so kết quả mới với kết quả chính thức.
    """

    DATA_FILES = ["m5_panel_131k.parquet", "dataset_manifest.json", "sku_catalog.json", "m5_calendar.csv"]

    def __init__(self, root: Path, runs_dir: Path | None = None, command: list[str] | None = None,
                 timeout_sec: int = 1800):
        self.root = Path(root)
        self.runs_dir = Path(runs_dir) if runs_dir else self.root / "backend" / ".retrain_runs"
        self.command = command or [sys.executable, "-B", "-m", "ml_pipeline.run_all"]
        self.timeout_sec = timeout_sec
        self._lock = threading.Lock()
        self._state: dict[str, Any] = {"state": "idle", "message": "Chưa chạy lần nào trong phiên này.", "comparison": None}
        self._started = 0.0

    def status(self) -> dict:
        with self._lock:
            state = dict(self._state)
            if state["state"] == "running":
                state["elapsed_sec"] = round(time.time() - self._started, 1)
            return state

    def start(self) -> tuple[dict, bool]:
        """Trả về (trạng thái, có_vừa_khởi_động_không). Mỗi lúc chỉ cho một lần huấn luyện."""
        with self._lock:
            if self._state["state"] == "running":
                return dict(self._state), False
            self._started = time.time()
            self._state = {"state": "running", "message": "Đang huấn luyện lại 4 cửa sổ thời gian...", "comparison": None}
        threading.Thread(target=self._run, daemon=True).start()
        return self.status(), True

    def _finish(self, state: str, message: str, comparison: dict | None = None) -> None:
        with self._lock:
            self._state = {"state": state, "message": message, "comparison": comparison,
                           "elapsed_sec": round(time.time() - self._started, 1)}

    def _run(self) -> None:
        work = self.runs_dir / "latest"
        try:
            shutil.rmtree(work, ignore_errors=True)
            (work / "data").mkdir(parents=True, exist_ok=True)
            (work / "artifacts").mkdir(exist_ok=True)
            shutil.copytree(self.root / "ml_pipeline", work / "ml_pipeline",
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            for name in self.DATA_FILES:
                shutil.copy2(self.root / "data" / name, work / "data" / name)

            log_path = work / "retrain.log"
            with open(log_path, "w", encoding="utf-8") as log:
                completed = subprocess.run(self.command, cwd=work, stdout=log, stderr=subprocess.STDOUT,
                                           timeout=self.timeout_sec,
                                           env={**os.environ, "PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"})
            if completed.returncode != 0:
                tail = log_path.read_text(encoding="utf-8", errors="replace")[-600:]
                self._finish("failed", f"Huấn luyện dừng với lỗi (mã {completed.returncode}):\n{tail}")
                return
            self._finish("done", "Huấn luyện lại xong. Kết quả chính thức trong artifacts/ không bị thay đổi.",
                         self._compare(work))
        except subprocess.TimeoutExpired:
            self._finish("failed", f"Huấn luyện quá {self.timeout_sec // 60} phút nên đã dừng.")
        except Exception as exc:
            logger.exception("Huấn luyện lại gặp lỗi")
            self._finish("failed", f"{type(exc).__name__}: {exc}")

    def _compare(self, work: Path) -> dict | None:
        rel = Path("artifacts") / "metrics" / "backtest_summary.json"
        try:
            new = json.loads((work / rel).read_text(encoding="utf-8"))
            old = json.loads((self.root / rel).read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return None

        def pick(data: dict) -> dict:
            best = data["best_model_name"]
            m = data["overall_by_model"][best]
            return {"model": MODEL_META.get(best, (best, ""))[0], "WAPE": m["WAPE"], "RMSE": m["RMSE"], "MAE": m["MAE"]}

        return {"official": pick(old), "retrained": pick(new)}
