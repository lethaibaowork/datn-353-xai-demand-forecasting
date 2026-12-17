"""Giao diện suy luận nhanh cho FastAPI và CSV doanh nghiệp."""

from __future__ import annotations
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import shap
from .features import LABELS, make_origin_features
from .inventory_policy import plan

ROOT = Path(__file__).resolve().parents[1]


class ForecastExplainService:
    def __init__(self):
        """Nạp mô hình, panel, danh mục và lịch M5 một lần khi mở dịch vụ."""
        m = ROOT / "artifacts" / "models"
        obj = joblib.load(m / "best_point_model.joblib")
        self.model = obj["model"]
        self.encoder = obj["encoder"]
        self.model_name = obj["name"]
        self.q10 = joblib.load(m / "quantile_p10_model.joblib")
        self.q90 = joblib.load(m / "quantile_p90_model.joblib")
        self.explainer = shap.TreeExplainer(self.model)
        self.df = pd.read_parquet(ROOT / "data" / "m5_panel_131k.parquet").sort_values(
            ["sku_store_id", "date"]
        )
        self.groups = {
            k: g.reset_index(drop=True) for k, g in self.df.groupby("sku_store_id")
        }
        self.catalog = {
            x["sku_store_id"]: x
            for x in json.loads(
                (ROOT / "data" / "sku_catalog.json").read_text(encoding="utf-8")
            )
        }
        calendar_path = ROOT / "data" / "m5_calendar.csv"
        if calendar_path.exists():
            calendar = pd.read_csv(calendar_path, parse_dates=["date"])
        else:
            # Bản sao huấn luyện cô lập của backend chỉ chép bảng panel.
            calendar = pd.DataFrame(
                columns=["date", "is_holiday_event", "snap_CA", "snap_TX", "snap_WI"]
            )
        self.calendar = calendar.set_index("date")

    def _calendar_row(self, date, store_id):
        """Tra sự kiện đã công bố và lịch SNAP theo bang cửa hàng."""
        day = pd.Timestamp(date).normalize()
        if day not in self.calendar.index:
            return None
        row = self.calendar.loc[day]
        state = str(store_id).split("_")[0]
        snap_col = f"snap_{state}"
        return {
            "is_holiday_event": int(row["is_holiday_event"]),
            "snap_state_day": int(row[snap_col]) if snap_col in row else 0,
        }

    def _forecast(
        self,
        hist,
        horizon,
        current_stock,
        lead_time,
        service_level,
        price_change_pct=0,
        force_promo=None,
    ):
        """Tạo đặc trưng tương lai và trả dự báo, giải thích, tồn kho."""
        last = hist.iloc[-1]
        dates = pd.date_range(
            pd.Timestamp(last.date) + pd.Timedelta(days=1), periods=horizon
        )
        store_id = last["store_id"]
        future = pd.DataFrame(
            [
                {
                    "date": date,
                    **(
                        self._calendar_row(date, store_id)
                        or {
                            "is_holiday_event": 0,
                            "snap_state_day": 0,
                        }
                    ),
                }
                for date in dates
            ]
        )
        X = make_origin_features(
            hist, future, self.encoder, price_change_pct, force_promo
        )
        p = np.maximum(0, self.model.predict(X))
        lo = np.maximum(0, self.q10.predict(X))
        hi = np.maximum(lo, self.q90.predict(X))
        daily = [
            {
                "date": str(d.date()),
                "p50": float(v),
                "p10": float(a),
                "p90": float(b),
                "is_weekend": bool(d.day_of_week >= 5),
                "is_holiday_event": bool(future.iloc[i]["is_holiday_event"]),
            }
            for i, (d, v, a, b) in enumerate(zip(dates, p, lo, hi))
        ]
        sv = self.explainer.shap_values(X.iloc[:1])[0]
        base = float(np.asarray(self.explainer.expected_value).reshape(-1)[0])
        contributions = [
            {
                "feature": f,
                "label_vi": LABELS[f][0],
                "group": LABELS[f][1],
                "feature_value": float(X.iloc[0][f]),
                "shap_value": float(v),
                "direction": "tăng" if v >= 0 else "giảm",
            }
            for f, v in zip(X.columns, sv)
        ]
        contributions.sort(key=lambda z: abs(z["shap_value"]), reverse=True)
        inventory = plan(p, lo, hi, current_stock, lead_time, service_level)
        return {
            "forecast_daily": daily,
            "forecast_summary": {
                "horizon": horizon,
                "total_p50": float(p.sum()),
                "total_p10": float(lo.sum()),
                "total_p90": float(hi.sum()),
                "model_name": self.model_name,
            },
            "inventory_plan": inventory,
            "local_shap": {
                "base_value": base,
                "predicted_value": float(base + sv.sum()),
                "target_scope": "Ngày đầu tiên sau mốc dự báo",
                "contributions": contributions,
                "summary_text_vi": "Nhu cầu ngày đầu chịu tác động mạnh nhất từ "
                + ", ".join(c["label_vi"] for c in contributions[:3])
                + " trong điều kiện dữ liệu hiện có.",
            },
        }

    def forecast_sku(
        self,
        sku_store_id: str,
        horizon: int = 14,
        current_stock: int | None = None,
        lead_time_days: int | None = None,
        service_level: float = 0.95,
        price_change_pct: float = 0,
        force_promo: bool | None = None,
    ) -> dict:
        """Dự báo một mã hàng có sẵn trong panel M5."""
        if horizon not in (7, 14, 28):
            raise ValueError("horizon phải là 7, 14 hoặc 28")
        if sku_store_id not in self.groups:
            raise KeyError(sku_store_id)
        hist = self.groups[sku_store_id]
        cat = self.catalog[sku_store_id]
        result = self._forecast(
            hist,
            horizon,
            current_stock if current_stock is not None else cat["current_stock_units"],
            (
                lead_time_days
                if lead_time_days is not None
                else cat["default_lead_time_days"]
            ),
            service_level,
            price_change_pct,
            force_promo,
        )
        result["sku_info"] = cat
        result["history_90d"] = [
            {
                "date": str(r.date.date()),
                "units_sold": int(r.units_sold),
                "sell_price": float(r.sell_price),
                "is_holiday_event": bool(r.is_holiday_event),
            }
            for r in hist.tail(90).itertuples()
        ]
        return result

    def forecast_custom_csv(self, df: pd.DataFrame, horizon: int = 14) -> dict:
        """Dự báo CSV ngoài và báo rõ mã bị bỏ hoặc cột phải mặc định."""
        required = {
            "date",
            "sku_store_id",
            "cat_id",
            "store_id",
            "units_sold",
            "sell_price",
        }
        missing = sorted(required - set(df.columns))
        if missing:
            return {
                "validation": {"valid": False, "missing_columns": missing},
                "forecasts": [],
            }
        data = df.copy()
        data["date"] = pd.to_datetime(data.date, errors="coerce")
        if data.date.isna().any():
            return {
                "validation": {"valid": False, "error": "Ngày không hợp lệ"},
                "forecasts": [],
            }
        outs = []
        skipped_short_skus = []
        warnings = []
        for sku, g in data.groupby("sku_store_id"):
            g = g.sort_values("date").copy()
            if len(g) < 29:
                skipped_short_skus.append(str(sku))
                continue
            if "demand_regime" not in g:
                g["demand_regime"] = "Smooth"
                warnings.append(f"{sku}: demand_regime mặc định Smooth")
            if "price_discount_pct" not in g:
                g["price_discount_pct"] = 0.0
                warnings.append(f"{sku}: price_discount_pct mặc định 0")
            if "causal_ref_price" not in g:
                g["causal_ref_price"] = g.sell_price.cummax()
                warnings.append(
                    f"{sku}: causal_ref_price suy từ giá cao nhất đến ngày đó"
                )
            for col in ("is_holiday_event", "snap_state_day"):
                if col not in g:
                    g[col] = [
                        (self._calendar_row(d, s) or {}).get(col, 0)
                        for d, s in zip(g["date"], g["store_id"])
                    ]
                    warnings.append(f"{sku}: {col} tra lịch M5; ngoài lịch mặc định 0")
            out = self._forecast(g, horizon, 0, 7, 0.95)
            outs.append({"sku_store_id": sku, **out})
        return {
            "validation": {
                "valid": bool(outs),
                "rows": len(data),
                "sku_count": len(outs),
                "missing_columns": [],
                "skipped_short_skus": skipped_short_skus,
                "warnings": warnings,
            },
            "forecasts": outs,
        }

    def predict_and_explain(
        self, sku_store_id: str, horizon: int = 14, overrides: dict | None = None
    ) -> dict:
        """Tên tương thích cho lớp gọi dịch vụ cũ."""
        return self.forecast_sku(sku_store_id, horizon, **(overrides or {}))

    def forecast_uploaded_csv(self, df: pd.DataFrame, horizon: int = 14) -> dict:
        """Tên tương thích cho luồng tải CSV từ backend."""
        return self.forecast_custom_csv(df, horizon)
