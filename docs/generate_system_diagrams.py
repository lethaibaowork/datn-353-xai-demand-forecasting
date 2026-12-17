"""
Sinh bộ 03 sơ đồ thiết kế hệ thống chuẩn học thuật 300 DPI (nhãn tiếng Việt có dấu)
phục vụ Chương 3 Quyển Báo cáo ĐATN 05 Chương và Slide Bảo vệ của SV Hà Quang Dự (#353).
"""
from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
DIAG_DIR = ROOT / "docs" / "diagrams"
DIAG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.unicode_minus"] = False


def draw_box(ax, x, y, w, h, title, lines, fc="#F8FAFC", ec="#1E3A8A", title_color="#0F172A", lw=1.6, fontsize=9.5):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.015,rounding_size=0.02",
        facecolor=fc, edgecolor=ec, linewidth=lw,
    )
    ax.add_patch(box)
    ax.text(x + w / 2, y + h - 0.035, title, ha="center", va="top",
            fontsize=fontsize + 0.8, fontweight="bold", color=title_color)
    body = "\n".join(lines)
    ax.text(x + 0.018, y + h - 0.082, body, ha="left", va="top",
            fontsize=fontsize - 0.4, color="#1E293B", linespacing=1.38)


def draw_arrow(ax, x1, y1, x2, y2, label="", color="#334155"):
    arr = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=15,
                          linewidth=1.6, color=color)
    ax.add_patch(arr)
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.018, label, ha="center", va="bottom",
                fontsize=8.3, color=color, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.88))


