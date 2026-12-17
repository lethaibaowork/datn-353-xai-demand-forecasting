"""Đặc trưng dự báo trực tiếp: mọi thống kê bán hàng dừng tại ngày origin."""

from __future__ import annotations
import numpy as np
import pandas as pd

LABELS = {
    "lag_7": ("Doanh số 7 ngày trước mốc dự báo", "Lịch sử tiêu thụ"),
    "lag_14": ("Doanh số 14 ngày trước mốc dự báo", "Lịch sử tiêu thụ"),
    "lag_21": ("Doanh số 21 ngày trước mốc dự báo", "Lịch sử tiêu thụ"),
    "lag_28": ("Doanh số 28 ngày trước mốc dự báo", "Lịch sử tiêu thụ"),
    "rolling_mean_7": ("Doanh số trung bình 7 ngày đã biết", "Lịch sử tiêu thụ"),
    "rolling_mean_14": ("Doanh số trung bình 14 ngày đã biết", "Lịch sử tiêu thụ"),
    "rolling_mean_28": ("Doanh số trung bình 28 ngày đã biết", "Lịch sử tiêu thụ"),
    "rolling_std_7": ("Độ biến động 7 ngày đã biết", "Lịch sử tiêu thụ"),
    "rolling_std_28": ("Độ biến động 28 ngày đã biết", "Lịch sử tiêu thụ"),
    "nonzero_rate_28": ("Tỷ lệ ngày có bán trong 28 ngày", "Lịch sử tiêu thụ"),
    "step": ("Số ngày từ mốc dự báo", "Tầm nhìn"),
    "wday": ("Thứ trong tuần của ngày cần dự báo", "Lịch"),
    "month": ("Tháng của ngày cần dự báo", "Lịch"),
    "is_weekend": ("Ngày cuối tuần", "Lịch"),
    "week_sin": ("Chu kỳ tuần dạng sin", "Lịch"),
    "week_cos": ("Chu kỳ tuần dạng cos", "Lịch"),
    "year_sin": ("Chu kỳ năm dạng sin", "Lịch"),
    "year_cos": ("Chu kỳ năm dạng cos", "Lịch"),
    "is_holiday_event": ("Ngày có sự kiện hoặc lễ", "Sự kiện"),
    "snap_state_day": ("Ngày trợ cấp SNAP tại bang", "Sự kiện"),
    "promo_snap_foods": ("SNAP áp dụng cho thực phẩm", "Sự kiện"),
    "sell_price": ("Giá bán đã biết tại mốc dự báo", "Giá"),
    "price_discount_pct": ("Tỷ lệ giảm giá đã biết", "Giá"),
    "is_price_markdown": ("Giá đã giảm tại mốc dự báo", "Giá"),
    "cat_code": ("Mã ngành hàng học trên tập huấn luyện", "Danh mục"),
    "store_code": ("Mã cửa hàng học trên tập huấn luyện", "Danh mục"),
    "regime_code": ("Nhóm nhu cầu học trên tập huấn luyện", "Danh mục"),
}
FEATURES = list(LABELS)
CATS = ["cat_id", "store_id", "demand_regime"]


def fit_categories(df: pd.DataFrame) -> dict:
    """Chỉ học danh mục từ phần train của mỗi fold."""
    return {
        c: {v: i + 1 for i, v in enumerate(sorted(df[c].dropna().unique()))}
        for c in CATS
    }


def make_origin_features(
    history: pd.DataFrame,
    future: pd.DataFrame,
    encoder: dict,
    price_change_pct: float = 0,
    force_promo: bool | None = None,
) -> pd.DataFrame:
    """Tạo 1 hàng mỗi ngày tương lai, chỉ đọc doanh số và giá đến origin.

    future được phép mang lịch và sự kiện đã công bố, nhưng doanh số/giá thực sau
    origin bị bỏ qua. Đây là dự báo direct multi-step, không teacher forcing.
    """
    h = history.sort_values("date")
    if len(h) < 29:
        raise ValueError("Cần tối thiểu 29 ngày lịch sử")
    y = h.units_sold.to_numpy(dtype=float)
    last = h.iloc[-1]
    origin = pd.Timestamp(last.date)
    rows = []
    for _, f in future.iterrows():
        d = pd.Timestamp(f.date)
        step = (d - origin).days
        if step < 1:
            raise ValueError("Ngày dự báo phải sau origin")
        r = {f"lag_{n}": float(y[-n]) for n in (7, 14, 21, 28)}
        for n in (7, 14, 28):
            r[f"rolling_mean_{n}"] = float(y[-n:].mean())
        for n in (7, 28):
            r[f"rolling_std_{n}"] = float(y[-n:].std())
        r["nonzero_rate_28"] = float((y[-28:] > 0).mean())
        wd = d.day_of_week
        r.update(
            step=step,
            wday=wd + 1,
            month=d.month,
            is_weekend=int(wd >= 5),
            week_sin=np.sin(2 * np.pi * wd / 7),
            week_cos=np.cos(2 * np.pi * wd / 7),
            year_sin=np.sin(2 * np.pi * d.day_of_year / 365.25),
            year_cos=np.cos(2 * np.pi * d.day_of_year / 365.25),
        )
        holiday = int(f.get("is_holiday_event", 0))
        snap = int(f.get("snap_state_day", 0))
        r.update(
            is_holiday_event=holiday,
            snap_state_day=snap,
            promo_snap_foods=(
                int(force_promo)
                if force_promo is not None
                else int(snap and last.cat_id == "FOODS")
            ),
        )
        price = float(last.sell_price) * (1 + price_change_pct / 100)
        r.update(
            sell_price=price,
            price_discount_pct=max(
                0, float(last.price_discount_pct) - price_change_pct
            ),
            is_price_markdown=int(
                price < float(last.causal_ref_price) * 0.97
                if "causal_ref_price" in last
                else price_change_pct <= -3
            ),
        )
        for c, out in zip(CATS, ("cat_code", "store_code", "regime_code")):
            r[out] = encoder[c].get(last[c], 0)
        rows.append(r)
    return pd.DataFrame(rows)[FEATURES]


def training_matrix(
    df: pd.DataFrame, cutoff: str, encoder: dict, stride: int = 28
) -> tuple[pd.DataFrame, np.ndarray]:
    """Các origin cách nhau stride ngày; nhãn luôn nằm trong phần train."""
    xs = []
    ys = []
    end = pd.Timestamp(cutoff)
    for _, g in df[df.date <= end].groupby("sku_store_id", sort=False):
        g = g.sort_values("date").reset_index(drop=True)
        for i in range(90, len(g) - 28, stride):
            fut = g.iloc[i + 1 : i + 29]
            xs.append(make_origin_features(g.iloc[: i + 1], fut, encoder))
            ys.extend(fut.units_sold.to_numpy())
    return pd.concat(xs, ignore_index=True), np.asarray(ys, dtype=float)
