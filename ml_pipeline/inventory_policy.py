"""Quy tắc nhập hàng từ dự báo và khoảng bất định."""

import math

from scipy.stats import norm


def plan(
    p50, p10, p90, current_stock_units, default_lead_time_days, service_level=0.95
):
    """Ước lượng tồn kho đệm theo bất định mỗi ngày và thời gian chờ giao."""
    p50 = list(p50)
    p10 = list(p10)
    p90 = list(p90)
    h = len(p50)
    daily = sum(p50) / max(h, 1)
    lt = int(default_lead_time_days)
    stock = int(current_stock_units)
    # Dải P10–P90 rộng khoảng 2 × 1,28155 lần độ lệch chuẩn.
    # Chia theo số ngày trước khi quy đổi sang bất định trong lead time.
    sigma_daily = max(
        0.0,
        (sum(p90) - sum(p10)) / (2.0 * 1.2815515655446004 * max(h, 1)),
    )
    sigma_lt = sigma_daily * math.sqrt(max(lt, 1))
    safety = max(0, math.ceil(norm.ppf(service_level) * sigma_lt))
    reorder = math.ceil(daily * lt + safety)
    qty = max(0, math.ceil(daily * (lt + h) + safety - stock))
    dos = stock / max(daily, 0.001)
    if stock < daily * lt:
        status = "CRITICAL_REORDER"
    elif stock <= reorder:
        status = "REORDER_SOON"
    elif dos > 2 * (lt + h):
        status = "OVERSTOCK"
    else:
        status = "HEALTHY"
    return {
        "forecast_sum": float(sum(p50)),
        "p10_sum": float(sum(p10)),
        "p90_sum": float(sum(p90)),
        "current_stock": stock,
        "current_stock_units": stock,
        "lead_time_days": lt,
        "safety_stock": safety,
        "reorder_point": reorder,
        "recommended_order_qty": qty,
        "days_of_supply": round(dos, 2),
        "status": status,
    }