def make_diag01_architecture():
    fig, ax = plt.subplots(figsize=(12.5, 6.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.965,
            "SƠ ĐỒ KIẾN TRÚC TỔNG THỂ 04 TẦNG - HỆ THỐNG DỰ BÁO NHU CẦU & XAI (#353)",
            ha="center", va="top", fontsize=13.5, fontweight="bold", color="#0F172A")
    ax.text(0.5, 0.925,
            "Tách biệt hoàn toàn luồng Huấn luyện ngoại tuyến (Offline Backtesting) và Suy luận thời gian thực (< 60 ms p95)",
            ha="center", va="top", fontsize=9.8, color="#475569")

    # Tầng 1: Dữ liệu
    draw_box(
        ax, 0.03, 0.12, 0.21, 0.74,
        "1. TẦNG DỮ LIỆU\n(Data & Storage)",
        [
            "• M5 Walmart chuẩn hóa:",
            "  131.040 dòng (120 chuỗi",
            "  SKU-Cửa hàng × 1.092 ngày)",
            "",
            "• Phân tầng Syntetos-Boylan:",
            "  Smooth / Erratic /",
            "  Intermittent / Lumpy",
            "  (30 chuỗi mỗi chế độ)",
            "",
            "• CSDL DuckDB (read_only):",
            "  - daily_sales (32 cột)",
            "  - sku_catalog (120 mã)",
            "",
            "• Lịch sự kiện m5_calendar:",
            "  Lễ quốc gia & SNAP 3 bang",
        ],
        fc="#EFF6FF", ec="#1D4ED8", title_color="#1E3A8A"
    )

    # Tầng 2: ML & XAI
    draw_box(
        ax, 0.28, 0.12, 0.23, 0.74,
        "2. TẦNG HỌC MÁY & XAI\n(ml_pipeline & artifacts)",
        [
            "• Kỹ thuật 27 đặc trưng:",
            "  Direct Multi-Step (7/14/28d)",
            "  chống rò rỉ tại mốc origin",
            "",
            "• Backtesting 4 cửa sổ:",
            "  - Seasonal Naive 7d",
            "  - Holt-Winters / ETS",
            "  - Random Forest, XGBoost",
            "  - LightGBM (L2 & Tweedie)",
            "  - Quantile P10 & P90",
            "",
            "• Mô-đun XAI TreeSHAP:",
            "  - SHAP toàn cục & VIF",
            "  - Độ ổn định 4 Fold",
            "  - SHAP cục bộ từng SKU",
        ],
        fc="#ECFDF5", ec="#047857", title_color="#065F46"
    )

    # Tầng 3: FastAPI Backend
    draw_box(
        ax, 0.55, 0.12, 0.20, 0.74,
        "3. TẦNG DỊCH VỤ API\n(FastAPI & Adapter)",
        [
            "• 12 REST API chuẩn hóa",
            "  kiểm định Pydantic",
            "",
            "• Quy đổi SHAP thang log",
            "  sang đơn vị sản phẩm",
            "  bằng phân rã LMDI:",
            "  e^base + ΣΔy_i = Dự báo",
            "",
            "• Chính sách Tồn kho:",
            "  - Safety Stock (σ_ngày√L)",
            "  - Điểm đặt hàng lại (ROP)",
            "  - Lượng nhập khuyến nghị",
            "",
            "• Kiểm định CSV mới &",
            "  Huấn luyện lại nền an toàn",
        ],
        fc="#FFFBEB", ec="#B45309", title_color="#92400E"
    )

    # Tầng 4: Frontend React
    draw_box(
        ax, 0.79, 0.12, 0.18, 0.74,
        "4. GIAO DIỆN WEB\n(React + ECharts)",
        [
            "• Vai trò 1: Quản lý Kho",
            "  - Bộ lọc Cửa hàng/Ngành",
            "  - Đồ thị Lịch sử + P10-P90",
            "  - Thác nước SHAP tiếng Việt",
            "  - Mô phỏng What-If",
            "  - Xuất CSV nhập hàng",
            "",
            "• Vai trò 2: Chuyên viên",
            "  - Bảng & đồ thị 4 Fold",
            "  - Nhiệt đồ 4 nhóm nhu cầu",
            "  - 05 Ca lỗi trung thực",
            "  - Tải CSV doanh nghiệp",
            "  - Sổ tay công thức",
        ],
        fc="#FAF5FF", ec="#6D28D9", title_color="#5B21B6"
    )

    draw_arrow(ax, 0.24, 0.52, 0.28, 0.52, "Parquet\n+ Lịch")
    draw_arrow(ax, 0.51, 0.52, 0.55, 0.52, "Joblib\n+ JSON")
    draw_arrow(ax, 0.75, 0.52, 0.79, 0.52, "REST\nJSON/CSV")
    draw_arrow(ax, 0.24, 0.22, 0.55, 0.22, "Truy vấn DuckDB (read_only=True)", color="#1D4ED8")

    ax.text(0.5, 0.04,
            "Triển khai hợp nhất: uvicorn backend.main:app --host 127.0.0.1 --port 8000 (phục vụ đồng thời API và bản build frontend/dist)",
            ha="center", va="center", fontsize=9.2, style="italic", color="#334155")

    plt.tight_layout()
    plt.savefig(DIAG_DIR / "diag01_system_architecture.png", dpi=300)
    plt.close(fig)


def make_diag02_rolling_origin():
    fig, ax = plt.subplots(figsize=(12.2, 5.8))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 10)
    ax.axis("off")

    ax.text(50, 9.5,
            "THIẾT KẾ KIỂM ĐỊNH CUỐN CHIẾU 04 CỬA SỔ (ROLLING-ORIGIN) CHỐNG RÒ RỈ DỮ LIỆU",
            ha="center", va="top", fontsize=13, fontweight="bold", color="#0F172A")
    ax.text(50, 8.9,
            "Mọi biến trễ (lag_7..28), trung bình trượt (rolling_mean_7..28) và bộ mã hóa danh mục chỉ tính đến đúng mốc Origin",
            ha="center", va="top", fontsize=9.5, color="#475569")

    folds = [
        ("Fold 1 (Validation)", 62, 10, "Huấn luyện: 27/05/2013 → 31/01/2016 (980 ngày)", "28 ngày\n(02/2016)", 7.2, "#DBEAFE", "#2563EB", "#FEF3C7", "#D97706"),
        ("Fold 2 (Validation)", 70, 10, "Huấn luyện: 27/05/2013 → 28/02/2016 (1.008 ngày)", "28 ngày\n(03/2016)", 5.5, "#DBEAFE", "#2563EB", "#FEF3C7", "#D97706"),
        ("Fold 3 (Validation)", 78, 10, "Huấn luyện: 27/05/2013 → 27/03/2016 (1.036 ngày)", "28 ngày\n(04/2016)", 3.8, "#DBEAFE", "#2563EB", "#FEF3C7", "#D97706"),
        ("Fold 4 (Holdout cuối)", 86, 10, "Huấn luyện: 27/05/2013 → 24/04/2016 (1.064 ngày)", "Holdout 28d\n(25/04-22/05)", 2.1, "#DCFCE7", "#15803D", "#FEE2E2", "#DC2626"),
    ]

    for label, train_w, test_w, train_txt, test_txt, y, t_fc, t_ec, v_fc, v_ec in folds:
        ax.text(1.5, y + 0.45, label, ha="left", va="center", fontsize=10, fontweight="bold", color="#0F172A")
        # Train bar
        ax.add_patch(FancyBboxPatch((20, y), train_w - 20, 0.9, boxstyle="round,pad=0.04", fc=t_fc, ec=t_ec, lw=1.5))
        ax.text(20 + (train_w - 20) / 2, y + 0.45, train_txt, ha="center", va="center", fontsize=8.8, color="#1E293B", fontweight="bold")
        # Origin marker
        ax.plot([train_w, train_w], [y - 0.15, y + 1.05], color="#0F172A", lw=2.0, ls="--")
        # Test bar
        ax.add_patch(FancyBboxPatch((train_w + 0.6, y), test_w, 0.9, boxstyle="round,pad=0.04", fc=v_fc, ec=v_ec, lw=1.5))
        ax.text(train_w + 0.6 + test_w / 2, y + 0.45, test_txt, ha="center", va="center", fontsize=8.3, color="#1E293B", fontweight="bold")

    ax.text(50, 0.85,
            "Nguyên tắc Direct Multi-Step (h = 1..28): Tại mỗi mốc Origin t0 (đường nét đứt), mô hình dự báo trực tiếp y(t0 + step)\n"
            "mà tuyệt đối KHÔNG nạp doanh số thực tế hay giá bán tương lai trong vùng kiểm thử quay ngược lại làm biến trễ.",
            ha="center", va="center", fontsize=9.2, color="#0F172A",
            bbox=dict(boxstyle="round,pad=0.4", fc="#F1F5F9", ec="#64748B", lw=1.2))

    plt.tight_layout()
    plt.savefig(DIAG_DIR / "diag02_rolling_origin_no_leakage.png", dpi=300)
    plt.close(fig)


