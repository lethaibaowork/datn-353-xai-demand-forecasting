"""
ĐỊNH NGHĨA "HÌNH DẠNG" DỮ LIỆU VÀO / RA CỦA API (Pydantic schemas).

Vì sao cần tệp này?
  - FastAPI dùng các lớp dưới đây để TỰ KIỂM TRA dữ liệu người dùng gửi lên.
    Ví dụ: horizon = 9 sẽ bị từ chối ngay với mã lỗi 422, ta không phải viết if/else.
  - FastAPI cũng dùng chúng để tự sinh trang tài liệu Swagger tại http://127.0.0.1:8000/docs
    (rất tiện khi Hội đồng hỏi: "API của em nhận gì, trả gì?").
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# Đề cương quy định dự báo ngắn hạn 7 - 28 ngày, nên chỉ cho phép đúng 3 giá trị này.
Horizon = Literal[7, 14, 28]


# --------------------------------------------------------------------------------------
# Dữ liệu người dùng gửi lên
# --------------------------------------------------------------------------------------
class ForecastExplainRequest(BaseModel):
    """Yêu cầu dự báo + giải thích cho một mã hàng tại một cửa hàng.

    Các trường What-If để trống (None) nghĩa là "dùng giá trị mặc định trong danh mục".
    """

    sku_store_id: str = Field(..., examples=["FOODS_1_004__TX_2"], description="Mã hàng - cửa hàng")
    horizon: Horizon = Field(14, description="Số ngày cần dự báo: 7, 14 hoặc 28")
    current_stock: int | None = Field(None, ge=0, le=1_000_000, description="Tồn kho hiện tại (sản phẩm)")
    lead_time_days: int | None = Field(None, ge=1, le=90, description="Thời gian chờ hàng về (ngày)")
    service_level: float | None = Field(None, ge=0.50, le=0.999, description="Mức phục vụ, ví dụ 0.95")
    price_change_pct: float = Field(0.0, ge=-80, le=100, description="% thay đổi giá, -10 là giảm giá 10%")
    force_promo: bool | None = Field(None, description="True = bật, False = tắt cờ khuyến mãi, None = mặc định")


# --------------------------------------------------------------------------------------
# Dữ liệu API trả về
# --------------------------------------------------------------------------------------
class HistoryPoint(BaseModel):
    date: str
    units_sold: float
    sell_price: float | None = None
    is_holiday_event: bool = False


class ForecastPoint(BaseModel):
    date: str
    p50: float = Field(..., description="Dự báo điểm (đường chính trên biểu đồ)")
    p10: float = Field(..., description="Cận dưới của dải bất định")
    p90: float = Field(..., description="Cận trên của dải bất định")
    is_weekend: bool = False
    is_holiday_event: bool = False
    event_name_vi: str | None = Field(None, description="Tên lễ/sự kiện theo lịch M5, để ghi chú lên biểu đồ")


class ForecastSummary(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    horizon: int
    total_p50: float
    total_p10: float
    total_p90: float
    model_name: str


class InventoryPlan(BaseModel):
    current_stock: int
    lead_time_days: int
    service_level: float
    safety_stock: float
    reorder_point: float
    recommended_order_qty: float
    days_of_supply: float | None = None
    status: str
    status_vi: str


class ShapContribution(BaseModel):
    feature: str
    label_vi: str
    group: str
    feature_value: float | None = None
    feature_value_text: str
    shap_value: float = Field(..., description="Giá trị SHAP gốc (thang log nếu mô hình dùng Tweedie)")
    impact_units: float = Field(..., description="Đóng góp đã quy đổi ra số sản phẩm")
    impact_pct: float | None = Field(None, description="Hệ số nhân, tính bằng %: (e^shap - 1) x 100")
    direction: Literal["tăng", "giảm"]


class WaterfallStep(BaseModel):
    kind: Literal["base", "up", "down", "total"]
    label: str
    start: float
    end: float
    impact: float
    value_text: str = ""


class LocalExplanation(BaseModel):
    method: str = Field(..., description="treeshap hoặc thong_ke_du_phong")
    link: str = Field(..., description="log, identity hoặc unknown")
    target_scope: str
    target_date: str | None = None
    base_value_raw: float
    base_units: float
    predicted_units: float
    contributions: list[ShapContribution]
    top_increase: list[ShapContribution]
    top_decrease: list[ShapContribution]
    waterfall: list[WaterfallStep]
    summary_text_vi: str


class ScenarioBaseline(BaseModel):
    """Kết quả khi KHÔNG áp dụng What-If, để giao diện so sánh trước / sau."""

    total_p50: float
    p50_daily: list[float]
    inventory_plan: InventoryPlan


class ForecastExplainResponse(BaseModel):
    engine: Literal["ml", "fallback"]
    sku_info: dict[str, Any]
    history_90d: list[HistoryPoint]
    forecast_daily: list[ForecastPoint]
    forecast_summary: ForecastSummary
    inventory_plan: InventoryPlan
    local_shap: LocalExplanation
    baseline: ScenarioBaseline | None = None
    what_if_notes: list[str] = []
    historical_error: dict[str, Any] | None = None
    latency_ms: float


class DatabaseHealth(BaseModel):
    ok: bool
    read_only: bool = True
    rows: int = 0
    error: str | None = None


class MlHealth(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    mode: Literal["ml", "fallback"]
    model_name: str | None = None
    error: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: DatabaseHealth
    ml: MlHealth
    artifacts: dict[str, bool]
    sku_count: int
    frontend_built: bool


class OverviewResponse(BaseModel):
    horizon: int
    dataset: dict[str, Any]
    model: dict[str, Any]
    inventory: dict[str, Any]


class CatalogResponse(BaseModel):
    total: int
    items: list[dict[str, Any]]
    options: dict[str, list[dict[str, Any]]]


class ReplenishmentResponse(BaseModel):
    horizon: int
    source: Literal["artifacts", "fallback"]
    total: int
    status_counts: dict[str, int]
    items: list[dict[str, Any]]