def make_diag03_usecase_and_schema():
    fig, ax = plt.subplots(figsize=(12.2, 6.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.96,
            "PHÂN RÃ CHỨC NĂNG 02 VAI TRÒ NGƯỜI DÙNG & LƯỢC ĐỒ DỮ LIỆU DUCKDB",
            ha="center", va="top", fontsize=13, fontweight="bold", color="#0F172A")

    draw_box(
        ax, 0.03, 0.48, 0.44, 0.40,
        "VAI TRÒ 1: QUẢN LÝ KHO & KINH DOANH",
        [
            "• UC1.1 - Lọc danh mục theo Cửa hàng, Ngành hàng, Nhóm nhu cầu, Cảnh báo",
            "• UC1.2 - Tra cứu dự báo 7 / 14 / 28 ngày kèm dải bất định P10 - P90",
            "• UC1.3 - Xem giải trình Local TreeSHAP Waterfall (đơn vị sản phẩm, tiếng Việt)",
            "• UC1.4 - Mô phỏng What-If (Tồn kho, Lead Time, Mức phục vụ, Giá bán)",
            "• UC1.5 - Xuất bảng Kế hoạch nhập hàng ra tệp CSV chuẩn UTF-8 cho Excel",
        ],
        fc="#EFF6FF", ec="#2563EB", title_color="#1E40AF", fontsize=9.2
    )

    draw_box(
        ax, 0.53, 0.48, 0.44, 0.40,
        "VAI TRÒ 2: CHUYÊN VIÊN PHÂN TÍCH DỮ LIỆU",
        [
            "• UC2.1 - Đối sánh 06 mô hình điểm & P10/P90 qua 4 cửa sổ Rolling-Origin",
            "• UC2.2 - Phân tích nhiệt đồ sai số theo 4 nhóm nhu cầu Syntetos-Boylan",
            "• UC2.3 - Kiểm tra 05 Ca lỗi trung thực & Kiểm định thống kê Diebold-Mariano",
            "• UC2.4 - Phân tích Global SHAP, Beeswarm, Độ ổn định 4 Fold & Đa cộng tuyến VIF",
            "• UC2.5 - Tải lên CSV doanh nghiệp mới (kiểm định chất lượng) & Huấn luyện lại nền",
        ],
        fc="#ECFDF5", ec="#059669", title_color="#065F46", fontsize=9.2
    )

    draw_box(
        ax, 0.03, 0.06, 0.30, 0.34,
        "BẢNG daily_sales (131.040 dòng)",
        [
            "PK: (sku_store_id, date) [Indexed]",
            "• Định danh: item_id, dept_id, cat_id,",
            "  store_id, state_id, demand_regime",
            "• Chuỗi ngày: units_sold, sell_price,",
            "  causal_ref_price, price_discount_pct",
            "• Sự kiện: is_holiday_event, snap_state_day",
        ],
        fc="#FFFBEB", ec="#D97706", title_color="#92400E", fontsize=8.8
    )

    draw_box(
        ax, 0.36, 0.06, 0.29, 0.34,
        "BẢNG sku_catalog (120 mã)",
        [
            "PK: sku_store_id",
            "• Phân nhóm: demand_regime, adi_train,",
            "  cv2_train, cat_name_vi",
            "• Tham số kho: current_stock_units,",
            "  default_lead_time_days,",
            "  default_service_level (0.95)",
        ],
        fc="#FFFBEB", ec="#D97706", title_color="#92400E", fontsize=8.8
    )

    draw_box(
        ax, 0.68, 0.06, 0.29, 0.34,
        "TỆP m5_calendar & artifacts",
        [
            "• m5_calendar.csv (1.969 ngày):",
            "  date, event_name_1, is_holiday_event,",
            "  snap_CA, snap_TX, snap_WI",
            "• JSON Artifacts:",
            "  backtest_summary, global_shap,",
            "  replenishment_plan_28d",
        ],
        fc="#F8FAFC", ec="#475569", title_color="#1E293B", fontsize=8.8
    )

    draw_arrow(ax, 0.33, 0.23, 0.36, 0.23, "N:1")
    draw_arrow(ax, 0.25, 0.48, 0.25, 0.40, "API")
    draw_arrow(ax, 0.75, 0.48, 0.75, 0.40, "API")

    plt.tight_layout()
    plt.savefig(DIAG_DIR / "diag03_usecase_and_schema.png", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    make_diag01_architecture()
    make_diag02_rolling_origin()
    make_diag03_usecase_and_schema()
    print("Generated 3 diagrams in", DIAG_DIR)
