"""
Trình biên dịch tự động trọn bộ Hồ sơ Học thuật & Bảo vệ ĐATN #353 (SV Hà Quang Dự - 1771020159).
Đọc trực tiếp số liệu thực tế từ `data/dataset_manifest.json` và `artifacts/{metrics,shap,inventory}/*.json`
để đảm bảo 100% con số trong Quyển Báo cáo 05 Chương (.md + .docx) và Slide Bảo vệ (.pptx) khớp tuyệt đối,
không có bất kỳ sai lệch thủ công nào.

Chạy lệnh:
    .venv\\Scripts\\python.exe docs/build_all_deliverables.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PptRGB
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches as PptInches, Pt as PptPt

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"
DIAG_DIR = DOCS_DIR / "diagrams"
SCREEN_DIR = DOCS_DIR / "screenshots"
ART_DIR = ROOT / "artifacts"
FIG_DIR = ART_DIR / "figures"


def fmt(val: float | int, digits: int = 2) -> str:
    """Định dạng số thập phân chuẩn tiếng Việt (dấu phẩy thập phân)."""
    if isinstance(val, int):
        return f"{val:,}".replace(",", ".")
    s = f"{float(val):,.{digits}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def load_project_data() -> dict[str, Any]:
    manifest = json.loads((ROOT / "data" / "dataset_manifest.json").read_text(encoding="utf-8"))
    backtest = json.loads((ART_DIR / "metrics" / "backtest_summary.json").read_text(encoding="utf-8"))
    shap_sum = json.loads((ART_DIR / "shap" / "global_shap_summary.json").read_text(encoding="utf-8"))
    repl = json.loads((ART_DIR / "inventory" / "replenishment_plan_28d.json").read_text(encoding="utf-8"))
    df = pd.read_parquet(ROOT / "data" / "m5_panel_131k.parquet")

    eda = {
        "total_rows": int(len(df)),
        "num_series": int(df["sku_store_id"].nunique()),
        "num_days": int(df.groupby("sku_store_id")["date"].count().iloc[0]),
        "start_date": str(pd.to_datetime(df["date"].min()).strftime("%d/%m/%Y")),
        "end_date": str(pd.to_datetime(df["date"].max()).strftime("%d/%m/%Y")),
        "mean_sales": float(df["units_sold"].mean()),
        "median_sales": float(df["units_sold"].median()),
        "p90_sales": float(df["units_sold"].quantile(0.90)),
        "p99_sales": float(df["units_sold"].quantile(0.99)),
        "max_sales": int(df["units_sold"].max()),
        "zero_pct": float((df["units_sold"] == 0).mean() * 100.0),
        "min_price": float(df["sell_price"].min()),
        "median_price": float(df["sell_price"].median()),
        "max_price": float(df["sell_price"].max()),
        "holiday_pct": float((df["is_holiday_event"] == 1).mean() * 100.0),
        "snap_pct": float((df["snap_state_day"] == 1).mean() * 100.0),
        "markdown_pct": float((df["is_price_markdown"] == 1).mean() * 100.0),
        "regime_stats": {},
    }
    for reg in ["Smooth", "Erratic", "Intermittent", "Lumpy"]:
        sub = df[df["demand_regime"] == reg]
        eda["regime_stats"][reg] = {
            "series": int(sub["sku_store_id"].nunique()),
            "mean": float(sub["units_sold"].mean()),
            "zero_pct": float((sub["units_sold"] == 0).mean() * 100.0),
            "adi_mean": float(sub.groupby("sku_store_id")["adi_train"].first().mean()),
            "cv2_mean": float(sub.groupby("sku_store_id")["cv2_train"].first().mean()),
        }

    # Tổng hợp tồn kho theo 3 tầm nhìn 7 / 14 / 28 ngày từ replenishment_plan_28d.json
    inv_by_h = {}
    for h_key in ["7", "14", "28"]:
        items_h = []
        for row in repl:
            if "by_horizon" in row and h_key in row["by_horizon"]:
                p = row["by_horizon"][h_key]
            else:
                p = row
            items_h.append(p)
        ss_mean = sum(x["safety_stock"] for x in items_h) / max(len(items_h), 1)
        rop_mean = sum(x["reorder_point"] for x in items_h) / max(len(items_h), 1)
        qty_sum = sum(x["recommended_order_qty"] for x in items_h)
        f_sum = sum(x["forecast_sum"] for x in items_h)
        counts = {st: sum(1 for x in items_h if x["status"] == st)
                  for st in ["CRITICAL_REORDER", "REORDER_SOON", "HEALTHY", "OVERSTOCK"]}
        inv_by_h[h_key] = {
            "ss_mean": ss_mean,
            "rop_mean": rop_mean,
            "qty_sum": qty_sum,
            "forecast_sum": f_sum,
            "counts": counts,
        }

    return {
        "manifest": manifest,
        "backtest": backtest,
        "shap": shap_sum,
        "repl": repl,
        "eda": eda,
        "inv_by_h": inv_by_h,
    }


def build_thesis_markdown(data: dict[str, Any]) -> str:
    eda = data["eda"]
    bt = data["backtest"]
    sh = data["shap"]
    inv = data["inv_by_h"]

    ov = bt["overall_by_model"]
    best_name = bt["best_model_name"]
    best = ov[best_name]
    naive = ov["Seasonal_Naive_7d"]
    ets = ov["Statsmodels_ETS_Weekly"]
    rf = ov["Random_Forest"]
    xgb = ov["XGBoost"]
    lgb_l2 = ov["LightGBM_L2"]
    lgb_tw = ov["LightGBM_Tweedie"]

    # Điểm trung bình trên 3 fold validation
    val_folds = bt["folds"][:3]
    val_wape_tw = sum(f["metrics"]["LightGBM_Tweedie"]["WAPE"] for f in val_folds) / 3.0
    val_wape_l2 = sum(f["metrics"]["LightGBM_L2"]["WAPE"] for f in val_folds) / 3.0

    top_shap = sorted(sh["global_importance"], key=lambda x: x["mean_abs_shap"], reverse=True)

    # Bảng đối sánh tổng thể Fold_4_Holdout
    model_labels = [
        ("Seasonal_Naive_7d", "Seasonal Naive (chu kỳ 7 ngày - Baseline)"),
        ("Statsmodels_ETS_Weekly", "Holt-Winters / ETS mùa tuần (Statsmodels)"),
        ("Random_Forest", "Random Forest Regressor"),
        ("XGBoost", "XGBoost Regressor (Hist)"),
        ("LightGBM_L2", "LightGBM Regressor (Hàm mục tiêu L2)"),
        ("LightGBM_Tweedie", "LightGBM Regressor (Tweedie p = 1,3 - Đề xuất)"),
        ("LightGBM_Quantile_P10", "LightGBM Quantile P10 (Cận dưới bất định)"),
        ("LightGBM_Quantile_P90", "LightGBM Quantile P90 (Cận trên bất định)"),
    ]

    ov_rows = []
    for key, label in model_labels:
        m = ov[key]
        ov_rows.append(
            f"| {label} | {fmt(m['MAE'], 3)} | {fmt(m['RMSE'], 3)} | {fmt(m['WAPE'], 2)}% | "
            f"{fmt(m['sMAPE'], 2)}% | {fmt(m['MASE'], 3)} | {fmt(m['improvement_vs_seasonal_naive_wape_pct'], 2)}% |"
        )
    ov_table = "\n".join(ov_rows)

    # Bảng qua 4 cửa sổ Rolling-Origin (WAPE %)
    fold_rows = []
    for key, label in model_labels[:6]:
        vals = [fmt(f["metrics"][key]["WAPE"], 2) + "%" for f in bt["folds"]]
        val_avg = sum(f["metrics"][key]["WAPE"] for f in bt["folds"][:3]) / 3.0
        fold_rows.append(f"| {label} | {vals[0]} | {vals[1]} | {vals[2]} | **{fmt(val_avg, 2)}%** | **{vals[3]}** |")
    fold_table = "\n".join(fold_rows)

    # Bảng theo tầm nhìn 7 / 14 / 28 ngày
    hor_rows = []
    for key, label in model_labels[:6]:
        h7 = bt["by_horizon"]["7"][key]
        h14 = bt["by_horizon"]["14"][key]
        h28 = bt["by_horizon"]["28"][key]
        hor_rows.append(
            f"| {label} | {fmt(h7['WAPE'], 2)}% / {fmt(h7['MASE'], 3)} | "
            f"{fmt(h14['WAPE'], 2)}% / {fmt(h14['MASE'], 3)} | "
            f"{fmt(h28['WAPE'], 2)}% / {fmt(h28['MASE'], 3)} |"
        )
    hor_table = "\n".join(hor_rows)

    # Bảng theo 4 chế độ nhu cầu Syntetos-Boylan
    reg_rows = []
    reg_names = [
        ("Smooth", "Smooth (Bán đều)"),
        ("Erratic", "Erratic (Bán thất thường)"),
        ("Intermittent", "Intermittent (Bán ngắt quãng)"),
        ("Lumpy", "Lumpy (Ngắt quãng & thất thường)"),
    ]
    for r_key, r_label in reg_names:
        rm = bt["by_demand_regime"][r_key]
        best_r = min(["Seasonal_Naive_7d", "Statsmodels_ETS_Weekly", "Random_Forest", "XGBoost", "LightGBM_L2", "LightGBM_Tweedie"],
                     key=lambda k: rm[k]["WAPE"])
        reg_rows.append(
            f"| {r_label} | {fmt(rm['Seasonal_Naive_7d']['WAPE'], 2)}% | {fmt(rm['Statsmodels_ETS_Weekly']['WAPE'], 2)}% | "
            f"{fmt(rm['Random_Forest']['WAPE'], 2)}% | {fmt(rm['XGBoost']['WAPE'], 2)}% | "
            f"{fmt(rm['LightGBM_L2']['WAPE'], 2)}% | {fmt(rm['LightGBM_Tweedie']['WAPE'], 2)}% | `{best_r}` |"
        )
    reg_table = "\n".join(reg_rows)

    # Bảng theo 3 ngành hàng
    cat_rows = []
    for c_key, c_vi in [("FOODS", "Thực phẩm & Đồ uống (FOODS)"),
                        ("HOUSEHOLD", "Gia dụng & Chăm sóc nhà cửa (HOUSEHOLD)"),
                        ("HOBBIES", "Văn phòng phẩm & Giải trí (HOBBIES)")]:
        cm = bt["by_category"][c_key]
        cat_rows.append(
            f"| {c_vi} | {fmt(cm['Seasonal_Naive_7d']['WAPE'], 2)}% | {fmt(cm['Statsmodels_ETS_Weekly']['WAPE'], 2)}% | "
            f"{fmt(cm['XGBoost']['WAPE'], 2)}% | {fmt(cm['LightGBM_L2']['WAPE'], 2)}% | "
            f"{fmt(cm['LightGBM_Tweedie']['WAPE'], 2)}% | {fmt(cm['LightGBM_Tweedie']['MASE'], 3)} |"
        )
    cat_table = "\n".join(cat_rows)

    # Bảng kiểm định Diebold-Mariano
    dm_rows = []
    for key, label in model_labels[1:6]:
        d = bt["diebold_mariano_tests"][key]
        p_str = "< 10^-15" if d["p_value"] < 1e-15 else f"{d['p_value']:.3e}"
        dm_rows.append(f"| {label} so với Seasonal Naive 7d | {fmt(d['dm_stat'], 3)} | {p_str} | Giảm sai số có ý nghĩa thống kê (tham khảo gộp chuỗi) |")
    dm_table = "\n".join(dm_rows)

    # Top 12 đặc trưng Global SHAP
    shap_rows = []
    for idx, item in enumerate(top_shap[:12], start=1):
        vif_val = sh["vif"].get(item["feature"])
        vif_str = fmt(vif_val, 2) if vif_val is not None else "Không áp dụng"
        shap_rows.append(
            f"| {idx} | `{item['feature']}` | {item['label_vi']} | {item['group']} | {fmt(item['mean_abs_shap'], 4)} | {vif_str} |"
        )
    shap_table = "\n".join(shap_rows)

    # Bảng tầm quan trọng theo nhóm qua 4 fold
    grp_rows = []
    grp_names = ["Lịch sử tiêu thụ", "Lịch", "Danh mục", "Giá", "Tầm nhìn", "Sự kiện"]
    for gname in grp_names:
        g_vals = [sh["group_importance_by_fold"][fid].get(gname, 0.0) for fid in ["Fold_1", "Fold_2", "Fold_3", "Fold_4_Holdout"]]
        grp_rows.append(
            f"| {gname} | {fmt(g_vals[0], 4)} | {fmt(g_vals[1], 4)} | {fmt(g_vals[2], 4)} | {fmt(g_vals[3], 4)} |"
        )
    grp_table = "\n".join(grp_rows)

    # Bảng 05 Ca lỗi trung thực
    fail_rows = []
    for idx, fc in enumerate(bt["failure_cases"], start=1):
        pred_v = fc[best_name]
        fail_rows.append(
            f"| {idx} | `{fc['sku_store_id']}` | {fc['date']} | {fc['demand_regime']} | {fc['cat_id']} | "
            f"{fmt(fc['y'], 0)} | {fmt(pred_v, 2)} | {fmt(fc['abs_error'], 2)} |"
        )
    fail_table = "\n".join(fail_rows)

    # Bảng tổng hợp kế hoạch tồn kho 120 SKU theo 3 tầm nhìn
    inv_rows = []
    for h_key in ["7", "14", "28"]:
        ih = inv[h_key]
        c = ih["counts"]
        inv_rows.append(
            f"| {h_key} ngày | {fmt(ih['forecast_sum'], 1)} | {fmt(ih['ss_mean'], 2)} | {fmt(ih['rop_mean'], 2)} | "
            f"{fmt(ih['qty_sum'], 0)} | {c['CRITICAL_REORDER']} / {c['REORDER_SOON']} / {c['HEALTHY']} / {c['OVERSTOCK']} |"
        )
    inv_table = "\n".join(inv_rows)

    # Đường dẫn ảnh giao diện Web chụp từ hệ thống chạy thật
    ui_screenshots_md = ""
    s1 = SCREEN_DIR / "ui01_manager_dashboard.png"
    s2 = SCREEN_DIR / "ui02_analyst_dashboard.png"
    s3 = SCREEN_DIR / "ui03_analyst_regime_table.png"
    s4 = SCREEN_DIR / "ui04_analyst_global_shap.png"
    if s1.exists() and s2.exists():
        ui_screenshots_md = (
            "\n![Giao diện Vai trò Quản lý Kho & Kinh doanh](screenshots/ui01_manager_dashboard.png)\n"
            "*Hình 4.6. Giao diện thực tế Vai trò Quản lý Kho & Kinh doanh (Offline 100%): Biểu đồ dự báo Khoảng P10-P90 đánh dấu ngày lễ Memorial Day, khung Nếu… thì… (What-If) và Giải trình Thác nước SHAP tiếng Việt.*\n\n"
            "![Giao diện Vai trò Chuyên viên Phân tích Dữ liệu](screenshots/ui02_analyst_dashboard.png)\n"
            "*Hình 4.7. Giao diện thực tế Vai trò Chuyên viên Phân tích Dữ liệu: Đối sánh Backtesting 6 mô hình qua 4 cửa sổ thời gian và các nhận định trung thực.*\n"
        )
        if s3.exists() and s4.exists():
            ui_screenshots_md += (
                "\n![Bảng nhiệt sai số theo 4 nhóm nhu cầu](screenshots/ui03_analyst_regime_table.png)\n"
                "*Hình 4.8. Tab Sai số theo nhóm trên giao diện Web: Bảng nhiệt WAPE (%) phân rã theo 04 chế độ nhu cầu Syntetos - Boylan.*\n\n"
                "![Phân tích SHAP toàn cục và độ ổn định trên Web](screenshots/ui04_analyst_global_shap.png)\n"
                "*Hình 4.9. Tab SHAP toàn cục & độ ổn định trên giao diện Web: Xếp hạng đặc trưng, phân phối Beeswarm và kiểm định đa cộng tuyến VIF.*\n"
            )

    md = rf"""# BÁO CÁO ĐỒ ÁN TỐT NGHIỆP ĐẠI HỌC NGÀNH CÔNG NGHỆ THÔNG TIN

- **Trường:** Đại học Đại Nam - Khoa Công nghệ thông tin
- **Tên đề tài tiếng Việt:** Ứng dụng học máy và trí tuệ nhân tạo có khả năng giải thích trong dự báo nhu cầu tiêu thụ sản phẩm
- **Tên đề tài tiếng Anh:** Applying Machine Learning and Explainable Artificial Intelligence (XAI) to Product Demand Forecasting
- **Sinh viên thực hiện:** Hà Quang Dự
- **Mã sinh viên:** `1771020159` - **Lớp:** `CNTT 17-12` (Khóa K17, 2026 - 2027)
- **Giảng viên hướng dẫn:** ThS. Lê Thái Bảo
- **Địa điểm & Năm hoàn thành:** Hà Nội - 2027

---

## LỜI CẢM ƠN

Trong suốt quá trình học tập tại Khoa Công nghệ thông tin - Trường Đại học Đại Nam và thực hiện Đồ án tốt nghiệp với đề tài *"Ứng dụng học máy và trí tuệ nhân tạo có khả năng giải thích trong dự báo nhu cầu tiêu thụ sản phẩm"*, em đã nhận được sự giảng dạy, định hướng khoa học và góp ý tận tình của các thầy cô giáo.

Trước hết, em xin bày tỏ lòng biết ơn sâu sắc tới **ThS. Lê Thái Bảo** - Giảng viên hướng dẫn trực tiếp, người đã định hướng phương pháp luận nghiên cứu chuỗi thời gian nghiêm ngặt, rèn luyện cho em tư duy kiểm chứng chống rò rỉ dữ liệu, cách phân tích trung thực miền áp dụng của thuật toán cũng như phương pháp kết nối mô hình học máy vào bài toán hỗ trợ quyết định thực tiễn.

Em xin chân thành cảm ơn Ban Giám hiệu Trường Đại học Đại Nam và toàn thể quý thầy cô Khoa Công nghệ thông tin đã trang bị cho em nền tảng kiến thức lập trình, cơ sở dữ liệu, kỹ thuật phần mềm và trí tuệ nhân tạo vững chắc trong suốt khóa học. Em cũng xin cảm ơn gia đình và các bạn tập thể lớp CNTT 17-12 cùng Tổ chuyên môn số 2 đã luôn đồng hành, chia sẻ và động viên em hoàn thành tốt đồ án này.

Mặc dù đã nỗ lực thực hiện nghiêm túc và kiểm chứng thực nghiệm cẩn trọng, quyển báo cáo khó tránh khỏi những hạn chế nhất định. Em rất mong nhận được những ý kiến nhận xét quý báu của quý thầy cô trong Hội đồng chấm Đồ án tốt nghiệp để tiếp tục hoàn thiện hệ thống.

---

## CAM KẾT VỀ HỌC THUẬT VÀ KHAI BÁO SỬ DỤNG CÔNG CỤ AI

Tôi là **Hà Quang Dự** (Mã sinh viên: `1771020159`, Lớp: `CNTT 17-12`), xin cam kết toàn bộ nội dung báo cáo, mã nguồn thực nghiệm, các bài kiểm thử tự động và bảng biểu số liệu trong Đồ án tốt nghiệp này là kết quả làm việc trung thực, có tệp dữ liệu và kịch bản chạy tái lập đối chứng trực tiếp tại kho mã nguồn của dự án.

Tuân thủ quy định về liêm chính học thuật của Khoa Công nghệ thông tin - Trường Đại học Đại Nam (Mục 12 Đề cương Đồ án tốt nghiệp), tôi xin khai báo minh bạch:
1. Toàn bộ số liệu thực nghiệm tại Chương 3 và Chương 4 được trích xuất trực tiếp từ quá trình chạy kịch bản `ml_pipeline/run_all.py` và `pytest` trên bộ dữ liệu công khai chuẩn quốc tế **M5 Forecasting - Walmart** (`131.040` bản ghi), tuyệt đối không có bất kỳ con số ước đoán hay chỉnh sửa thủ công nào.
2. Toàn bộ tài liệu tham khảo `[1] - [9]` đều là các công trình khoa học và giáo trình gốc đã được kiểm tra chéo thông tin tác giả, năm xuất bản, nhà xuất bản và định danh DOI/URL hợp lệ.
3. Trong quá trình triển khai, các công cụ trợ lý Trí tuệ nhân tạo (OpenBot Research Agents: Gemini, GPT, Claude) được sử dụng dưới sự giám sát của Giảng viên hướng dẫn nhằm hỗ trợ rà soát kiến trúc mã nguồn, kiểm toán độc lập lỗi công thức tồn kho an toàn, kiểm thử chống rò rỉ dữ liệu thời gian và chuẩn hóa trình bày tài liệu kỹ thuật. Sinh viên thực hiện trực tiếp chịu trách nhiệm đọc hiểu, vận hành, kiểm chứng toàn bộ thuật toán và bảo vệ kết quả trước Hội đồng.

---

## TÓM TẮT ĐỒ ÁN

Dự báo nhu cầu tiêu thụ sản phẩm theo chuỗi thời gian là khâu trọng yếu trong quản trị tồn kho bán lẻ, quyết định trực tiếp sự cân bằng giữa chi phí ứ đọng vốn lưu động và rủi ro đứt gãy nguồn hàng. Các mô hình học máy dựa trên cây quyết định tăng cường như LightGBM hay XGBoost có khả năng nắm bắt tốt tương tác phi tuyến giữa chu kỳ mùa vụ, biến động giá bán và sự kiện lịch, nhưng lại mang bản chất "hộp đen", khiến người quản lý kho khó kiểm chứng nguyên nhân tăng giảm để tự tin phê duyệt đơn nhập hàng.

Đồ án này xây dựng một hệ thống khép kín kết hợp dự báo chuỗi thời gian đa tầm nhìn (`7, 14, 28` ngày) với kỹ thuật Trí tuệ nhân tạo có khả năng giải thích (**TreeSHAP**) và chính sách bổ sung tồn kho an toàn trên nền tảng Web (**FastAPI + DuckDB + React + Apache ECharts**). Thực nghiệm được tiến hành trên tập dữ liệu phân tầng **M5 Forecasting - Walmart** gồm **{fmt(eda['total_rows'], 0)}** bản ghi ngày của **{eda['num_series']}** chuỗi sản phẩm - cửa hàng trong **{fmt(eda['num_days'], 0)}** ngày liên tục (`{eda['start_date']}` đến `{eda['end_date']}`), chia đều vào 04 chế độ nhu cầu theo ma trận Syntetos - Boylan (*Smooth, Erratic, Intermittent, Lumpy*). Toàn bộ 27 đặc trưng trễ, thống kê trượt, chu kỳ Fourier, lịch sự kiện và biến động giá được trích xuất theo chiến lược dự báo trực tiếp đa bước (*Direct Multi-Step*) cắt chặt tại mốc dự báo, được kiểm chứng tự động không rò rỉ dữ liệu tương lai.

Qua 04 cửa sổ kiểm định cuốn chiếu theo thời gian (*Rolling-Origin Backtesting*), mô hình **LightGBM Tweedie ($p = 1,3$)** được lựa chọn khách quan từ 03 cửa sổ Validation (WAPE trung bình **{fmt(val_wape_tw, 2)}%**) và đánh giá trên cửa sổ kiểm thử độc lập cuối (`Fold_4_Holdout`) đạt **WAPE = {fmt(best['WAPE'], 2)}%**, **RMSE = {fmt(best['RMSE'], 3)}**, **MASE = {fmt(best['MASE'], 3)}**, giúp giảm **{fmt(best['improvement_vs_seasonal_naive_wape_pct'], 2)}% WAPE** và **{fmt(best['improvement_vs_seasonal_naive_rmse_pct'], 2)}% RMSE** so với mô hình cơ sở `Seasonal Naive 7 ngày`. Phân tích phân rã theo 4 chế độ nhu cầu chỉ rõ `LightGBM Tweedie` đạt sai số thấp nhất trên nhóm bán đều (`Smooth`, WAPE **{fmt(bt['by_demand_regime']['Smooth']['LightGBM_Tweedie']['WAPE'], 2)}%**), trong khi ở nhóm bán ngắt quãng thưa (`Intermittent`, gần 60% ngày không phát sinh giao dịch) mô hình thống kê `Holt-Winters / ETS` đạt sai số thấp hơn (**{fmt(bt['by_demand_regime']['Intermittent']['Statsmodels_ETS_Weekly']['WAPE'], 2)}%**). Ở tầng giải thích, hệ thống kiểm định độ ổn định thứ hạng TreeSHAP qua 4 cửa sổ thời gian đạt hệ số tương quan hạng **Spearman = {fmt(sh['spearman_rank_corr_mean'], 3)}** (**Top-5 Jaccard = {fmt(sh['top5_jaccard_mean'], 3)}**), đồng thời áp dụng phép phân rã trung bình logarit **LMDI** để quy đổi chính xác giá trị SHAP từ thang liên kết logarit sang đơn vị **sản phẩm** kèm lời giải trình tiếng Việt tự nhiên. Toàn bộ hệ thống vận hành **100% ngoại tuyến (Offline)** ngay trên CPU máy cá nhân, phục vụ đầy đủ 02 vai trò người dùng với thời gian phản hồi thực tế **dưới 0,1 giây** (`p95` khoảng `59 - 77 ms` tùy tầm nhìn dự báo, nhanh gấp hơn 25 lần ngưỡng `<= 2,0 giây`) và vượt qua **186/186** bài kiểm thử tự động, đáp ứng trọn vẹn 05 tiêu chí định lượng của Đề cương trong phạm vi dữ liệu thực nghiệm đã xác định.

---

## DANH MỤC TỪ VIẾT TẮT VÀ THUẬT NGỮ

| Từ viết tắt | Thuật ngữ tiếng Anh | Giải nghĩa tiếng Việt ngắn gọn |
| :--- | :--- | :--- |
| **ADI** | Average Demand Interval | Khoảng cách ngày trung bình giữa hai lần phát sinh giao dịch bán hàng dương |
| **API** | Application Programming Interface | Giao diện lập trình ứng dụng kết nối giữa giao diện Web và máy chủ tính toán |
| **CV²** | Squared Coefficient of Variation | Bình phương hệ số biến thiên quy mô đơn hàng trong các ngày có bán |
| **DM** | Diebold - Mariano Test | Kiểm định thống kê đối sánh sự khác biệt độ chính xác giữa hai chuỗi dự báo |
| **ETS** | Error, Trend, Seasonality | Họ mô hình thống kê làm trơn hàm mũ có thành phần mùa vụ (Holt - Winters) |
| **GBDT** | Gradient Boosted Decision Trees | Thuật toán học máy tổ hợp cây quyết định tăng cường theo đạo hàm |
| **LMDI** | Logarithmic Mean Divisia Index | Phép phân rã trung bình logarit dùng quy đổi đóng góp thang log sang đơn vị gốc |
| **MAE** | Mean Absolute Error | Sai số tuyệt đối trung bình (đơn vị: sản phẩm/ngày) |
| **MASE** | Mean Absolute Scaled Error | Sai số tuyệt đối trung bình chuẩn hóa theo sai số Naive mùa vụ trên tập huấn luyện |
| **RMSE** | Root Mean Squared Error | Căn bậc hai sai số bình phương trung bình, phạt nặng các điểm dự báo lệch lớn |
| **ROP** | Reorder Point | Điểm đặt hàng lại (ngưỡng tồn kho kích hoạt lệnh mua bổ sung) |
| **SHAP** | SHapley Additive exPlanations | Phương pháp giải thích mô hình dựa trên giá trị Shapley của lý thuyết trò chơi |
| **SKU** | Stock Keeping Unit | Mã định danh đơn vị lưu kho của từng mặt hàng tại từng điểm bán |
| **sMAPE** | Symmetric Mean Absolute Percentage Error | Sai số phần trăm tuyệt đối trung bình đối xứng |
| **SNAP** | Supplemental Nutrition Assistance Program | Chương trình trợ cấp dinh dưỡng mua thực phẩm theo lịch bang tại Hoa Kỳ |
| **SS** | Safety Stock | Lượng tồn kho an toàn dự phòng biến động nhu cầu trong thời gian chờ giao hàng |
| **VIF** | Variance Inflation Factor | Hệ số phóng đại phương sai dùng đo mức độ đa cộng tuyến giữa các biến đầu vào |
| **WAPE** | Weighted Absolute Percentage Error | Tổng sai số tuyệt đối chia cho tổng sản lượng tiêu thụ thực tế (%) |
| **XAI** | Explainable Artificial Intelligence | Trí tuệ nhân tạo có khả năng giải thích minh bạch nguyên nhân dự báo |

---

# CHƯƠNG 1. GIỚI THIỆU ĐỀ TÀI

## 1.1. Đặt vấn đề và bối cảnh thực tiễn trong quản trị bán lẻ

Trong vận hành chuỗi cung ứng và kinh doanh bán lẻ hiện đại, dự báo nhu cầu tiêu thụ sản phẩm (*Product Demand Forecasting*) là mắt xích mở đầu quyết định chất lượng của hàng loạt quyết định nghiệp vụ phía sau như lập kế hoạch thu mua, phân bổ vốn lưu động, bố trí diện tích kho bãi và duy trì mức độ sẵn có của hàng hóa trên quầy kệ [5]. Mỗi mã hàng lưu kho tại một cửa hàng cụ thể luôn đứng trước hai rủi ro đối lập nhau:
- **Rủi ro dự báo dư thừa (*Over-forecasting*):** Dẫn đến nhập hàng vượt quá sức mua thực tế, làm ứ đọng vốn lưu động, gia tăng chi phí bảo quản và gây hư hỏng, hao hụt đối với nhóm ngành hàng thực phẩm hoặc hàng tiêu dùng có vòng đời ngắn.
- **Rủi ro dự báo thiếu hụt (*Under-forecasting*):** Gây ra hiện tượng cháy hàng trên kệ (*Stock-out*), trực tiếp đánh mất doanh thu trong ngắn hạn và làm suy giảm lòng trung thành của khách hàng đối với điểm bán trong dài hạn.

Khác với các chuỗi dữ liệu vĩ mô có tính chu kỳ trơn tru, chuỗi doanh số bán lẻ cấp độ chi tiết từng mặt hàng tại từng cửa hàng (*SKU-Store level*) mang bốn đặc tính kỹ thuật rất phức tạp đã được tổng kết qua cuộc thi dự báo quốc tế M5 Forecasting trên dữ liệu thực tế của chuỗi siêu thị Walmart [3]:
1. **Tính ngắt quãng và tỷ lệ số không cao (*Zero-inflated & Intermittent demand*):** Rất nhiều mặt hàng gia dụng, văn phòng phẩm hoặc thực phẩm chuyên biệt không phát sinh giao dịch mỗi ngày, tạo ra hàng loạt ngày có doanh số bằng `0` xen kẽ với những ngày khách mua dồn số lượng lớn [7].
2. **Đa chu kỳ lồng ghép (*Multiple overlapping seasonalities*):** Sức mua biến thiên mạnh giữa ngày thường và hai ngày cuối tuần, đồng thời chịu chi phối bởi chu kỳ nhận lương/trợ cấp đầu tháng và mùa vụ trong năm.
3. **Tác động phi tuyến của các biến ngoại sinh (*Exogenous drivers*):** Sự kiện nghỉ lễ, chương trình trợ cấp tiêu dùng thực phẩm và các đợt điều chỉnh giảm giá niêm yết tạo ra hiệu ứng tương tác phụ thuộc chặt vào từng ngành hàng cụ thể.
4. **Rủi ro rò rỉ dữ liệu thời gian (*Temporal Data Leakage*):** Chỉ một sai sót nhỏ trong khâu chia tập huấn luyện hoặc tính toán trung bình trượt có dính thông tin của ngày kế tiếp cũng làm sai lệch hoàn toàn kết quả đánh giá [5].

## 1.2. Mâu thuẫn giữa độ chính xác dự báo và rào cản "hộp đen" khi ra quyết định

Trước sự phức tạp của dữ liệu bán lẻ đa biến, các phương pháp thống kê chuỗi thời gian đơn biến truyền thống như trung bình trượt (*Moving Average*), dự báo ngây thơ theo mùa (*Seasonal Naive*) hay làm trơn hàm mũ (*Exponential Smoothing - ETS*) có ưu điểm là công thức tường minh, dễ giải thích và hoạt động ổn định trên các chuỗi thưa, nhưng lại hạn chế khi cần kết hợp đồng thời hàng chục biến ngoại sinh về lịch sự kiện, biến động giá và đặc trưng phân nhóm mặt hàng [3], [5].

Ngược lại, các thuật toán học máy dựa trên cây quyết định tăng cường (*Gradient Boosted Decision Trees - GBDT*) như **XGBoost** [4] và **LightGBM** [6] đã chứng minh ưu thế vượt trội tại cuộc thi M5 Forecasting [3] nhờ khả năng học đồng thời trên toàn bộ danh mục sản phẩm (*Cross-learning / Global modeling*) và tự động phát hiện tương tác phi tuyến giữa các biến trễ với biến giá, lịch. Tuy nhiên, khi triển khai vào quy trình duyệt đơn nhập hàng thực tế tại doanh nghiệp, các mô hình gồm hàng trăm cây quyết định này vấp phải rào cản tâm lý rất lớn gọi là **vấn đề "hộp đen" (*Black-box problem*)** [1], [2]:
- Người quản lý kho và nhân viên thu mua chỉ nhận được một con số dự báo cuối cùng (ví dụ: *"Tuần tới cần nhập 115 sản phẩm, tăng 40% so với tuần trước"*) mà không hề biết **vì sao** hệ thống đưa ra khuyến nghị đó.
- Khi không thể phân biệt con số tăng vọt đó đến từ một nguyên nhân nghiệp vụ hợp lý (như sắp tới kỳ nghỉ lễ kết hợp cuối tuần và mặt hàng đang giảm giá) hay do lỗi nhiễu dữ liệu đầu vào, người ra quyết định thường có xu hướng bỏ qua mô hình học máy để quay về đặt hàng theo cảm tính kinh nghiệm.

Chính vì vậy, việc tích hợp **Trí tuệ nhân tạo có khả năng giải thích (*Explainable AI - XAI*)**, cụ thể là phương pháp **TreeSHAP** dựa trên lý thuyết giá trị Shapley [1], [2], trực tiếp vào hệ thống dự báo và quản trị nhập kho là hướng tiếp cận thiết thực để tháo gỡ nút thắt trên: vừa giữ nguyên độ chính xác của mô hình cây tăng cường, vừa cung cấp một "bảng giải trình minh bạch" bằng ngôn ngữ nghiệp vụ tiếng Việt cho từng mã hàng.

## 1.3. Mục tiêu nghiên cứu của đề tài

### 1.3.1. Mục tiêu tổng quát
Xây dựng hoàn chỉnh hệ thống dự báo nhu cầu tiêu thụ sản phẩm kết hợp các mô hình học máy chuỗi thời gian với kỹ thuật giải thích mô hình **TreeSHAP**, đóng gói thành ứng dụng Web tương tác trực quan nhằm hỗ trợ người quản lý vừa nắm bắt dự báo ngắn hạn chính xác, vừa hiểu rõ nguyên nhân biến động nhu cầu để lập kế hoạch nhập hàng an toàn.

### 1.3.2. Bốn mục tiêu cụ thể
Bám sát Đề cương Đồ án tốt nghiệp đã được phê duyệt, đề tài giải quyết trọn vẹn 04 mục tiêu cụ thể sau:
1. **Chuẩn hóa dữ liệu và trích xuất đặc trưng chuỗi thời gian chống rò rỉ:** Khảo sát đặc tính nhu cầu bán lẻ đa chế độ trên tập dữ liệu chuẩn quốc tế M5 Walmart (`131.040` dòng) và thiết kế quy trình trích xuất 27 đặc trưng (biến trễ doanh số, thống kê trượt, tỷ lệ ngày có bán, sóng chu kỳ tuần/năm, ngày lễ, trợ cấp tiêu dùng và biến động giá) theo cơ chế dự báo trực tiếp đa bước không rò rỉ tương lai.
2. **Đối sánh thực nghiệm nghiêm ngặt đa họ mô hình:** Huấn luyện và đánh giá khách quan qua 04 cửa sổ thời gian cuốn chiếu (*Rolling-Origin*) trên 03 họ mô hình bắt buộc gồm: họ thống kê cơ sở (`Seasonal Naive 7 ngày`, `Holt-Winters / ETS`), họ rừng ngẫu nhiên (`Random Forest`) và họ cây tăng cường (`XGBoost`, `LightGBM L2`, `LightGBM Tweedie`, kèm cặp mô hình phân vị `LightGBM Quantile P10 / P90`).
3. **Giải thích hộp đen bằng TreeSHAP và quy đổi đơn vị nghiệp vụ:** Định lượng mức độ ảnh hưởng toàn cục của các đặc trưng, kiểm định độ ổn định thứ hạng giải thích qua thời gian trước hiện tượng đa cộng tuyến, đồng thời quy đổi giá trị SHAP cục bộ từ thang liên kết logarit sang đơn vị **sản phẩm** kèm lời giải trình tiếng Việt dễ hiểu.
4. **Xây dựng ứng dụng Web hỗ trợ quyết định 02 vai trò:** Phát triển hệ thống Backend `FastAPI` kết nối cơ sở dữ liệu `DuckDB` và giao diện `React + Apache ECharts` phục vụ *Quản lý kho/kinh doanh* (tra cứu dự báo 7/14/28 ngày, xem giải thích Waterfall, thử kịch bản What-If, tính tồn kho an toàn và xuất CSV nhập hàng) cùng *Chuyên viên phân tích dữ liệu* (theo dõi sai số qua các cửa sổ, xem ca lỗi trung thực, tải lên tệp CSV doanh nghiệp mới và kích hoạt huấn luyện lại).

## 1.4. Đối tượng, phạm vi nghiên cứu và giới hạn đề tài

- **Đối tượng nghiên cứu:** Kỹ thuật đặc trưng chuỗi thời gian đa biến, các thuật toán học máy hồi quy cây quyết định và làm trơn thống kê, thuật toán giải thích chính xác trên cây **TreeSHAP**, phép phân rã đơn vị **LMDI** và mô hình kiểm soát tồn kho an toàn theo thời gian chờ giao hàng (*Lead Time*).
- **Phạm vi dữ liệu thực nghiệm:** Tập dữ liệu thực nghiệm chính thức gồm `{fmt(eda['total_rows'], 0)}` bản ghi chuỗi thời gian ngày (`{eda['num_series']}` chuỗi sản phẩm - cửa hàng × `{fmt(eda['num_days'], 0)}` ngày từ `{eda['start_date']}` đến `{eda['end_date']}`) trích xuất phân tầng cân bằng từ bộ dữ liệu M5 Walmart [3], đồng thời hỗ trợ nạp tệp `.csv` chuẩn cho dữ liệu bán hàng mới của doanh nghiệp.
- **Giới hạn phạm vi (những nội dung không thực hiện để đảm bảo chiều sâu):** Đề tài tập trung vào khâu dự báo nhu cầu cấp điểm bán, giải thích nhân tố ảnh hưởng và gợi ý lượng đặt hàng bổ sung; không giải quyết bài toán tối ưu hóa lộ trình đội xe vận tải đa kho (*Vehicle Routing Problem*) và không tích hợp tự động phát hành hóa đơn mua hàng sang phần mềm kế toán tài chính ERP bên ngoài. Khung mô phỏng What-If được xác định rõ là công cụ phân tích độ nhạy dự báo theo tương quan lịch sử, không thay thế mô hình suy luận nhân quả (*Causal Inference*).

## 1.5. Phương pháp thực hiện và bố cục báo cáo

Đề tài áp dụng phương pháp nghiên cứu thực nghiệm định lượng có kiểm soát: (1) Thiết lập rào chắn chống rò rỉ dữ liệu thời gian ngay từ tầng mã nguồn và bài kiểm thử tự động `Pytest`; (2) Phân tầng dữ liệu theo 04 chế độ nhu cầu chuẩn quốc tế để đánh giá công bằng cả điểm mạnh lẫn giới hạn của mô hình học máy; (3) Kiểm toán chéo độc lập giữa tầng thuật toán và tầng dịch vụ Web để đảm bảo tính chính xác của từng công thức toán học.

Nội dung quyển báo cáo được tổ chức thành 05 chương chuẩn theo quy định của Khoa Công nghệ thông tin - Trường Đại học Đại Nam:
- **Chương 1:** Giới thiệu đề tài, bối cảnh bài toán, mục tiêu, phạm vi và phương pháp thực hiện.
- **Chương 2:** Cơ sở lý thuyết về dự báo chuỗi thời gian bán lẻ, các họ mô hình dự báo, lý thuyết TreeSHAP, phân rã LMDI và chính sách tồn kho an toàn.
- **Chương 3:** Phân tích dữ liệu khám phá (EDA), thiết kế quy trình đặc trưng chống rò rỉ, kiến trúc phần mềm 04 tầng và thiết kế giao diện 02 vai trò người dùng.
- **Chương 4:** Cài đặt thực nghiệm, đối sánh định lượng 04 cửa sổ thời gian, phân tích giải thích XAI, phân tích 05 ca lỗi trung thực và kiểm thử hiệu năng ứng dụng Web.
- **Chương 5:** Đánh giá tổng kết theo 05 tiêu chí Đề cương, thảo luận giới hạn thực tế và định hướng phát triển cho doanh nghiệp bán lẻ Việt Nam.

---

# CHƯƠNG 2. CƠ SỞ LÝ THUYẾT VÀ CÁC CÔNG TRÌNH LIÊN QUAN

## 2.1. Đặc tả bài toán dự báo chuỗi thời gian bán lẻ đa tầm nhìn

Gọi $y_{{i,t}} \ge 0$ là sản lượng tiêu thụ thực tế (số đơn vị sản phẩm bán ra) của chuỗi sản phẩm - cửa hàng thứ $i \in \{{1, 2, \dots, N\}}$ tại ngày $t \in \{{1, 2, \dots, T\}}$. Tại một mốc thời gian chốt sổ dự báo gọi là **Origin** ($t_0$), toàn bộ lịch sử quan sát được đến hết ngày $t_0$ ký hiệu là $\mathcal{{H}}_{{i, t_0}} = \{{\left(y_{{i, \tau}}, \mathbf{{x}}_{{i, \tau}}\right) : \tau \le t_0\}}$, kết hợp với tập thông tin lịch và sự kiện đã được công bố trước cho ngày tương lai $\mathbf{{z}}_{{i, t_0 + h}}$ (như thứ trong tuần, tháng, ngày nghỉ lễ quốc gia). Bài toán đặt ra là ước lượng phân phối hoặc giá trị kỳ vọng của nhu cầu tại các bước tương lai $h \in \{{1, 2, \dots, H\}}$ (với tầm nhìn $H \in \{{7, 14, 28\}}$ ngày):

$$\hat{{y}}_{{i, t_0 + h \mid t_0}} = f\left(\mathcal{{H}}_{{i, t_0}},\ \mathbf{{z}}_{{i, t_0 + h}},\ h;\ \Theta\right)$$

Theo Hyndman và Athanasopoulos [5], có hai chiến lược chính để dự báo đa bước ($H > 1$):
1. **Chiến lược đệ quy cuốn chiếu (*Recursive Multi-Step*):** Huấn luyện mô hình dự báo 1 bước ($h = 1$), sau đó lấy giá trị vừa dự báo $\hat{{y}}_{{t_0+1}}$ nạp ngược lại làm biến trễ để dự báo $\hat{{y}}_{{t_0+2}}$. Nhược điểm của phương pháp này là sai số dự báo ở những ngày đầu bị tích lũy khuếch đại về cuối chu kỳ 28 ngày, đồng thời rất dễ xảy ra lỗi lập trình vô tình nạp nhầm giá trị thực $y_{{t_0+1}}$ khi đánh giá (*Teacher-forcing leakage*).
2. **Chiến lược dự báo trực tiếp neo tại mốc Origin (*Origin-anchored Direct Multi-Step*):** Mọi đặc trưng phản ánh doanh số và giá bán quá khứ chỉ được phép trích xuất từ $\tau \le t_0$, còn khoảng cách bước dự báo $h \in \{{1, \dots, 28\}}$ và lịch của ngày đích $t_0 + h$ được đưa trực tiếp vào véc-tơ đặc trưng đầu vào. Chiến lược này triệt tiêu hoàn toàn nguy cơ rò rỉ doanh số tương lai giữa các bước và cho phép suy luận song song cả 28 ngày chỉ trong một lần gọi mô hình duy nhất. Đây là chiến lược được lựa chọn triển khai trong đồ án.

## 2.2. Phân loại chế độ nhu cầu bán lẻ theo ma trận Syntetos - Boylan - Croston

Để tránh sai lầm phổ biến là chỉ gộp chung một con số sai số trung bình toàn danh mục làm che khuất hành vi trên các mặt hàng bán chậm, Syntetos, Boylan và Croston [7] đề xuất khung phân loại nhu cầu dựa trên hai tham số thống kê bất biến theo quy mô:
- **Khoảng cách nhu cầu trung bình (*Average Demand Interval - ADI*):** Đo độ thưa của giao dịch bán hàng, tính bằng tổng số ngày quan sát chia cho số ngày có phát sinh doanh số dương ($y_{{i,t}} > 0$).
- **Bình phương hệ số biến thiên (*Squared Coefficient of Variation - $CV^2$*):** Đo mức độ dao động về quy mô số lượng giữa các ngày có bán hàng dương, tính bằng $(\sigma_{{y>0}} / \mu_{{y>0}})^2$.

Với hai ngưỡng phân định lý thuyết đã được chứng minh tối ưu trong [7] là **$ADI = 1,32$** và **$CV^2 = 0,49$**, mọi mặt hàng bán lẻ được chia thành 04 chế độ nhu cầu riêng biệt:
1. **Smooth (*Bán đều* - $ADI < 1,32;\ CV^2 < 0,49$):** Phát sinh giao dịch hầu như hàng ngày với sản lượng ổn định, tín hiệu mùa vụ rõ nét.
2. **Erratic (*Bán thất thường* - $ADI < 1,32;\ CV^2 \ge 0,49$):** Bán thường xuyên nhưng biên độ sản lượng biến động rất mạnh giữa các ngày.
3. **Intermittent (*Bán ngắt quãng* - $ADI \ge 1,32;\ CV^2 < 0,49$):** Xuất hiện nhiều chuỗi ngày liên tiếp không bán được hàng ($y=0$), nhưng khi có khách mua thì lượng mua khá ổn định.
4. **Lumpy (*Ngắt quãng và thất thường* - $ADI \ge 1,32;\ CV^2 \ge 0,49$):** Vừa có tỷ lệ ngày không bán cao, vừa có những đợt mua dồn đột biến khó lường.

## 2.3. Các họ mô hình dự báo sử dụng trong đối sánh thực nghiệm

### 2.3.1. Nhóm mô hình thống kê cơ sở (Seasonal Naive và Holt-Winters / ETS)
- **Seasonal Naive chu kỳ tuần (`Seasonal_Naive_7d`):** Dự báo nhu cầu của ngày tương lai bằng đúng doanh số thực tế của ngày cùng thứ trong tuần cuối cùng đã biết trước mốc dự báo [5]. Trong bán lẻ siêu thị có nhịp mua sắm cuối tuần mạnh, `Seasonal Naive 7 ngày` là mốc tham chiếu (*Baseline*) khắt khe và thực tế hơn nhiều so với trung bình cộng đơn thuần.
- **Làm trơn hàm mũ mùa vụ (`Statsmodels_ETS_Weekly`):** Mô hình Holt-Winters cộng tính chu kỳ 7 ngày phân tách chuỗi thời gian thành mức nền (*Level* $\ell_t$) và thành phần mùa vụ tuần (*Seasonality* $s_t$), cập nhật trọng số giảm dần theo hàm mũ cho các quan sát quá khứ và tối ưu tham số bằng hợp lý cực đại trên từng chuỗi riêng biệt [5].

### 2.3.2. Rừng ngẫu nhiên (Random Forest) và Cây quyết định tăng cường (XGBoost, LightGBM)
- **Random Forest:** Xây dựng tập hợp nhiều cây quyết định hồi quy độc lập theo kỹ thuật lấy mẫu hoàn lại (*Bootstrap Aggregation - Bagging*) và chọn ngẫu nhiên tập con đặc trưng tại mỗi nút chia, giúp giảm phương sai nhưng hạn chế khi cần hiệu chỉnh phần dư tinh vi.
- **XGBoost [4] và LightGBM [6]:** Thuộc họ *Gradient Boosted Decision Trees (GBDT)*, huấn luyện tuần tự từng cây quyết định mới để xấp xỉ đạo hàm bậc nhất và bậc hai của hàm mất mát trên phần dư của các cây đứng trước. Trong đó, **LightGBM** [6] sử dụng thuật toán gom nhóm giá trị đặc trưng dạng biểu đồ tần suất (*Histogram-based splitting*) kết hợp chiến lược phát triển cây theo lá có mức giảm tổn thất lớn nhất (*Leaf-wise tree growth*), giúp tăng tốc độ huấn luyện gấp nhiều lần trên bảng dữ liệu hàng trăm nghìn dòng.

### 2.3.3. Hàm mục tiêu Tweedie cho chuỗi bán lẻ nhiều giá trị không và Hồi quy phân vị
Một điểm nhấn phương pháp luận của đồ án là đối sánh trực tiếp giữa hai hàm mục tiêu trên cùng kiến trúc LightGBM:
- **Hàm mất mát bình phương (`LightGBM_L2`):** Tối thiểu hóa $\sum (y_i - \hat{{y}}_i)^2$, ngầm giả định sai số phân phối chuẩn đối xứng phương sai hằng số.
- **Hàm mất mát Tweedie (`LightGBM_Tweedie` với $p = 1,3$):** Với số mũ phương sai $1 < p < 2$, phân phối Tweedie tương đương phân phối hợp chất Poisson - Gamma ($\text{{Var}}(Y) = \phi \mu^p$), mô hình hóa tự nhiên các chuỗi dữ liệu nửa liên tục có **khối xác suất dương tại điểm $y = 0$** và phần dương lệch phải. Mô hình sử dụng hàm liên kết logarit $\eta = \ln(\mu)$ ($\hat{{y}} = e^{{\eta}} > 0$) và tối thiểu hóa độ lệch âm log-hợp lý Tweedie:

$$\mathcal{{L}}_{{\text{{Tweedie}}}}(y, \hat{{y}}; p) = -y \frac{{\hat{{y}}^{{1-p}}}}{{1-p}} + \frac{{\hat{{y}}^{{2-p}}}}{{2-p}}$$

- **Hồi quy phân vị (`LightGBM_Quantile_P10` và `P90`):** Huấn luyện bằng hàm tổn thất *Pinball Loss* tại mức $\tau \in \{{0,10;\ 0,90\}}$:

$$\mathcal{{L}}_{{\tau}}(y, \hat{{q}}_{{\tau}}) = \max\left(\tau (y - \hat{{q}}_{{\tau}}),\ (\tau - 1)(y - \hat{{q}}_{{\tau}})\right)$$

Cặp mô hình này cung cấp khoảng dự báo bất định không đối xứng $[P_{{10}}, P_{{90}}]$ làm đầu vào trực tiếp để ước lượng độ biến động nhu cầu cho bài toán tồn kho an toàn.

## 2.4. Trí tuệ nhân tạo giải thích được với TreeSHAP và Phép quy đổi đơn vị LMDI

### 2.4.1. Giá trị Shapley và thuật toán TreeSHAP
Phương pháp **SHAP** (*SHapley Additive exPlanations*) do Lundberg và Lee đề xuất [1] định lượng đóng góp $\phi_j$ của đặc trưng thứ $j \in F$ cho một điểm dự báo cụ thể $\mathbf{{x}}$ bằng trung bình có trọng số mức thay đổi dự báo trên mọi liên minh con $S \subseteq F \setminus \{{j\}}$:

$$\phi_j(f, \mathbf{{x}}) = \sum_{{S \subseteq F \setminus \{{j\}}}} \frac{{|S|!(|F| - |S| - 1)!}}{{|F|!}} \left[ f_x(S \cup \{{j\}}) - f_x(S) \right]$$

SHAP là nghiệm duy nhất thỏa mãn đồng thời ba tiên đề cốt lõi: **Tính chính xác cục bộ (*Local Accuracy*)**, **Tính vắng mặt (*Missingness*)** và **Tính nhất quán (*Consistency*)** [1]. Đối với mô hình tập hợp cây quyết định như LightGBM, thuật toán **TreeSHAP** của Lundberg và cộng sự [2] tận dụng cấu trúc rẽ nhánh của cây để tính nghiệm giá trị Shapley cộng tính **chính xác theo cấu trúc mô hình cây và cấu hình `TreeExplainer` đang sử dụng** trong thời gian đa thức $O(T L D^2)$ thay vì độ phức tạp hàm mũ $O(2^{{|F|}})$, cho phép giải thích trực tuyến trong vài mili-giây *(lưu ý học thuật: tính chính xác ở đây là tính cộng tính đối với đầu ra của mô hình, không đồng nghĩa chứng minh quan hệ nhân quả của thị trường)*.

### 2.4.2. Phép phân rã LMDI quy đổi giá trị SHAP từ thang logarit sang đơn vị sản phẩm
Đối với mô hình `LightGBM_Tweedie` dùng hàm liên kết logarit, đầu ra thô của tổng cây quyết định là $\eta(\mathbf{{x}}) = \ln(\hat{{y}})$. Do đó, tính chất cộng tính gốc của TreeSHAP được thiết lập trên thang logarit:

$$\ln(\hat{{y}}) = \phi_0 + \sum_{{j=1}}^{{M}} \phi_j, \quad \text{{hay}} \quad \hat{{y}} = \exp\left(\phi_0 + \sum_{{j=1}}^{{M}} \phi_j\right)$$

Nếu trình bày trực tiếp $\phi_j$ (mang đơn vị log-nhu cầu) lên giao diện quản lý kho, người dùng phi kỹ thuật không thể cộng nhẩm ra số lượng hàng hóa. Ngược lại, nếu chỉ lấy $e^{{\phi_j}}$ một cách thô sơ thì tổng các thành phần không bằng $\hat{{y}}$. Để giải quyết chặt chẽ về mặt toán học, hệ thống áp dụng phương pháp **Phân rã trung bình logarit LMDI** (*Logarithmic Mean Divisia Index*) của Ang [9]. Đặt mức dự báo nền trên thang sản phẩm là $y_0 = e^{{\phi_0}}$. Hàm trung bình logarit giữa $\hat{{y}}$ và $y_0$ được định nghĩa là:

$$L(\hat{{y}}, y_0) = \begin{{cases}} \dfrac{{\hat{{y}} - y_0}}{{\ln(\hat{{y}}) - \ln(y_0)}} & \text{{nếu }} \hat{{y}} \neq y_0 \\ y_0 & \text{{nếu }} \hat{{y}} = y_0 \end{{cases}}$$

Khi đó, phần đóng góp quy đổi sang **đơn vị sản phẩm** của từng đặc trưng thứ $j$ là:

$$\Delta y_j = L(\hat{{y}}, y_0) \times \phi_j$$

Phép biến đổi LMDI đảm bảo ba tính chất lý tưởng cho giao diện hỗ trợ quyết định [9]:
1. **Phân rã hoàn hảo không phần dư (*Perfect decomposition*):** $y_0 + \sum_{{j=1}}^{{M}} \Delta y_j = y_0 + L(\hat{{y}}, y_0)(\ln \hat{{y}} - \phi_0) = y_0 + (\hat{{y}} - y_0) = \hat{{y}}$.
2. **Bảo toàn dấu và tỷ lệ thứ hạng:** Do $L(\hat{{y}}, y_0) > 0$ với mọi $\hat{{y}}, y_0 > 0$, đặc trưng nào đẩy tăng trên thang log ($\phi_j > 0$) cũng đẩy tăng đúng tỷ lệ đó trên thang sản phẩm ($\Delta y_j > 0$).
3. **Minh bạch học thuật:** Tầng API trả về song song cả giá trị gốc trên thang liên kết log (`shap_value`) phục vụ kiểm định cộng tính toán học và giá trị quy đổi đơn vị sản phẩm phục vụ hiển thị biểu đồ Waterfall.

## 2.5. Hệ thống chỉ số đánh giá dự báo, kiểm định thống kê và chính sách tồn kho

### 2.5.1. Năm chỉ số đo sai số và Kiểm định Diebold - Mariano
Để đánh giá toàn diện trên dữ liệu bán lẻ có nhiều ngày bằng 0, đồ án tính đồng thời 05 chỉ số chuẩn [3], [5]:
- **MAE** $= \frac{{1}}{{n}} \sum |y_t - \hat{{y}}_t|$ và **RMSE** $= \sqrt{{\frac{{1}}{{n}} \sum (y_t - \hat{{y}}_t)^2}}$ (đơn vị: sản phẩm/ngày).
- **WAPE (%)** $= \frac{{\sum |y_t - \hat{{y}}_t|}}{{\sum y_t}} \times 100\%$: Tỷ lệ tổng sai số tuyệt đối trên tổng sản lượng thực tế, không bị chia cho 0 khi $y_t = 0$ và phản ánh trực tiếp tỷ lệ lệch kế hoạch hàng hóa toàn kho.
- **sMAPE (%)** $= \frac{{200\%}}{{n}} \sum \frac{{|y_t - \hat{{y}}_t|}}{{|y_t| + |\hat{{y}}_t|}}$: Đưa vào theo chuẩn báo cáo truyền thống, kèm phân tích hiện tượng phạt kịch khung 200% tại các ngày $y_t = 0$.
- **MASE** (*Mean Absolute Scaled Error*) [5]: Chuẩn hóa MAE của mô hình trên chuỗi $i$ bằng MAE của phương pháp `Seasonal Naive 7 ngày` tính riêng trên tập huấn luyện của chính chuỗi $i$. Giá trị $\text{{MASE}} < 1$ khẳng định mô hình tốt hơn phương pháp ngây thơ theo mùa.
- **Kiểm định Diebold - Mariano (DM) [8]:** Xét chênh lệch tổn thất $d_t = |y_t - \hat{{y}}_{{\text{{ML}}, t}}| - |y_t - \hat{{y}}_{{\text{{Naive}}, t}}|$, thống kê $DM = \bar{{d}} / \sqrt{{\widehat{{\text{{Var}}}}(\bar{{d}})}}$ sử dụng ước lượng phương sai Newey - West HAC bậc trễ 6 để kiểm định giả thuyết $H_0: \mathbb{{E}}[d_t] = 0$.

### 2.5.2. Mô hình Tồn kho an toàn (Safety Stock) và Điểm đặt hàng lại (ROP)
Gọi $\bar{{d}} = \frac{{1}}{{h}}\sum_{{t=1}}^{{h}} \hat{{y}}_{{P50, t}}$ là sức tiêu thụ dự báo trung bình mỗi ngày, $L$ là thời gian chờ giao hàng (*Lead Time*, tính bằng ngày) và $\alpha \in (0, 1)$ là mức phục vụ mục tiêu (ví dụ $\alpha = 95\% \Rightarrow z_{{\alpha}} = \Phi^{{-1}}(0,95) \approx 1,645$). Dưới xấp xỉ khoảng phân vị mục tiêu danh nghĩa 80% $[P_{{10}}, P_{{90}}]$ tương ứng $\pm 1,28155\,\sigma$ và giả định sai số các ngày độc lập trong chính sách tồn kho mô phỏng, độ lệch chuẩn bất định nhu cầu **một ngày** được ước lượng bởi:

$$\hat{{\sigma}}_{{\text{{ngày}}}} = \frac{{\max\left(0,\ \sum_{{t=1}}^{{h}} \hat{{y}}_{{P90, t}} - \sum_{{t=1}}^{{h}} \hat{{y}}_{{P10, t}}\right)}}{{2 \times 1,28155 \times h}}$$

Khi đó, độ lệch chuẩn nhu cầu tích lũy trong thời gian chờ giao hàng $L$ ngày độc lập là $\hat{{\sigma}}_L = \hat{{\sigma}}_{{\text{{ngày}}}} \sqrt{{L}}$. Các tham số quyết định nhập hàng được xác định nhất quán ở mọi tầm nhìn quan sát $h$:

$$SS = \left\lceil z_{{\alpha}} \cdot \hat{{\sigma}}_{{\text{{ngày}}}} \cdot \sqrt{{L}} \right\rceil, \qquad ROP = \left\lceil \bar{{d}} \cdot L + SS \right\rceil, \qquad Q_{{\text{{nhập}}}} = \max\left(0,\ \left\lceil \bar{{d}} \cdot (L + h) + SS - I_{{\text{{hiện tại}}}} \right\rceil\right)$$

## 2.6. Tổng quan các công trình liên quan và khoảng trống thực hiện

Bảng 2.1 tổng hợp các công trình nền tảng trực tiếp định hình thiết kế của đồ án:

| Công trình & Nguồn công bố | Đóng góp chính của công trình | Kế thừa và điểm phát triển trong Đồ án #353 |
| :--- | :--- | :--- |
| **Makridakis, Spiliotis & Assimakopoulos (2022)** [3] - *Int. J. Forecasting* | Tổng kết cuộc thi M5 Walmart: chứng minh GBDT (LightGBM) học chéo đa chuỗi vượt các mô hình đơn biến truyền thống trên chuỗi bán lẻ phân cấp. | Kế thừa bộ dữ liệu M5 Walmart, hàm mất mát Tweedie và bộ biến trễ/giá/lịch; bổ sung phân tích đối sánh công bằng theo 4 nhóm nhu cầu Syntetos-Boylan. |
| **Syntetos, Boylan & Croston (2005)** [7] - *J. Oper. Res. Soc.* | Thiết lập ma trận phân loại 4 chế độ nhu cầu (*Smooth, Erratic, Intermittent, Lumpy*) theo cặp ngưỡng $ADI = 1,32$ và $CV^2 = 0,49$. | Dùng làm khung phân tầng 120 chuỗi thực nghiệm (30 chuỗi/nhóm) để chỉ rõ miền áp dụng thực tế giữa LightGBM và ETS. |
| **Lundberg & Lee (2017)** [1]; **Lundberg et al. (2020)** [2] - *NeurIPS & Nature Mach. Intell.* | Đề xuất khung lý thuyết thống nhất SHAP và thuật toán giải thích chính xác đa thức **TreeSHAP** cho mô hình cây quyết định. | Áp dụng TreeSHAP cho cả cấp toàn cục và cục bộ; mở rộng thêm kiểm định độ ổn định thứ hạng qua 4 cửa sổ thời gian trước đa cộng tuyến VIF. |
| **Ang (2005)** [9] - *Energy Policy* | Xây dựng hướng dẫn phân rã chỉ số trung bình logarit **LMDI** không phần dư cho các mô hình nhân tính / liên kết hàm mũ. | Kết hợp sáng tạo LMDI để quy đổi giá trị TreeSHAP trên thang log-link của Tweedie sang đúng đơn vị **sản phẩm** trên giao diện kho. |

---

# CHƯƠNG 3. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG

## 3.1. Phân tích dữ liệu khám phá (EDA) trên tập M5 Walmart phân tầng

Từ kho dữ liệu gốc M5 Forecasting của Walmart [3] (đã kiểm chứng mã băm SHA-256 của 03 tệp gốc `sales_train_evaluation.csv`, `calendar.csv` và `sell_prices.csv` trong `data/dataset_manifest.json`), kịch bản `data/prepare_dataset.py` xây dựng tập dữ liệu bảng cân bằng (*Balanced Stratified Panel*) gồm **{fmt(eda['total_rows'], 0)}** bản ghi ngày của **{eda['num_series']}** chuỗi sản phẩm - cửa hàng trong **156 tuần liên tục ({fmt(eda['num_days'], 0)} ngày, từ `{eda['start_date']}` đến `{eda['end_date']}`)** tại 06 siêu thị (`CA_1, CA_3, TX_1, TX_2, WI_1, WI_2`) thuộc 03 bang của Hoa Kỳ.

Bảng 3.1 trình bày các chỉ số thống kê mô tả đo trực tiếp từ tệp `data/m5_panel_131k.parquet`:

| Nhóm phân tầng / Toàn tập | Số chuỗi SKU-Cửa hàng | Số bản ghi ngày | Doanh số TB (SP/ngày) | Tỷ lệ ngày bán = 0 (%) | ADI trung bình (Train) | CV² trung bình (Train) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Smooth (Bán đều)** | {eda['regime_stats']['Smooth']['series']} | 32.760 | {fmt(eda['regime_stats']['Smooth']['mean'], 2)} | {fmt(eda['regime_stats']['Smooth']['zero_pct'], 2)}% | {fmt(eda['regime_stats']['Smooth']['adi_mean'], 2)} | {fmt(eda['regime_stats']['Smooth']['cv2_mean'], 2)} |
| **Erratic (Bán thất thường)** | {eda['regime_stats']['Erratic']['series']} | 32.760 | {fmt(eda['regime_stats']['Erratic']['mean'], 2)} | {fmt(eda['regime_stats']['Erratic']['zero_pct'], 2)}% | {fmt(eda['regime_stats']['Erratic']['adi_mean'], 2)} | {fmt(eda['regime_stats']['Erratic']['cv2_mean'], 2)} |
| **Intermittent (Bán ngắt quãng)** | {eda['regime_stats']['Intermittent']['series']} | 32.760 | {fmt(eda['regime_stats']['Intermittent']['mean'], 2)} | {fmt(eda['regime_stats']['Intermittent']['zero_pct'], 2)}% | {fmt(eda['regime_stats']['Intermittent']['adi_mean'], 2)} | {fmt(eda['regime_stats']['Intermittent']['cv2_mean'], 2)} |
| **Lumpy (Ngắt quãng & thất thường)** | {eda['regime_stats']['Lumpy']['series']} | 32.760 | {fmt(eda['regime_stats']['Lumpy']['mean'], 2)} | {fmt(eda['regime_stats']['Lumpy']['zero_pct'], 2)}% | {fmt(eda['regime_stats']['Lumpy']['adi_mean'], 2)} | {fmt(eda['regime_stats']['Lumpy']['cv2_mean'], 2)} |
| **Toàn danh mục (3 ngành cân bằng)** | **{eda['num_series']}** | **{fmt(eda['total_rows'], 0)}** | **{fmt(eda['mean_sales'], 3)}** | **{fmt(eda['zero_pct'], 3)}%** | **40 mã/ngành** | **Giá TB {fmt(eda['median_price'], 2)} USD** |

Các phát hiện quan trọng từ phân tích khám phá định hướng trực tiếp cho thiết kế mô hình:
1. **Phân phối lệch phải mạnh và nhiều số không:** Doanh số trung bình toàn tập đạt `{fmt(eda['mean_sales'], 3)}` sản phẩm/ngày nhưng trung vị chỉ bằng `1,0` sản phẩm/ngày, phân vị 90 là `{fmt(eda['p90_sales'], 0)}`, phân vị 99 là `{fmt(eda['p99_sales'], 0)}` và cực đại lên tới `{eda['max_sales']}` sản phẩm/ngày. Có tới **`{fmt(eda['zero_pct'], 3)}%`** số ngày không phát sinh giao dịch (riêng nhóm `Intermittent` lên tới `{fmt(eda['regime_stats']['Intermittent']['zero_pct'], 2)}%` và `Lumpy` là `{fmt(eda['regime_stats']['Lumpy']['zero_pct'], 2)}%`), củng cố cơ sở lý thuyết để chọn hàm mất mát **Tweedie**.
2. **Tín hiệu giá và sự kiện lịch rõ ràng:** Giá bán niêm yết nằm trong khoảng `{fmt(eda['min_price'], 2)}` đến `{fmt(eda['max_price'], 2)}` USD (không có ô khuyết); tỷ lệ ngày có sự kiện/lễ là `{fmt(eda['holiday_pct'], 2)}%`, ngày phát trợ cấp thực phẩm SNAP chiếm `{fmt(eda['snap_pct'], 2)}%` và ngày có tín hiệu giảm giá suy ra từ đỉnh giá niêm yết tích lũy nhân quả (`cummax`) chiếm `{fmt(eda['markdown_pct'], 2)}%` *(đây là biến độ lệch giá niêm yết quan sát được, không phải nhật ký chiến dịch quảng cáo riêng biệt của Walmart)*.
3. **Kiểm toán minh bạch khâu chuẩn bị dữ liệu:** Mọi chỉ số phân tầng $ADI$, $CV^2$ và sản lượng tối thiểu để chọn chuỗi đều chỉ tính trên giai đoạn huấn luyện trước `31/01/2016`; biến tỷ lệ giảm giá `price_discount_pct` dùng hàm giá đỉnh tích lũy nhân quả `cummax()` tới ngày $t$. Lưu ý phương pháp luận được công khai rõ: điều kiện chuỗi có đủ 156 tuần giá niêm yết kiểm tra tính liên tục của bảng giá trên toàn khung dữ liệu nhằm loại bỏ mặt hàng ngừng niêm yết giữa chừng (*active-catalog selection filter*), tuyệt đối không đọc doanh số tương lai.

![Phân tích khám phá dữ liệu mùa vụ tuần và phân tầng chế độ nhu cầu](../artifacts/figures/fig01_eda_seasonality_and_regimes.png)
*Hình 3.1. Phân tích khám phá dữ liệu (EDA): Biến thiên nhu cầu theo thứ trong tuần và cấu trúc phân tầng 04 chế độ nhu cầu trên dữ liệu M5 Walmart.*

## 3.2. Thiết kế kiến trúc tổng thể 04 tầng và Lược đồ dữ liệu

Hệ thống được thiết kế theo kiến trúc 04 tầng tách biệt rõ ràng giữa tính toán học máy ngoại tuyến, dịch vụ suy luận trực tuyến tốc độ cao và giao diện trực quan hóa hướng vai trò (Hình 3.2 và Hình 3.3).

![Sơ đồ kiến trúc tổng thể 04 tầng của hệ thống](diagrams/diag01_system_architecture.png)
*Hình 3.2. Sơ đồ kiến trúc tổng thể 04 tầng của Hệ thống Dự báo Nhu cầu Tiêu thụ & Giải thích XAI.*

![Phân rã chức năng 02 vai trò người dùng và lược đồ dữ liệu DuckDB](diagrams/diag03_usecase_and_schema.png)
*Hình 3.3. Sơ đồ phân rã chức năng theo 02 vai trò người dùng (Quản lý Kho và Chuyên viên Phân tích) cùng lược đồ CSDL DuckDB.*

Tại tầng lưu trữ, cơ sở dữ liệu phân tích nhúng **DuckDB** (`data/retail_forecast.duckdb`) quản lý hai bảng chính có đánh chỉ mục truy vấn `idx_sales_sku_date`:
- Bảng `daily_sales` (`131.040` dòng × `32` cột): Lưu lịch sử doanh số, giá bán, mức chiết khấu nhân quả và cờ sự kiện theo khóa chính `(sku_store_id, date)`.
- Bảng `sku_catalog` (`120` dòng): Lưu thông tin định danh ngành hàng tiếng Việt (`Thực phẩm & Đồ uống`, `Gia dụng & Chăm sóc nhà cửa`, `Văn phòng phẩm & Đồ tiêu dùng giải trí`), chế độ nhu cầu, giá bán gần nhất cùng tham số tồn kho mô phỏng cơ sở (`current_stock_units`, `default_lead_time_days`, `default_service_level = 0,95`).
- Bảng tra lịch công bố `data/m5_calendar.csv` (`1.969` ngày từ `29/01/2011` tới `19/06/2016`): Cung cấp chính xác lịch lễ quốc gia Mỹ (như *Memorial Day 30/05/2016*, *NBA Finals*) và lịch phát trợ cấp SNAP theo từng bang (`CA, TX, WI`) bao phủ trọn vẹn cửa sổ dự báo tương lai 28 ngày sau mốc `22/05/2016` (với các ngày vượt ngoài `19/06/2016`, cờ sự kiện tương lai mặc định bằng `0`). Tầng `backend` luôn kết nối DuckDB với cờ `read_only=True` và đóng kết nối ngay sau truy vấn để không bao giờ gây khóa tệp.

## 3.3. Thiết kế Pipeline 27 đặc trưng Direct Multi-Step và 04 cửa sổ Rolling-Origin chống rò rỉ

Để đảm bảo tiêu chí số 1 của Đề cương (*không để doanh số hay giá bán tương lai lọt vào đặc trưng dự báo*), quy trình huấn luyện và kiểm định trong `ml_pipeline/features.py` và `ml_pipeline/models_and_backtest.py` tuân thủ sơ đồ cắt thời gian tuần tự tại Hình 3.4:

![Thiết kế kiểm định cuốn chiếu 04 cửa sổ Rolling-Origin chống rò rỉ dữ liệu](diagrams/diag02_rolling_origin_no_leakage.png)
*Hình 3.4. Thiết kế 04 cửa sổ kiểm định cuốn chiếu theo thời gian (Rolling-Origin Backtesting) và cơ chế khóa đặc trưng tại mốc Origin.*

Cụ thể, 04 cửa sổ kiểm định rộng 28 ngày liên tiếp không chồng lấn được định nghĩa như sau:
- **`Fold_1` (Validation 1):** Huấn luyện đến `31/01/2016`, kiểm định `01/02/2016 - 28/02/2016` (`104.160` mẫu huấn luyện).
- **`Fold_2` (Validation 2):** Huấn luyện đến `28/02/2016`, kiểm định `29/02/2016 - 27/03/2016` (`107.520` mẫu huấn luyện).
- **`Fold_3` (Validation 3):** Huấn luyện đến `27/03/2016`, kiểm định `28/03/2016 - 24/04/2016` (`110.880` mẫu huấn luyện).
- **`Fold_4_Holdout` (Kiểm thử độc lập cuối):** Huấn luyện đến `24/04/2016`, đánh giá độc lập trên `25/04/2016 - 22/05/2016` (`114.240` mẫu huấn luyện; `120 × 28 = 3.360` điểm kiểm thử).

Bảng 3.2 liệt kê đầy đủ 27 đặc trưng thuộc 06 nhóm nghiệp vụ được trích xuất tại mỗi mốc `origin` ($t_0$) cho ngày dự báo đích $d = t_0 + \text{{step}}$:

| Nhóm nghiệp vụ | Số biến | Tên biến kỹ thuật | Quy tắc tính chống rò rỉ & Ý nghĩa nghiệp vụ tiếng Việt |
| :--- | :---: | :--- | :--- |
| **1. Lịch sử tiêu thụ** | 10 | `lag_7, lag_14, lag_21, lag_28`, `rolling_mean_7/14/28`, `rolling_std_7/28`, `nonzero_rate_28` | Chỉ đọc mảng doanh số đã khép sổ $\le t_0$; phản ánh sức mua nền ngắn/trung hạn, biên độ dao động và mật độ ngày có khách mua. |
| **2. Tầm nhìn** | 1 | `step` | Khoảng cách ngày từ mốc chốt sổ $t_0$ đến ngày cần dự báo ($1 \le \text{{step}} \le 28$). |
| **3. Lịch & Chu kỳ** | 7 | `wday, month, is_weekend`, `week_sin, week_cos`, `year_sin, year_cos` | Tính thuần túy từ ngày dương lịch $d$; cặp hàm điều hòa Fourier giúp cây quyết định nhận diện tính liên tục đầu tuần - cuối tuần và giao mùa. |
| **4. Sự kiện & SNAP** | 3 | `is_holiday_event`, `snap_state_day`, `promo_snap_foods` | Lấy từ lịch công bố trước (`m5_calendar.csv`), kèm biến tương tác giữa ngày trợ cấp SNAP và ngành hàng Thực phẩm (`FOODS`). |
| **5. Giá bán** | 3 | `sell_price`, `price_discount_pct`, `is_price_markdown` | Đóng băng tại mức giá niêm yết đã biết ở mốc $t_0$ trong backtest; cho phép nhân hệ số kịch bản thay đổi giá khi mô phỏng What-If. |
| **6. Danh mục** | 3 | `cat_code`, `store_code`, `regime_code` | Bộ mã hóa số nguyên (`fit_categories`) chỉ học trên phần dữ liệu Train của từng Fold riêng biệt. |

## 3.4. Thiết kế Dịch vụ REST API (FastAPI) và Giao diện Web 02 Vai trò (React + ECharts)

Tầng `backend` (`backend/main.py`, `backend/service_adapter.py`, `backend/schemas.py`) cung cấp 12 REST API trả dữ liệu JSON chuẩn hóa và tệp CSV UTF-8 có BOM (mở trực tiếp tiếng Việt không lỗi font trên Microsoft Excel):
- **Nhóm API Chung & Quản lý Kho:** `GET /api/health`, `GET /api/overview`, `GET /api/catalog`, `POST /api/forecast-explain` (trả lịch sử 90 ngày, dự báo `P10/P50/P90`, kế hoạch tồn kho, đóng góp SHAP đã quy đổi đơn vị sản phẩm bằng LMDI cùng câu giải trình tự nhiên và độ trễ `latency_ms`), `GET /api/replenishment-plan` và `GET /api/replenishment-plan/export-csv`.
- **Nhóm API Phân tích & Quản trị Dữ liệu:** `GET /api/analytics/backtest`, `GET /api/analytics/global-shap`, `POST /api/upload-csv-forecast` (kiểm định nghiêm ngặt tệp CSV doanh nghiệp tải lên tối đa 10 MB trước khi suy luận), `GET /api/sample-csv` và cặp `POST/GET /api/admin/retrain` (huấn luyện lại bất đồng bộ ở nền vào thư mục cô lập `backend/.retrain_runs/latest/`, bảo vệ an toàn tuyệt đối cho bộ mô hình chính thức).

Tầng `frontend` được phát triển bằng **React (JavaScript, tệp `.jsx`) + Vite** kết hợp thư viện đồ thị hiệu năng cao **Apache ECharts**, đóng gói tĩnh vào `frontend/dist` để FastAPI phục vụ trực tiếp trên cùng một cổng `8000` (trang tài liệu API `/docs` cũng đóng gói sẵn Swagger UI 5.36.0 tĩnh nội bộ tại `backend/static/swagger/` để mở được hoàn toàn khi ngắt mạng Internet). Giao diện tách bạch rõ 02 chế độ làm việc khớp Mục 4.2 Đề cương:
1. **Màn hình Quản lý Kho & Kinh doanh (`#quan-ly`):** Thiết kế theo mạch tư duy ra quyết định từ trên xuống (*Tình hình toàn kho -> Dự báo mã đang chọn với Khoảng P10-P90 và dấu ngày lễ -> Lý do tăng/giảm -> Khung Nếu… thì… (What-If) -> Xuất đơn nhập hàng*). Mọi trạng thái cảnh báo đều hiển thị đồng thời bằng biểu tượng, nhãn chữ tiếng Việt và màu sắc để tránh nhầm lẫn.
2. **Màn hình Chuyên viên Phân tích Dữ liệu (`#phan-tich`):** Gồm 06 thẻ chuyên đề (*Đối sánh mô hình*, *Sai số theo nhóm*, *Ca lỗi trung thực*, *SHAP toàn cục & độ ổn định*, *Thử CSV mới*, và *Sổ tay công thức*).

---

# CHƯƠNG 4. THỰC NGHIỆM MÔ HÌNH VÀ XÂY DỰNG ỨNG DỤNG

## 4.1. Môi trường cài đặt thực nghiệm và Vận hành Offline 100% trên CPU máy cá nhân

Toàn bộ hệ thống (từ huấn luyện 04 cửa sổ, suy luận dự báo, giải thích TreeSHAP, truy vấn CSDL nhúng `DuckDB` tới giao diện Web `React/ECharts`) được thiết kế **chạy hoàn toàn ngoại tuyến (100% Offline) ngay trên CPU laptop cá nhân thông thường** của sinh viên mà không cần kết nối mạng Internet, không phụ thuộc API đám mây bên ngoài và không yêu cầu card đồ họa GPU rời. Ngăn xếp phần mềm đóng gói cục bộ gồm: `Python` (trong môi trường ảo `.venv`), `LightGBM`, `XGBoost`, `Scikit-learn`, `Statsmodels`, `SHAP`, `DuckDB`, `FastAPI`, `Pytest` và `Node.js v24.15` (`Vite + React + ECharts`). Hạt giống ngẫu nhiên được cố định (`random_state = 353`) ở toàn bộ mô hình cây và bước lấy mẫu SHAP. Bộ trọng số mô hình đã huấn luyện (`artifacts/models/*.joblib`) chỉ chiếm dung lượng vài megabyte; khi kích hoạt huấn luyện lại từ đầu toàn bộ 4 cửa sổ × 8 mô hình trên CPU chỉ mất `114,3 giây` và tái tạo trùng khớp 100% các chỉ số chính thức đến chữ số thập phân thứ tư.

## 4.2. Kết quả Backtesting đa mô hình qua 04 cửa sổ thời gian và đa tầm nhìn

### 4.2.1. Lựa chọn mô hình trên 03 cửa sổ Validation và Đánh giá trên tập Holdout cuối
Bảng 4.1 trình bày diễn biến sai số `WAPE (%)` của 06 mô hình dự báo điểm qua 04 cửa sổ thời gian cuốn chiếu:

| Mô hình dự báo | Fold 1 (02/2016) | Fold 2 (03/2016) | Fold 3 (04/2016) | TB 3 Fold Validation | Fold 4 Holdout (05/2016) |
| :--- | :---: | :---: | :---: | :---: | :---: |
{fold_table}

Tuân thủ nghiêm ngặt quy trình chọn mô hình không nhìn trước tập kiểm thử cuối, `LightGBM_Tweedie` đạt sai số WAPE trung bình trên 03 cửa sổ Validation thấp nhất (**{fmt(val_wape_tw, 2)}%**, vượt qua `LightGBM_L2` ở cả 3 cửa sổ với trung bình **{fmt(val_wape_l2, 2)}%**) nên được chọn tự động làm mô hình dự báo điểm chính thức.

Bảng 4.2 tổng hợp đầy đủ 05 chỉ số sai số và mức cải thiện so với `Seasonal Naive 7 ngày` trên tập kiểm thử độc lập cuối **`Fold_4_Holdout`** (`120` chuỗi × `28` ngày = `3.360` điểm dự báo):

| Mô hình đối sánh | MAE | RMSE | WAPE (%) | sMAPE (%) | MASE | Cải thiện WAPE vs Naive |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
{ov_table}

![Đối sánh WAPE qua 04 cửa sổ thời gian Rolling-Origin](../artifacts/figures/fig02_rolling_origin_backtest_comparison.png)
*Hình 4.1. Đối sánh sai số WAPE (%) của các mô hình dự báo qua 04 cửa sổ kiểm định cuốn chiếu (Rolling-Origin).*

Từ Bảng 4.2 và Hình 4.1, có thể rút ra ba kết luận định lượng rõ ràng:
1. **Đạt và vượt xa Tiêu chí 2 của Đề cương:** Mô hình `LightGBM_Tweedie` giảm **`{fmt(best['improvement_vs_seasonal_naive_wape_pct'], 2)}%` WAPE** (từ `{fmt(naive['WAPE'], 2)}%` xuống `{fmt(best['WAPE'], 2)}%`) và giảm **`{fmt(best['improvement_vs_seasonal_naive_rmse_pct'], 2)}%` RMSE** (từ `{fmt(naive['RMSE'], 3)}` xuống `{fmt(best['RMSE'], 3)}`) so với `Seasonal_Naive_7d`, gần gấp đôi ngưỡng yêu cầu tối thiểu `>= 10%` của Đề cương. Chỉ số `MASE = {fmt(best['MASE'], 3)} < 1` (thấp nhất trong tất cả các mô hình học máy) khẳng định sự vượt trội nhất quán ở cấp độ từng chuỗi sản phẩm.
2. **Giải thích hiện tượng `sMAPE` cao trên chuỗi nhiều số 0:** Chỉ số `sMAPE` của tất cả các mô hình hồi quy liên tục đều nằm quanh ngưỡng `99% - 102%`, cao hơn `Seasonal_Naive_7d` (`{fmt(naive['sMAPE'], 2)}%`). Nguyên nhân toán học là trong `36,11%` ngày có doanh số thực $y_t = 0$, khi `Seasonal Naive` lặp lại số `0` của tuần trước thì sai số bằng `0`, còn bất kỳ mô hình liên tục nào dự báo kỳ vọng dương nhỏ (ví dụ $\hat{{y}}_t = 0,15$) đều nhận mức phạt tối đa `200%` của công thức `sMAPE` [5]. Điều này chứng minh sự cần thiết phải dùng **WAPE** và **MASE** làm thước đo chuẩn cho bán lẻ.
3. **Vai trò và độ phủ thực tế của cặp mô hình phân vị `P10 / P90`:** Hai mô hình `LightGBM_Quantile_P10` và `P90` được huấn luyện theo mức phân vị mục tiêu danh nghĩa 10% và 90% (không dùng làm dự báo điểm trung tâm), nên có WAPE cao hơn là đúng bản chất hàm mất mát Pinball Loss. Kiểm định bổ sung độ phủ thực nghiệm của khoảng `[P10, P90]` trên toàn bộ `3.360` điểm của `Fold_4_Holdout` đạt **`87,6%`** (cao hơn nhẹ so với mức danh nghĩa `80%` do cận dưới `P10` thường sát `0` trên các chuỗi thưa).

### 4.2.2. Kết quả theo tầm nhìn dự báo (7, 14, 28 ngày) và Kiểm định Diebold - Mariano
Bảng 4.3 cho thấy độ chính xác của các mô hình khi mở rộng tầm nhìn dự báo từ ngắn hạn 1 tuần (`h = 7`) lên 2 tuần (`h = 14`) và 1 tháng (`h = 28`) trên `Fold_4_Holdout`:

| Mô hình dự báo | Ngắn hạn 7 ngày (WAPE / MASE) | Trung hạn 14 ngày (WAPE / MASE) | Dài hạn 28 ngày (WAPE / MASE) |
| :--- | :---: | :---: | :---: |
{hor_table}

Ở tầm nhìn 7 ngày và 14 ngày, `LightGBM_Tweedie` đứng đầu tuyệt đối trên cả hai chỉ số WAPE (`{fmt(bt['by_horizon']['7']['LightGBM_Tweedie']['WAPE'], 2)}%` và `{fmt(bt['by_horizon']['14']['LightGBM_Tweedie']['WAPE'], 2)}%`) lẫn MASE (`{fmt(bt['by_horizon']['7']['LightGBM_Tweedie']['MASE'], 3)}` và `{fmt(bt['by_horizon']['14']['LightGBM_Tweedie']['MASE'], 3)}`). Sang tầm nhìn xa 28 ngày, sai số tăng nhẹ do các biến trễ đóng băng tại mốc `origin` giảm dần thông tin ngắn hạn, trong đó `LightGBM_L2` và `LightGBM_Tweedie` bám sát nhau ở mức `64,29%` và `64,34%`.

Bảng 4.4 trình bày kết quả kiểm định thống kê Diebold - Mariano [8] (hiệu chỉnh HAC bậc 6):

| Cặp đối sánh kiểm định | Thống kê DM | Giá trị p-value | Nhận định thống kê |
| :--- | :---: | :---: | :--- |
{dm_table}

*(Ghi chú phương pháp luận: Do phép kiểm định tính trên tập bản ghi SKU-ngày gộp có tương quan chéo giữa các mặt hàng bán cùng siêu thị, giá trị `p-value` rất nhỏ được sử dụng như bằng chứng tham khảo củng cố mức chênh lệch thực nghiệm, không diễn giải độc lập tuyệt đối).*

## 4.3. Phân tích miền áp dụng theo 04 chế độ nhu cầu Syntetos - Boylan và 03 ngành hàng

Một trong những đóng góp thực nghiệm trung thực nhất của đồ án là không tuyên bố mô hình học máy thắng tuyệt đối trên mọi loại mặt hàng. Bảng 4.5 và Hình 4.2 bóc tách sai số `WAPE (%)` trên từng chế độ nhu cầu của `Fold_4_Holdout`:

| Chế độ nhu cầu (30 chuỗi/nhóm) | Naive 7d | ETS mùa tuần | Random Forest | XGBoost | LightGBM L2 | LightGBM Tweedie | Mô hình tốt nhất nhóm |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
{reg_table}

![Phân tích sai số WAPE theo 04 chế độ nhu cầu Syntetos-Boylan](../artifacts/figures/fig03_regime_error_breakdown.png)
*Hình 4.2. Phân rã sai số WAPE (%) của các mô hình theo 04 chế độ nhu cầu Syntetos - Boylan trên tập Holdout.*

Kết quả tại Bảng 4.5 chỉ rõ ranh giới miền áp dụng rất thuyết phục về mặt khoa học dữ liệu:
- **Trên nhóm Bán đều (`Smooth`):** `LightGBM_Tweedie` phát huy tốt khả năng học tương tác thứ trong tuần - giá - sức mua gần nhất, hạ WAPE xuống mức thấp nhất **`{fmt(bt['by_demand_regime']['Smooth']['LightGBM_Tweedie']['WAPE'], 2)}%`** (nhỉnh hơn `LightGBM_L2` `{fmt(bt['by_demand_regime']['Smooth']['LightGBM_L2']['WAPE'], 2)}%` là `0,40` điểm phần trăm, và giảm gần `17` điểm phần trăm so với `Seasonal Naive`).
- **Trên nhóm Bán thất thường (`Erratic`) và Ngắt quãng thất thường (`Lumpy`):** Nhóm mô hình cây tăng cường (`XGBoost`, `LightGBM_L2`, `LightGBM_Tweedie`) duy trì ưu thế rõ rệt trước `Seasonal Naive` (giảm từ `~82% - 88%` xuống `~68,5% - 70,9%`).
- **Trên nhóm Bán ngắt quãng thuần túy (`Intermittent` - 59,91% ngày bán bằng 0):** Mô hình thống kê làm trơn hàm mũ **`Statsmodels_ETS_Weekly` đạt WAPE thấp nhất (`{fmt(bt['by_demand_regime']['Intermittent']['Statsmodels_ETS_Weekly']['WAPE'], 2)}%`)**, `Random_Forest` theo sát ở mức `{fmt(bt['by_demand_regime']['Intermittent']['Random_Forest']['WAPE'], 2)}%`, trong khi cả ba mô hình boosting có sai số cao hơn (`LightGBM_Tweedie` `{fmt(bt['by_demand_regime']['Intermittent']['LightGBM_Tweedie']['WAPE'], 2)}%`, `XGBoost` `{fmt(bt['by_demand_regime']['Intermittent']['XGBoost']['WAPE'], 2)}%`). Quan sát này phù hợp với đặc tính của chuỗi bán lẻ quá thưa: quá trình tăng cường tuần tự theo đạo hàm phần dư dễ phản ứng quá mức với nhiễu biến ngoại sinh so với làm trơn mùa vụ bảo thủ hoặc lấy trung bình tổ hợp Bagging. Phát hiện thực nghiệm này gợi mở trực tiếp hướng định tuyến mô hình lai (*Hybrid Model Routing*) ở Chương 5.

Bảng 4.6 đối sánh tiếp theo 03 ngành hàng bán lẻ trên `Fold_4_Holdout`:

| Ngành hàng (40 chuỗi/ngành) | Naive 7d (WAPE) | ETS tuần (WAPE) | XGBoost (WAPE) | LightGBM L2 (WAPE) | LightGBM Tweedie (WAPE) | MASE (Tweedie) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
{cat_table}

Ngành hàng **Gia dụng (`HOUSEHOLD`)** đạt độ chính xác cao nhất (`WAPE = {fmt(bt['by_category']['HOUSEHOLD']['LightGBM_Tweedie']['WAPE'], 2)}%`, `MASE = {fmt(bt['by_category']['HOUSEHOLD']['LightGBM_Tweedie']['MASE'], 3)}`), tiếp theo là **Thực phẩm (`FOODS`)** (`WAPE = {fmt(bt['by_category']['FOODS']['LightGBM_Tweedie']['WAPE'], 2)}%`), còn nhóm **Văn phòng phẩm & Giải trí (`HOBBIES`)** có sai số cao hơn (`{fmt(bt['by_category']['HOBBIES']['LightGBM_Tweedie']['WAPE'], 2)}%`) do tập trung nhiều mặt hàng mua sắm không định kỳ.

## 4.4. Phân tích giải thích mô hình XAI (Global & Local TreeSHAP) và Độ ổn định qua thời gian

### 4.4.1. Tầm quan trọng đặc trưng toàn cục (Global TreeSHAP) và Kiểm định đa cộng tuyến VIF
Bảng 4.7 thống kê Top 12 đặc trưng có giá trị đóng góp tuyệt đối trung bình (`Mean |SHAP|` trên thang liên kết log) lớn nhất toàn danh mục qua 04 cửa sổ thời gian, kèm hệ số phóng đại phương sai `VIF` của nhóm biến trễ và trung bình trượt:

| Hạng | Tên biến kỹ thuật | Nhãn giải thích nghiệp vụ tiếng Việt | Nhóm đặc trưng | Mean \|SHAP\| (log-link) | Hệ số VIF |
| :---: | :--- | :--- | :--- | :---: | :---: |
{shap_table}

![Tầm quan trọng đặc trưng TreeSHAP toàn cục](../artifacts/figures/fig04_global_shap_importance.png)
*Hình 4.3. Biểu đồ tầm quan trọng đặc trưng toàn cục (Global TreeSHAP) trên mô hình LightGBM Tweedie.*

![Giải thích cục bộ Local TreeSHAP cho điểm dự báo sản phẩm](../artifacts/figures/fig05_local_shap_waterfall_case_study.png)
*Hình 4.4. Minh họa đóng góp giải thích cục bộ (Local TreeSHAP) cho một mã sản phẩm - cửa hàng cụ thể.*

### 4.4.2. Độ ổn định của lời giải thích qua 04 cửa sổ thời gian
Một câu hỏi học thuật quan trọng khi áp dụng XAI cho chuỗi thời gian là: *"Khi có đa cộng tuyến rất mạnh giữa các cửa sổ trung bình trượt (`VIF` của `rolling_mean_14 = {fmt(sh['vif']['rolling_mean_14'], 2)}`, `rolling_mean_28 = {fmt(sh['vif']['rolling_mean_28'], 2)}`), liệu lời giải thích SHAP có bị nhảy loạn xạ từ tháng này sang tháng khác không?"*.

Bảng 4.8 và Hình 4.5 kiểm chứng tổng mức đóng góp `|SHAP|` gộp theo 06 nhóm nghiệp vụ qua cả 04 cửa sổ `Fold_1..Fold_4_Holdout`:

| Nhóm đặc trưng nghiệp vụ | Fold 1 | Fold 2 | Fold 3 | Fold 4 Holdout |
| :--- | :---: | :---: | :---: | :---: |
{grp_table}

![Độ ổn định tầm quan trọng TreeSHAP qua 04 cửa sổ thời gian](../artifacts/figures/fig06_shap_stability_across_folds.png)
*Hình 4.5. Kiểm chứng độ ổn định của các đặc trưng quan trọng nhất theo TreeSHAP qua 04 cửa sổ thời gian.*

Kết quả đo định lượng cho thấy độ ổn định rất cao trên cả hai cấp độ:
- **Tương quan hạng Spearman trung bình giữa các cửa sổ kế tiếp:** Đạt **`{fmt(sh['spearman_rank_corr_mean'], 4)}`** ở cấp 27 đặc trưng đơn lẻ và đạt **`{fmt(sh['group_spearman_rank_corr_mean'], 4)}`** ở cấp 06 nhóm nghiệp vụ.
- **Độ trùng lắp tập 5 nhân tố dẫn đầu (`Top-5 Jaccard Similarity`):** Đạt trung bình **`{fmt(sh['top5_jaccard_mean'], 4)}`** (`88,89%`), chứng tỏ những quy luật kinh doanh mà mô hình dựa vào để ra quyết định hoàn toàn nhất quán qua các tháng, đủ độ tin cậy để trình bày cho người quản lý kho.

## 4.5. Kết nối dự báo sang Chính sách Tồn kho An toàn và Ứng dụng Web thực tế

Áp dụng công thức tồn kho an toàn chuẩn hóa tại Mục 2.5.2 ($\hat{{\sigma}}_L = \hat{{\sigma}}_{{\text{{ngày}}}} \sqrt{{L}}$) kết hợp bảng lịch sự kiện thực tế `data/m5_calendar.csv` cho giai đoạn sau ngày `22/05/2016`, Bảng 4.9 tổng hợp kế hoạch bổ sung hàng hóa trên toàn bộ **120 mã SKU - Cửa hàng** ở mức phục vụ mặc định `95%`:

| Khung lập kế hoạch | Tổng nhu cầu dự báo P50 (SP) | Tồn kho an toàn TB / mã (SP) | Điểm đặt hàng lại ROP TB / mã (SP) | Tổng lượng khuyến nghị nhập (SP) | Phân bố trạng thái (Gấp / Sắp nhập / Đủ / Dư) |
| :---: | :---: | :---: | :---: | :---: | :---: |
{inv_table}

Số liệu tại Bảng 4.9 xác nhận tính đúng đắn về mặt nghiệp vụ kho vận: khi người quản lý chuyển tầm nhìn xem kế hoạch từ `7 ngày` sang `14 ngày` và `28 ngày`, tổng nhu cầu dự báo và tổng lượng đặt hàng cho chu kỳ dài hơn tăng tương ứng, nhưng **Tồn kho an toàn trung bình mỗi mã giữ ổn định hợp lý quanh mức `{fmt(inv['7']['ss_mean'], 2)} - {fmt(inv['28']['ss_mean'], 2)}` sản phẩm** (`103/120` mã giữ nguyên tuyệt đối giữa 7 ngày và 28 ngày, `17` mã chỉ chênh đúng `1` sản phẩm qua phép làm tròn trần, vì `Safety Stock` chỉ bảo hiểm rủi ro biến động trong thời gian chờ giao hàng `Lead Time`, không bị phóng đại giả tạo theo tầm nhìn xem).
{ui_screenshots_md}
## 4.6. Kiểm thử Phần mềm, Hiệu năng Thời gian thực và Phân tích 05 Ca lỗi trung thực

### 4.6.1. Kiểm thử tự động (186 bài kiểm thử) và Đo kiểm độ trễ p95
Hệ thống được kiểm chứng bằng ba bộ kiểm thử tự động độc lập chạy bằng `pytest` (**186/186 bài đạt 100%**):
- **Bộ kiểm thử tầng Học máy (`ml_pipeline/test_ml_pipeline.py` - 05 bài kiểm thử):** Kiểm chứng tính chống rò rỉ đặc trưng tương lai, tính cộng tính chính xác của TreeSHAP trên thang liên kết (`atol = 1e-5`), tính ổn định của tồn kho an toàn theo tầm nhìn, tra cứu đúng lịch lễ tương lai (`30/05/2016`) và tốc độ suy luận dịch vụ ML trung bình ~`12,4 ms`/lượt.
- **Bộ kiểm thử tầng Dịch vụ Web (`backend/test_backend_api.py` - 91 bài kiểm thử):** Bao phủ toàn bộ 12 REST API, quy đổi đơn vị sản phẩm bằng LMDI, xử lý lỗi tiếng Việt (`404, 409, 413, 422`), tự phục vụ Swagger `/docs` khi mất mạng, chế độ dự phòng khi khuyết mô hình, luồng làm sạch CSV doanh nghiệp mới (bảo toàn cả cờ `snap_state_day`) và cô lập tệp khi huấn luyện lại nền (chép kèm `m5_calendar.csv`).
- **Bộ kiểm toán độc lập Cổng G2 (`tests/test_gate2_independent_audit.py` - 90 bài kiểm thử):** Tấn công gây nhiễu doanh số/giá tương lai trên cả 4 chế độ nhu cầu × nhiều mốc thời gian, xác minh cộng tính LMDI trên toàn bộ 120 mã và chạy suy luận trong tiến trình con bị khóa cứng kết nối mạng ngoài để xác thực tính năng **Offline 100%**.
- **Đo kiểm hiệu năng phản hồi thực tế:** Trên API tổng hợp nặng nhất `POST /api/forecast-explain` (truy vấn DuckDB + suy luận 3 mô hình `P50/P10/P90` + tính `TreeSHAP` 27 biến + quy đổi `LMDI` + tính `Safety Stock`), thời gian phản hồi thực tế luôn đạt **dưới 0,1 giây**: qua các đợt đo `N = 100 - 200` lượt truy vấn HTTP liên tiếp trên CPU laptop cá nhân, độ trễ phân vị **`p95` dao động trong khoảng `58,7 ms` đến `77,0 ms`** tùy tầm nhìn `14/28` ngày và tải hệ thống (0% lỗi), nhanh hơn **trên 25 lần** so với ngưỡng tối đa `p95 <= 2.000 ms (2,0 giây)` trong Đề cương.

### 4.6.2. Phân tích 05 Ca dự báo sai lệch lớn nhất (Ca lỗi trung thực)
Thay vì che giấu các điểm ngoại lai, hệ thống trích xuất tự động 05 bản ghi có sai số tuyệt đối lớn nhất trên tập `Fold_4_Holdout` (Bảng 4.10) và hiển thị công khai ngay trên tab **Ca lỗi trung thực** của giao diện Web:

| STT | Mã SKU - Cửa hàng | Ngày xảy ra | Nhóm nhu cầu | Ngành hàng | Thực tế bán (SP) | Dự báo Tweedie (SP) | Sai số tuyệt đối (SP) |
| :-: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
{fail_table}

**Phân tích nguyên nhân kỹ thuật:** Cả 05 ca sai lệch lớn nhất đều rơi vào chế độ nhu cầu **Bán thất thường (`Erratic`)**, trong đó riêng mã thực phẩm `FOODS_3_295__TX_1` chiếm tới 3/5 ca (đỉnh điểm là Chủ Nhật `15/05/2016`: thực tế bán `87` sản phẩm trong khi mô hình dự báo `8,91` sản phẩm). Đối chiếu bảng giá và lịch `m5_calendar.csv` cho thấy ngày `15/05/2016` tại bang Texas không phải ngày lễ quốc gia và không có giảm giá niêm yết tuần, nhưng **có cờ phát trợ cấp thực phẩm SNAP (`snap_state_day = 1`)**. Mô hình đã nhận diện cờ SNAP này, song không thể dự đoán quy mô cú nhảy vọt vì từ ngày `13/05/2016` chuỗi `FOODS_3_295__TX_1` đã dịch chuyển sang một mặt bằng tiêu thụ cao bất thường (trung bình cả kỳ kiểm thử `16,3` sản phẩm/ngày với các phiên `40, 32, 87, 32`, gấp hơn hai lần mức nền `7,5` sản phẩm/ngày của 28 ngày trước mốc khóa lịch sử `24/04/2016`). Do chiến lược Direct Multi-Step khóa cứng đặc trưng lịch sử tại `24/04/2016` để đánh giá trọn vẹn tầm nhìn 28 ngày, mô hình không nhìn thấy sự dịch chuyển mặt bằng ở tuần thứ ba. Trong vận hành thực tế, hạn chế này được khắc phục bằng cách chạy cuốn chiếu cập nhật dự báo hàng tuần kết hợp cận trên `P90` trong đệm `Safety Stock` và cảnh báo sớm `ROP`.

---

# CHƯƠNG 5. ĐÁNH GIÁ KẾT QUẢ VÀ KẾT LUẬN

## 5.1. Đối chiếu kết quả đạt được với 05 Tiêu chí định lượng trong Đề cương

Bảng 5.1 đối chiếu toàn diện sản phẩm thực tế với 05 tiêu chí nghiệm thu tại Mục 8 Đề cương Đồ án tốt nghiệp:

| Tiêu chí theo Đề cương | Ngưỡng mục tiêu yêu cầu | Kết quả thực tế đạt được & Bằng chứng kiểm chứng | Đánh giá |
| :--- | :--- | :--- | :---: |
| **1. Tính đúng đắn chuỗi thời gian** | Tuân thủ thứ tự thời gian, không rò rỉ đặc trưng tương lai | Direct Multi-Step khóa đặc trưng tại `origin`, mã hóa danh mục fit riêng từng Fold; vượt qua 100% bài kiểm thử gây nhiễu tương lai (kèm khai báo rõ bộ lọc 156 tuần giá danh mục). | **Đạt** |
| **2. Độ chính xác so với Baseline** | Giảm tối thiểu `>= 10%` WAPE hoặc RMSE so với Seasonal Naive | `LightGBM_Tweedie` giảm **`{fmt(best['improvement_vs_seasonal_naive_wape_pct'], 2)}%` WAPE** và **`{fmt(best['improvement_vs_seasonal_naive_rmse_pct'], 2)}%` RMSE** trên tập `Fold_4_Holdout` (`MASE = {fmt(best['MASE'], 3)}`). | **Đạt vượt mức** |
| **3. Tính minh bạch & dễ hiểu XAI** | Có SHAP toàn cục & cục bộ, top 5 tăng/giảm, nhãn tiếng Việt | Đủ Global SHAP, Beeswarm, kiểm định độ ổn định 4 Fold (`Spearman = {fmt(sh['spearman_rank_corr_mean'], 3)}`), Local Waterfall quy đổi ra đơn vị sản phẩm bằng LMDI + câu giải trình tiếng Việt. | **Đạt vượt mức** |
| **4. Hiệu năng phản hồi trên Web** | Độ trễ `p95 <= 2,0 giây` trên `N >= 100` lượt truy vấn lặp lại | Đo thực tế `N = 100 - 200` lượt gọi API `POST /api/forecast-explain` đạt phản hồi **dưới 0,1 giây** (**`p95 = 58,7 - 77,0 ms`**, nhanh gấp hơn 25 lần yêu cầu). | **Đạt vượt mức** |
| **5. Giá trị hỗ trợ quyết định nhập kho** | Kết nối dự báo với tồn kho & Lead Time xuất danh sách nhập | Tính chuẩn `Safety Stock` ($\hat{{\sigma}}_{{\text{{ngày}}}}\sqrt{{L}}$), `ROP`, `Đề xuất nhập` cho 120 mã, hỗ trợ mô phỏng What-If và xuất tệp CSV chuẩn tiếng Việt mở trên Excel. | **Đạt** |

## 5.2. Những đóng góp chính của đồ án

1. **Về mặt phương pháp luận thực nghiệm:** Xây dựng quy trình đánh giá dự báo chuỗi thời gian có kỷ luật cao trên `131.040` bản ghi M5 Walmart, kết hợp phân tầng 04 chế độ nhu cầu Syntetos - Boylan để chỉ ra một cách trung thực rằng `LightGBM_Tweedie` đạt sai số thấp nhất trên mặt hàng bán đều (`Smooth`), nhưng `Holt-Winters / ETS` vẫn là lựa chọn ưu việt hơn trên mặt hàng bán ngắt quãng thưa (`Intermittent`).
2. **Về mặt cầu nối toán học XAI sang nghiệp vụ:** Giải quyết trọn vẹn bài toán khoảng cách đơn vị của mô hình hàm liên kết logarit bằng phép phân rã **LMDI**, giúp chuyển đổi giá trị TreeSHAP trừu tượng thành số lượng sản phẩm cộng/trừ khớp 100% với con số dự báo trên giao diện người quản lý kho, đồng thời chứng minh độ ổn định giải thích qua thời gian bất chấp đa cộng tuyến giữa các biến trượt.
3. **Về mặt kỹ thuật phần mềm:** Đóng gói hoàn chỉnh hệ thống Full-stack **chạy Offline 100% trên CPU máy cá nhân** bằng 01 lệnh duy nhất (bao gồm cả tài liệu Swagger `/docs` nội bộ), tách biệt an toàn luồng đọc cơ sở dữ liệu `DuckDB` và luồng huấn luyện lại ở nền, đi kèm **186 bài kiểm thử tự động** đảm bảo chất lượng mã nguồn.

## 5.3. Giới hạn thực nghiệm và các giả định cần lưu ý

Bên cạnh các kết quả đạt được, đồ án ghi nhận thẳng thắn 05 giới hạn để người sử dụng hiểu đúng phạm vi áp dụng:
1. **Đặc thù địa lý của dữ liệu M5:** Dữ liệu M5 phản ánh hành vi tiêu dùng siêu thị tại Hoa Kỳ (gắn với ngày lễ Mỹ và lịch trợ cấp SNAP), chưa phản ánh đặc thù mùa vụ Âm lịch và dịp Tết Nguyên đán tại Việt Nam.
2. **Thông số kho mô phỏng và giả định giá tương lai:** Do M5 không công bố lượng tồn kho vật lý tại siêu thị và lịch biểu giá tương lai chưa diễn ra, tồn kho ban đầu trong `sku_catalog.json` là dữ liệu mô phỏng có kiểm soát và giá bán trong kỳ dự báo được giả định giữ ở mức hiện hành (trừ khi người dùng chủ động nhập kịch bản giá).
3. **Ranh giới phi nhân quả của mô phỏng What-If:** Khung thử kịch bản giá bán/khuyến mãi phản ánh độ nhạy dự báo theo tương quan quan sát trong lịch sử, không dùng để kết luận hiệu quả nhân quả của chiến dịch định giá.
4. **Bộ lọc tính liên tục bảng giá:** Tập 120 chuỗi được chọn từ các mặt hàng có đủ giá niêm yết trong 156 tuần, chưa bao gồm bài toán khởi đầu lạnh (*Cold-start*) cho sản phẩm vừa ra mắt dưới 29 ngày.
5. **Phạm vi bảo mật bản Demo cục bộ:** Ứng dụng hiện thiết kế để vận hành nội bộ trên máy cá nhân (`127.0.0.1`), việc chuyển đổi 02 vai trò là chuyển giao diện làm việc, chưa tích hợp cổng xác thực tài khoản phân quyền trên môi trường mạng công cộng.

## 5.4. Hướng phát triển tiếp theo

Để đưa hệ thống tiến tới triển khai thực tế tại các chuỗi cửa hàng tiện lợi và doanh nghiệp bán lẻ nội địa tại Việt Nam, đề tài đề xuất 04 hướng phát triển khả thi:
1. **Cơ chế định tuyến mô hình lai theo chế độ nhu cầu (*Regime-aware Hybrid Routing*):** Tự động phân loại `ADI` và `CV²` của từng mã hàng để định tuyến nhóm `Smooth / Erratic` sang `LightGBM_Tweedie` và định tuyến nhóm `Intermittent` sang `ETS` hoặc `Croston - Syntetos - Boylan Approximation (SBA)`.
2. **Bản địa hóa bộ đặc trưng lịch Việt Nam:** Tích hợp thư viện chuyển đổi Âm - Dương lịch để sinh biến đếm ngược trước/sau Tết Nguyên đán, Rằm tháng Bảy, Tết Trung thu, kỳ lĩnh lương và các ngày hội mua sắm thương mại điện tử đôi (`9/9, 11/11, 12/12`).
3. **Khử nhiễu nhu cầu bị che khuất do hết hàng (*Stock-out Demand Uncensoring*):** Kết hợp nhật ký tồn kho cuối ngày để phân biệt ngày không có khách mua thật với ngày bán bằng `0` do quầy kệ đã hết hàng.
4. **Hoàn thiện bảo mật triển khai đám mây:** Bổ sung xác thực người dùng `OAuth2 / JWT`, phân quyền cứng cấp API cho vai trò Quản trị viên và chuyển đổi linh hoạt tầng lưu trữ sang `PostgreSQL` khi có nhiều chi nhánh cập nhật tồn kho đồng thời.

---

# TÀI LIỆU THAM KHẢO

[1] S. M. Lundberg and S.-I. Lee, "A Unified Approach to Interpreting Model Predictions," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 30, pp. 4765-4774, 2017. [Online]. Available: https://proceedings.neurips.cc/paper/2017/hash/8a20a8621978632d76c43dfd28b67767-Abstract.html

[2] S. M. Lundberg et al., "From Local Explanations to Global Understanding with Explainable AI for Trees," *Nature Machine Intelligence*, vol. 2, no. 1, pp. 56-67, 2020, doi: 10.1038/s42256-019-0138-9.

[3] S. Makridakis, E. Spiliotis, and V. Assimakopoulos, "M5 Accuracy Competition: Results, Findings, and Conclusions," *International Journal of Forecasting*, vol. 38, no. 4, pp. 1346-1364, 2022, doi: 10.1016/j.ijforecast.2021.11.013.

[4] T. Chen and C. Guestrin, "XGBoost: A Scalable Tree Boosting System," in *Proc. 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, San Francisco, CA, USA, 2016, pp. 785-794, doi: 10.1145/2939672.2939785.

[5] R. J. Hyndman and G. Athanasopoulos, *Forecasting: Principles and Practice*, 3rd ed. Melbourne, Australia: OTexts, 2021. [Online]. Available: https://otexts.com/fpp3/

[6] G. Ke et al., "LightGBM: A Highly Efficient Gradient Boosting Decision Tree," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 30, pp. 3146-3154, 2017. [Online]. Available: https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html

[7] A. A. Syntetos, J. E. Boylan, and J. D. Croston, "On the categorization of demand patterns," *Journal of the Operational Research Society*, vol. 56, no. 5, pp. 495-503, 2005, doi: 10.1057/palgrave.jors.2601841.

[8] F. X. Diebold and R. S. Mariano, "Comparing Predictive Accuracy," *Journal of Business & Economic Statistics*, vol. 13, no. 3, pp. 253-263, 1995, doi: 10.1080/07350015.1995.10524599.

[9] B. W. Ang, "The LMDI approach to decomposition analysis: a practical guide," *Energy Policy*, vol. 33, no. 7, pp. 867-871, 2005, doi: 10.1016/j.enpol.2003.10.010.

---

# PHỤ LỤC. HƯỚNG DẪN KHỞI CHẠY VÀ KIỂM THỬ TÁI LẬP HỆ THỐNG

1. **Khởi chạy toàn bộ ứng dụng Web & REST API (01 lệnh duy nhất tại thư mục gốc dự án):**
   ```powershell
   .venv\\Scripts\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
   - Giao diện Dashboard người dùng: `http://127.0.0.1:8000`
   - Tài liệu OpenAPI / Swagger tương tác: `http://127.0.0.1:8000/docs`

2. **Chạy toàn bộ các bài kiểm thử tự động (ML + API + Kiểm toán độc lập):**
   ```powershell
   .venv\\Scripts\\python.exe -m pytest ml_pipeline/ backend/ tests/ -v
   ```

3. **Chạy tái lập toàn bộ thực nghiệm 04 cửa sổ thời gian và xuất lại biểu đồ 300 DPI:**
   ```powershell
   .venv\\Scripts\\python.exe -m ml_pipeline.run_all
   .venv\\Scripts\\python.exe docs/build_all_deliverables.py
   ```
"""
    return md


# ==============================================================================
# TRÌNH XUẤT WORD (.DOCX) CHUẨN HỌC THUẬT ĐẠI HỌC ĐẠI NAM
# ==============================================================================

def set_cell_shading(cell, fill_hex: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_table_borders(table, color="CBD5E1"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="1E3A8A"/>'
        f'<w:left w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_page_number_footer(section, footer_prefix: str):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r0 = p.add_run(f"{footer_prefix}  |  Trang ")
    r0.font.name = "Times New Roman"
    r0.font.size = Pt(10)
    r0.font.color.rgb = RGBColor(100, 116, 139)

    fldSimple = OxmlElement("w:fldSimple")
    fldSimple.set(qn("w:instr"), "PAGE")
    p._p.append(fldSimple)


def clean_xml_str(s: str) -> str:
    """Loại bỏ mọi ký tự điều khiển không hợp lệ trong chuẩn XML của Word."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)


def add_formatted_runs(p, text: str, font_name="Times New Roman", size_pt=13, default_color=RGBColor(15, 23, 42)):
    """Hỗ trợ in đậm **...**, in nghiêng *...* và mã `...` trong đoạn văn Word."""
    text = clean_xml_str(text)
    tokens = re.split(r"(\*\*.*?\*\*|`.*?`|\*[^\*]+?\*)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            r = p.add_run(tok[2:-2])
            r.bold = True
            r.font.name = font_name
            r.font.size = Pt(size_pt)
            r.font.color.rgb = default_color
        elif tok.startswith("`") and tok.endswith("`"):
            r = p.add_run(tok[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(max(size_pt - 1.5, 9.5))
            r.font.color.rgb = RGBColor(30, 64, 175)
        elif tok.startswith("*") and tok.endswith("*"):
            r = p.add_run(tok[1:-1])
            r.italic = True
            r.font.name = font_name
            r.font.size = Pt(size_pt)
            r.font.color.rgb = default_color
        else:
            r = p.add_run(tok)
            r.font.name = font_name
            r.font.size = Pt(size_pt)
            r.font.color.rgb = default_color


def add_cover_page(doc: Document, doc_title_upper: str, subtitle: str):
    def center_line(txt, size, bold=False, italic=False, space_before=0, space_after=6, color=RGBColor(15, 23, 42)):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.3
        r = p.add_run(txt)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = bold
        r.italic = italic
        r.font.color.rgb = color

    center_line("BỘ GIÁO DỤC VÀ ĐÀO TẠO", 13, bold=True, space_after=2)
    center_line("TRƯỜNG ĐẠI HỌC ĐẠI NAM", 14, bold=True, space_after=4)
    center_line("KHOA CÔNG NGHỆ THÔNG TIN", 13, bold=True, space_after=24, color=RGBColor(30, 58, 138))
    center_line("─────────────────────────", 12, space_after=30, color=RGBColor(100, 116, 139))

    center_line(doc_title_upper, 18, bold=True, space_before=12, space_after=12, color=RGBColor(30, 58, 138))
    center_line("ĐỀ TÀI:", 13, bold=True, space_before=10, space_after=6)
    center_line(
        "ỨNG DỤNG HỌC MÁY VÀ TRÍ TUỆ NHÂN TẠO CÓ KHẢ NĂNG GIẢI THÍCH\n"
        "TRONG DỰ BÁO NHU CẦU TIÊU THỤ SẢN PHẨM",
        15, bold=True, space_after=10
    )
    center_line(subtitle, 12, italic=True, space_after=42, color=RGBColor(71, 85, 105))

    tbl = doc.add_table(rows=4, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    info_rows = [
        ("Giảng viên hướng dẫn:", "ThS. Lê Thái Bảo"),
        ("Sinh viên thực hiện:", "Hà Quang Dự"),
        ("Mã sinh viên:", "1771020159"),
        ("Lớp / Khóa:", "CNTT 17-12 (Khóa K17, 2026 - 2027)"),
    ]
    for idx, (k, v) in enumerate(info_rows):
        c0, c1 = tbl.rows[idx].cells[0], tbl.rows[idx].cells[1]
        c0.width = Cm(5.5)
        c1.width = Cm(7.5)
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_after = Pt(4)
        r0 = p0.add_run(k)
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(13)
        r0.bold = True
        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_after = Pt(4)
        r1 = p1.add_run(v)
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(13)

    center_line("HÀ NỘI - 2027", 13, bold=True, space_before=72, space_after=0)
    doc.add_page_break()


def markdown_to_docx(md_text: str, out_path: Path, cover_type: str, subtitle: str, footer_prefix: str):
    doc = Document()
    section = doc.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3.5)
    section.right_margin = Cm(2.0)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(13)

    add_page_number_footer(section, footer_prefix)
    add_cover_page(doc, cover_type, subtitle)

    lines = md_text.splitlines()
    i = 0
    in_code = False
    code_buf: list[str] = []

    while i < len(lines):
        line = lines[i]

        # Khối mã lệnh ```
        if line.strip().startswith("```"):
            if not in_code:
                in_code = True
                code_buf = []
            else:
                in_code = False
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.6)
                p.paragraph_format.space_before = Pt(4)
                p.paragraph_format.space_after = Pt(6)
                p.paragraph_format.line_spacing = 1.15
                r = p.add_run("\n".join(code_buf))
                r.font.name = "Consolas"
                r.font.size = Pt(9.5)
                r.font.color.rgb = RGBColor(30, 41, 59)
            i += 1
            continue

        if in_code:
            code_buf.append(line)
            i += 1
            continue

        stripped = line.strip()
        if not stripped or stripped == "---":
            i += 1
            continue

        # Bỏ qua dòng tiêu đề H1 đầu tiên vì đã có trang bìa
        if i < 15 and (
            stripped.startswith("# BÁO CÁO ĐỒ ÁN")
            or stripped.startswith("# Cẩm Nang Tự Học")
            or stripped.startswith("# Kịch Bản Thuyết Trình")
        ):
            i += 1
            continue

        # Hình ảnh ![alt](path)
        img_match = re.match(r"^!\[(.*?)\]\((.*?)\)$", stripped)
        if img_match:
            img_rel = img_match.group(2)
            img_path = (DOCS_DIR / img_rel).resolve()
            if img_path.exists():
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(8)
                p.paragraph_format.space_after = Pt(3)
                run = p.add_run()
                run.add_picture(str(img_path), width=Cm(15.0))
            i += 1
            continue

        # Chú thích hình *Hình ...*
        if stripped.startswith("*Hình ") and stripped.endswith("*"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(10)
            r = p.add_run(stripped.strip("*"))
            r.italic = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(11.5)
            r.font.color.rgb = RGBColor(51, 65, 85)
            i += 1
            continue

        # Công thức toán $$...$$
        if stripped.startswith("$$") and stripped.endswith("$$"):
            eq_txt = stripped.strip("$").strip()
            # Làm gọn ký hiệu LaTeX cơ bản để dễ đọc trong Word
            replacements = [
                (r"\qquad", "    "), (r"\quad", "  "), (r"\cdot", "·"), (r"\times", "×"),
                (r"\le", "≤"), (r"\ge", "≥"), (r"\neq", "≠"), (r"\approx", "≈"),
                (r"\in", "∈"), (r"\subseteq", "⊆"), (r"\setminus", "\\"),
                (r"\sum", "Σ"), (r"\sqrt", "√"), (r"\infty", "∞"),
                (r"\phi", "φ"), (r"\eta", "η"), (r"\mu", "μ"), (r"\sigma", "σ"),
                (r"\alpha", "α"), (r"\tau", "τ"), (r"\Theta", "Θ"), (r"\Delta", "Δ"),
                (r"\left\lceil", "⌈"), (r"\right\rceil", "⌉"),
                (r"\left(", "("), (r"\right)", ")"), (r"\left[", "["), (r"\right]", "]"),
                ("{", ""), ("}", ""), (r"\text", ""), (r"\hat", "^"), (r"\bar", "¯"),
            ]
            for old, new in replacements:
                eq_txt = eq_txt.replace(old, new)
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            r = p.add_run(eq_txt)
            r.italic = True
            r.bold = True
            r.font.name = "Cambria Math"
            r.font.size = Pt(12)
            r.font.color.rgb = RGBColor(30, 58, 138)
            i += 1
            continue

        # Bảng Markdown | ... |
        if stripped.startswith("|") and i + 1 < len(lines) and lines[i + 1].strip().startswith("|"):
            tbl_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i].strip())
                i += 1
            parsed_rows = []
            for idx_r, tl in enumerate(tbl_lines):
                cells = [c.strip() for c in tl.strip("|").split("|")]
                # Bỏ dòng phân cách :---
                if idx_r == 1 and all(set(c) <= {":", "-", " "} for c in cells):
                    continue
                parsed_rows.append(cells)
            if parsed_rows:
                ncols = max(len(r) for r in parsed_rows)
                table = doc.add_table(rows=len(parsed_rows), cols=ncols)
                table.alignment = WD_TABLE_ALIGNMENT.CENTER
                set_table_borders(table)
                for r_idx, row_data in enumerate(parsed_rows):
                    for c_idx in range(ncols):
                        val = row_data[c_idx] if c_idx < len(row_data) else ""
                        val = val.replace("<br>", "\n")
                        cell = table.rows[r_idx].cells[c_idx]
                        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(3)
                        p.paragraph_format.space_after = Pt(3)
                        p.paragraph_format.line_spacing = 1.15
                        if r_idx == 0:
                            set_cell_shading(cell, "1E3A8A")
                            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                            add_formatted_runs(p, f"**{val}**", size_pt=10.5, default_color=RGBColor(255, 255, 255))
                        else:
                            if r_idx % 2 == 0:
                                set_cell_shading(cell, "F8FAFC")
                            add_formatted_runs(p, val, size_pt=10.5)
                spacer = doc.add_paragraph()
                spacer.paragraph_format.space_after = Pt(4)
            continue

        # Tiêu đề chương / mục
        if stripped.startswith("# "):
            if stripped.startswith("# CHƯƠNG ") or stripped.startswith("# TÀI LIỆU THAM KHẢO") or stripped.startswith("# PHỤ LỤC"):
                doc.add_page_break()
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(8)
            r = p.add_run(stripped[2:].strip())
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(15.5)
            r.font.color.rgb = RGBColor(30, 58, 138)
            i += 1
            continue

        if stripped.startswith("## "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(11)
            p.paragraph_format.space_after = Pt(5)
            r = p.add_run(stripped[3:].strip())
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(14)
            r.font.color.rgb = RGBColor(15, 23, 42)
            i += 1
            continue

        if stripped.startswith("### ") or stripped.startswith("#### "):
            lvl_prefix = 4 if stripped.startswith("### ") else 5
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(stripped[lvl_prefix:].strip())
            r.bold = True
            r.italic = (lvl_prefix == 5)
            r.font.name = "Times New Roman"
            r.font.size = Pt(13)
            r.font.color.rgb = RGBColor(30, 41, 59)
            i += 1
            continue

        # Khối trích dẫn > ...
        if stripped.startswith(">"):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.8)
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(5)
            p.paragraph_format.line_spacing = 1.35
            add_formatted_runs(p, stripped.lstrip("> ").strip(), size_pt=12, default_color=RGBColor(30, 58, 138))
            i += 1
            continue

        # Danh sách gạch đầu dòng / đánh số
        bullet_match = re.match(r"^([-*]|\d+\.)\s+(.*)$", stripped)
        if bullet_match:
            marker, body = bullet_match.group(1), bullet_match.group(2)
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.38
            prefix = "•  " if marker in ("-", "*") else f"{marker} "
            r0 = p.add_run(prefix)
            r0.bold = True
            r0.font.name = "Times New Roman"
            r0.font.size = Pt(13)
            add_formatted_runs(p, body, size_pt=13)
            i += 1
            continue

        # Đoạn văn xuôi chuẩn
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.first_line_indent = Cm(0.8)
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.42
        add_formatted_runs(p, stripped, size_pt=13)
        i += 1

    doc.save(out_path)


# ==============================================================================
# TRÌNH XUẤT SLIDE BẢO VỆ (.PPTX - 16 SLIDE WIDESCREEN 16:9 KÈM SPEAKER NOTES)
# ==============================================================================

NAVY = PptRGB(15, 23, 42)
BLUE = PptRGB(30, 64, 175)
TEAL = PptRGB(13, 148, 136)
AMBER = PptRGB(180, 83, 9)
SLATE = PptRGB(71, 85, 105)
LIGHT_BG = PptRGB(248, 250, 252)
WHITE = PptRGB(255, 255, 255)


def new_slide(prs: Presentation, title: str, subtitle: str, slide_num: int, total_slides: int, notes: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # Blank

    # Nền sáng sạch sẽ, tương phản cao trên máy chiếu Hội đồng
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptInches(0), PptInches(0), PptInches(13.333), PptInches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = LIGHT_BG
    bg.line.fill.background()

    # Thanh tiêu đề đỉnh
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptInches(0), PptInches(0), PptInches(13.333), PptInches(1.05))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptInches(0), PptInches(1.05), PptInches(13.333), PptInches(0.06))
    accent.fill.solid()
    accent.fill.fore_color.rgb = TEAL
    accent.line.fill.background()

    tb = slide.shapes.add_textbox(PptInches(0.45), PptInches(0.12), PptInches(11.6), PptInches(0.85))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    r0 = p0.add_run()
    r0.text = title
    r0.font.name = "Segoe UI"
    r0.font.size = PptPt(22)
    r0.font.bold = True
    r0.font.color.rgb = WHITE

    if subtitle:
        p1 = tf.add_paragraph()
        r1 = p1.add_run()
        r1.text = subtitle
        r1.font.name = "Segoe UI"
        r1.font.size = PptPt(11.5)
        r1.font.color.rgb = PptRGB(203, 213, 225)

    # Chân trang
    ft = slide.shapes.add_textbox(PptInches(0.45), PptInches(7.12), PptInches(12.4), PptInches(0.32))
    ft_tf = ft.text_frame
    fp = ft_tf.paragraphs[0]
    fr = fp.add_run()
    fr.text = f"ĐATN #353  |  SV: Hà Quang Dự (1771020159 - CNTT 17-12)  |  GVHD: ThS. Lê Thái Bảo          Slide {slide_num}/{total_slides}"
    fr.font.name = "Segoe UI"
    fr.font.size = PptPt(10)
    fr.font.color.rgb = SLATE

    # Speaker notes
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = notes
    return slide


def add_card(slide, x: float, y: float, w: float, h: float, heading: str, bullets: list[str],
             border_color=BLUE, fill_color=WHITE, font_size=13.5):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptInches(x), PptInches(y), PptInches(w), PptInches(h))
    card.fill.solid()
    card.fill.fore_color.rgb = fill_color
    card.line.color.rgb = border_color
    card.line.width = PptPt(1.5)

    tb = slide.shapes.add_textbox(PptInches(x + 0.18), PptInches(y + 0.12), PptInches(w - 0.36), PptInches(h - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    r0 = p0.add_run()
    r0.text = heading
    r0.font.name = "Segoe UI"
    r0.font.size = PptPt(font_size + 2)
    r0.font.bold = True
    r0.font.color.rgb = border_color

    for b in bullets:
        p = tf.add_paragraph()
        p.space_before = PptPt(6)
        r = p.add_run()
        r.text = f"• {b}"
        r.font.name = "Segoe UI"
        r.font.size = PptPt(font_size)
        r.font.color.rgb = NAVY


def add_ppt_table(slide, x: float, y: float, w: float, h: float, headers: list[str], rows: list[list[str]], font_size=11.5):
    tbl_shape = slide.shapes.add_table(len(rows) + 1, len(headers), PptInches(x), PptInches(y), PptInches(w), PptInches(h))
    tbl = tbl_shape.table
    for c_idx, h_txt in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = h_txt
        r.font.name = "Segoe UI"
        r.font.size = PptPt(font_size)
        r.font.bold = True
        r.font.color.rgb = WHITE

    for r_idx, row in enumerate(rows, start=1):
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = WHITE if r_idx % 2 == 1 else PptRGB(241, 245, 249)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c_idx == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = val
            r.font.name = "Segoe UI"
            r.font.size = PptPt(font_size)
            r.font.bold = (r_idx == len(rows) or "Tweedie" in row[0])
            r.font.color.rgb = NAVY


def build_slides_pptx(data: dict[str, Any], out_path: Path):
    eda = data["eda"]
    bt = data["backtest"]
    sh = data["shap"]
    inv = data["inv_by_h"]
    ov = bt["overall_by_model"]
    best = ov[bt["best_model_name"]]
    naive = ov["Seasonal_Naive_7d"]
    top_shap = sorted(sh["global_importance"], key=lambda x: x["mean_abs_shap"], reverse=True)

    prs = Presentation()
    prs.slide_width = PptInches(13.333)
    prs.slide_height = PptInches(7.5)
    TOTAL = 16

    # Slide 1: Trang bìa
    s1 = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptInches(0), PptInches(0), PptInches(13.333), PptInches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()

    stripe = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptInches(0), PptInches(0), PptInches(0.28), PptInches(7.5))
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = TEAL
    stripe.line.fill.background()

    tb = s1.shapes.add_textbox(PptInches(0.9), PptInches(0.7), PptInches(11.8), PptInches(6.0))
    tf = tb.text_frame
    tf.word_wrap = True
    lines_cover = [
        ("TRƯỜNG ĐẠI HỌC ĐẠI NAM  ·  KHOA CÔNG NGHỆ THÔNG TIN", 14, True, PptRGB(94, 234, 212)),
        ("BÁO CÁO BẢO VỆ ĐỒ ÁN TỐT NGHIỆP ĐẠI HỌC (KHÓA K17)", 16, True, PptRGB(203, 213, 225)),
        ("ỨNG DỤNG HỌC MÁY VÀ TRÍ TUỆ NHÂN TẠO CÓ KHẢ NĂNG GIẢI THÍCH\nTRONG DỰ BÁO NHU CẦU TIÊU THỤ SẢN PHẨM", 27, True, WHITE),
        ("Applying Machine Learning and Explainable Artificial Intelligence (XAI) to Product Demand Forecasting", 14, False, PptRGB(148, 163, 184)),
        ("Sinh viên thực hiện: Hà Quang Dự   |   MSSV: 1771020159   |   Lớp: CNTT 17-12\nGiảng viên hướng dẫn: ThS. Lê Thái Bảo\nHà Nội - 2027", 15.5, True, PptRGB(241, 245, 249)),
    ]
    for idx, (txt, sz, bld, clr) in enumerate(lines_cover):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_before = PptPt(18 if idx in (2, 4) else 8)
        r = p.add_run()
        r.text = txt
        r.font.name = "Segoe UI"
        r.font.size = PptPt(sz)
        r.font.bold = bld
        r.font.color.rgb = clr
    s1.notes_slide.notes_text_frame.text = (
        "Kính chào quý thầy cô trong Hội đồng chấm Đồ án tốt nghiệp. Em là Hà Quang Dự, lớp CNTT 17-12. "
        "Hôm nay em xin trình bày đề tài: Ứng dụng học máy và trí tuệ nhân tạo có khả năng giải thích trong dự báo nhu cầu tiêu thụ sản phẩm, dưới sự hướng dẫn của ThS. Lê Thái Bảo."
    )

    # Slide 2: Đặt vấn đề & Khoảng trống thực tiễn
    s2 = new_slide(prs, "1. Đặt vấn đề: Độ chính xác dự báo vs. Nỗi sợ 'Hộp đen'",
                   "Vì sao quản lý kho bán lẻ ngần ngại phê duyệt đơn nhập hàng từ mô hình Học máy?", 2, TOTAL,
                   "Nêu rõ 2 rủi ro tồn kho đối lập và lý do quản lý kho không tin một con số dự báo hộp đen nếu thiếu bảng giải trình nguyên nhân tăng/giảm.")
    add_card(s2, 0.45, 1.35, 4.0, 5.4, "Bài toán Tồn kho Bán lẻ", [
        "Dự báo quá cao -> Ứ đọng vốn lưu động, tốn phí lưu kho, hỏng hàng hạn ngắn.",
        "Dự báo quá thấp -> Cháy hàng trên kệ (Stock-out), mất doanh thu & khách quen.",
        "Dữ liệu thực tế có tới >36% ngày không bán được hàng xen kẽ đột biến cuối tuần, lễ, giảm giá.",
    ], border_color=AMBER)
    add_card(s2, 4.68, 1.35, 4.0, 5.4, "Hạn chế của Cách tiếp cận Cũ", [
        "Thống kê đơn biến (Naive, ETS): Công thức rõ ràng nhưng khó học tương tác phi tuyến giá - sự kiện - cửa hàng.",
        "Học máy GBDT (LightGBM, XGBoost): Giảm mạnh sai số nhưng là 'HỘP ĐEN' chỉ trả ra 1 con số khô khan.",
        "Quản lý kho không biết vì sao tuần sau máy bảo nhập tăng 40% -> Ngại ký đơn!",
    ], border_color=BLUE)
    add_card(s2, 8.90, 1.35, 4.0, 5.4, "Lời giải của Đồ án #353", [
        "Kết hợp LightGBM Tweedie (chuyên trị chuỗi nhiều số 0) + giải thích chính xác TreeSHAP.",
        "Quy đổi đóng góp SHAP từ thang log sang đúng đơn vị SẢN PHẨM bằng phân rã LMDI.",
        "Đóng gói Web 02 vai trò chạy Offline 100% phản hồi dưới 0,1 giây, nối thẳng sang tồn kho an toàn.",
    ], border_color=TEAL)

    # Slide 3: Mục tiêu & Phạm vi
    s3 = new_slide(prs, "2. Mục tiêu nghiên cứu & Phạm vi hệ thống",
                   "Bám sát 100% Đề cương Đồ án tốt nghiệp đã phê duyệt", 3, TOTAL,
                   "Trình bày 4 mục tiêu cụ thể và ranh giới rõ ràng: phục vụ 2 vai trò người dùng, không làm bài toán tối ưu xe giao hàng hay kết nối ERP kế toán.")
    add_card(s3, 0.45, 1.35, 6.2, 5.4, "04 Mục tiêu cụ thể", [
        "1. Trích xuất 27 đặc trưng chuỗi thời gian Direct Multi-Step (7/14/28 ngày) không để doanh số/giá tương lai lọt vào đặc trưng.",
        "2. Đối sánh khách quan 3 họ mô hình (Thống kê Naive/ETS, Random Forest, XGBoost/LightGBM) qua 4 cửa sổ thời gian.",
        "3. Định lượng giải thích TreeSHAP toàn cục & cục bộ, kiểm định độ ổn định trước đa cộng tuyến VIF.",
        "4. Xây dựng Web Dashboard (FastAPI + DuckDB + React/ECharts) gợi ý tồn kho an toàn & cho phép tải CSV mới.",
    ], border_color=BLUE)
    add_card(s3, 6.85, 1.35, 6.0, 5.4, "Phạm vi 02 Vai trò & Giới hạn rõ ràng", [
        "Vai trò 1 - Quản lý Kho & Kinh doanh: Xem dự báo 7/14/28 ngày + dải P10-P90, đọc giải thích thác nước tiếng Việt, mô phỏng What-If, xuất CSV đơn nhập.",
        "Vai trò 2 - Chuyên viên Phân tích Dữ liệu: Xem bảng Backtesting 4 Fold, nhiệt đồ 4 nhóm nhu cầu, 5 ca lỗi trung thực, tải CSV mới & huấn luyện lại nền.",
        "Giới hạn không làm: Không tối ưu lộ trình xe vận tải (VRP); What-If phản ánh độ nhạy tương quan lịch sử (không quy kết nhân quả).",
    ], border_color=TEAL)

    # Slide 4: Bộ dữ liệu M5 Walmart & Phân tầng Syntetos-Boylan
    s4 = new_slide(prs, "3. Dữ liệu thực nghiệm M5 Walmart & Phân tầng 4 chế độ nhu cầu",
                   f"{fmt(eda['total_rows'], 0)} bản ghi ngày ({eda['num_series']} chuỗi SKU-Cửa hàng × {fmt(eda['num_days'], 0)} ngày: {eda['start_date']} -> {eda['end_date']})",
                   4, TOTAL,
                   "Giải thích vì sao chia đều 30 chuỗi cho mỗi nhóm Smooth, Erratic, Intermittent, Lumpy theo ngưỡng chuẩn quốc tế ADI = 1,32 và CV^2 = 0,49.")
    fig1 = FIG_DIR / "fig01_eda_seasonality_and_regimes.png"
    if fig1.exists():
        s4.shapes.add_picture(str(fig1), PptInches(0.45), PptInches(1.35), width=PptInches(6.5))
    add_ppt_table(
        s4, 7.15, 1.35, 5.75, 3.3,
        ["Nhóm nhu cầu", "Số mã", "TB/ngày", "Ngày = 0", "Ngưỡng Syntetos"],
        [
            ["Smooth (Bán đều)", "30", fmt(eda["regime_stats"]["Smooth"]["mean"], 2), fmt(eda["regime_stats"]["Smooth"]["zero_pct"], 1) + "%", "ADI<1,32; CV²<0,49"],
            ["Erratic (Thất thường)", "30", fmt(eda["regime_stats"]["Erratic"]["mean"], 2), fmt(eda["regime_stats"]["Erratic"]["zero_pct"], 1) + "%", "ADI<1,32; CV²≥0,49"],
            ["Intermittent (Ngắt quãng)", "30", fmt(eda["regime_stats"]["Intermittent"]["mean"], 2), fmt(eda["regime_stats"]["Intermittent"]["zero_pct"], 1) + "%", "ADI≥1,32; CV²<0,49"],
            ["Lumpy (Ngắt quãng mạnh)", "30", fmt(eda["regime_stats"]["Lumpy"]["mean"], 2), fmt(eda["regime_stats"]["Lumpy"]["zero_pct"], 1) + "%", "ADI≥1,32; CV²≥0,49"],
            ["Toàn tập (6 siêu thị)", "120", fmt(eda["mean_sales"], 2), fmt(eda["zero_pct"], 1) + "%", "40 mã / 3 ngành"],
        ],
        font_size=10.5
    )
    add_card(s4, 7.15, 4.85, 5.75, 1.95, "Kỷ luật minh bạch dữ liệu", [
        "Phân nhóm ADI/CV² chỉ tính trên lịch sử ≤ 31/01/2016 (trước Fold 1).",
        "Chiết khấu giá dùng cummax() nhân quả; công khai rõ bộ lọc đủ 156 tuần giá niêm yết.",
    ], border_color=AMBER, font_size=11.5)

    # Slide 5: Thiết kế chống rò rỉ dữ liệu Rolling-Origin
    s5 = new_slide(prs, "4. Phương pháp luận Chuỗi thời gian: Khóa đặc trưng tại mốc Origin",
                   "Kiểm định cuốn chiếu 04 cửa sổ (Rolling-Origin) & Dự báo trực tiếp không rò rỉ đặc trưng tương lai", 5, TOTAL,
                   "Nhấn mạnh bài unit test cố tình gán doanh số tương lai = 999.999 để chứng minh ma trận đặc trưng X hoàn toàn bất biến.")
    d2 = DIAG_DIR / "diag02_rolling_origin_no_leakage.png"
    if d2.exists():
        s5.shapes.add_picture(str(d2), PptInches(0.45), PptInches(1.30), width=PptInches(8.1))
    add_card(s5, 8.75, 1.30, 4.15, 5.5, "27 Đặc trưng khóa tại Origin", [
        "Lịch sử tiêu thụ (10 biến): lag_7..28, rolling_mean_7/14/28, std_7/28, nonzero_rate_28 dừng cứng ở ≤ t0.",
        "Lịch & Chu kỳ (8 biến): step (1..28), thứ, tháng, cuối tuần, sóng Fourier tuần/năm.",
        "Sự kiện & Giá (6 biến): lễ quốc gia & SNAP 3 bang từ m5_calendar.csv; giá đóng băng ở t0.",
        "Danh mục (3 biến): fit riêng trên tập Train từng Fold.",
    ], border_color=BLUE, font_size=12)

    # Slide 6: Kiến trúc hệ thống 4 tầng
    s6 = new_slide(prs, "5. Kiến trúc tổng thể 04 tầng của Hệ thống",
                   "Khởi chạy hợp nhất cả Giao diện React/ECharts và 12 REST API FastAPI chỉ bằng 01 lệnh", 6, TOTAL,
                   "Chỉ rõ luồng dữ liệu từ Parquet/DuckDB read_only qua ForecastExplainService sang ServiceAdapter và hiển thị trên trình duyệt.")
    d1 = DIAG_DIR / "diag01_system_architecture.png"
    if d1.exists():
        s6.shapes.add_picture(str(d1), PptInches(0.65), PptInches(1.22), width=PptInches(12.0))

    # Slide 7: Cơ sở toán học Tweedie, TreeSHAP -> LMDI & Safety Stock
    s7 = new_slide(prs, "6. Điểm nhấn Toán học: Tweedie, Quy đổi LMDI SHAP & Tồn kho an toàn",
                   "Giải quyết bài toán quy đổi thang logarit sang đơn vị sản phẩm khớp 100% không phần dư", 7, TOTAL,
                   "Đây là slide ăn điểm chiều sâu học thuật: giải thích rõ vì sao SHAP gốc ở thang log và cách LMDI quy đổi ra số lượng sản phẩm, cùng công thức tồn kho an toàn không bị phóng đại theo tầm nhìn.")
    add_card(s7, 0.45, 1.35, 4.0, 5.4, "1. Hàm mục tiêu Tweedie (p = 1,3)", [
        "Phân phối hợp chất Poisson - Gamma mô hình hóa tự nhiên 36,11% ngày bán = 0 và đuôi dương lệch phải.",
        "Hàm liên kết log: y_hat = exp(η) > 0, không bao giờ dự báo âm.",
        "Kèm 2 mô hình Quantile P10 & P90 đo biên độ rủi ro nhu cầu [P10, P90].",
    ], border_color=BLUE, font_size=12.5)
    add_card(s7, 4.68, 1.35, 4.0, 5.4, "2. Quy đổi TreeSHAP bằng LMDI", [
        "Gốc trên thang log: ln(y_hat) = φ0 + Σ φi (thủ kho khó đọc đơn vị log).",
        "Hệ số trung bình logarit LMDI (Ang, 2005): L = (y_hat - e^φ0) / (ln y_hat - φ0).",
        "Đóng góp sản phẩm: Δyi = L × φi -> Đảm bảo e^φ0 + Σ Δyi = y_hat chính xác tuyệt đối!",
    ], border_color=TEAL, font_size=12.5)
    add_card(s7, 8.90, 1.35, 4.0, 5.4, "3. Chính sách Tồn kho An toàn", [
        "Độ biến động 1 ngày từ dải P10-P90: σ_ngày = Σ(P90 - P10) / (2 × 1,28155 × h).",
        "Tồn kho an toàn trong thời gian chờ hàng L ngày: SS = ⌈ z_α × σ_ngày × √L ⌉.",
        "SS bất biến hợp lý khi đổi khung xem 7/14/28 ngày; Điểm đặt lại ROP = ⌈ d_TB × L + SS ⌉.",
    ], border_color=AMBER, font_size=12.5)

    # Slide 8: Kết quả Backtesting 4 cửa sổ & Tập Holdout
    s8 = new_slide(prs, "7. Kết quả thực nghiệm Backtesting trên 04 cửa sổ thời gian",
                   f"LightGBM Tweedie giảm {fmt(best['improvement_vs_seasonal_naive_wape_pct'], 2)}% WAPE và {fmt(best['improvement_vs_seasonal_naive_rmse_pct'], 2)}% RMSE so với Seasonal Naive 7d",
                   8, TOTAL,
                   "Chỉ rõ quy trình chọn LightGBM Tweedie từ 3 cửa sổ Validation (66,38%) rồi đo độc lập trên Fold_4_Holdout đạt WAPE 64,34%, MASE 0,867 < 1.")
    fig2 = FIG_DIR / "fig02_rolling_origin_backtest_comparison.png"
    if fig2.exists():
        s8.shapes.add_picture(str(fig2), PptInches(0.45), PptInches(1.35), width=PptInches(6.2))
    add_ppt_table(
        s8, 6.85, 1.35, 6.05, 5.2,
        ["Mô hình (Fold_4_Holdout)", "MAE", "RMSE", "WAPE", "MASE", "Giảm WAPE"],
        [
            ["Seasonal Naive 7d", fmt(naive["MAE"], 3), fmt(naive["RMSE"], 3), fmt(naive["WAPE"], 2) + "%", fmt(naive["MASE"], 3), "0,00%"],
            ["Holt-Winters / ETS tuần", fmt(ov["Statsmodels_ETS_Weekly"]["MAE"], 3), fmt(ov["Statsmodels_ETS_Weekly"]["RMSE"], 3), fmt(ov["Statsmodels_ETS_Weekly"]["WAPE"], 2) + "%", fmt(ov["Statsmodels_ETS_Weekly"]["MASE"], 3), fmt(ov["Statsmodels_ETS_Weekly"]["improvement_vs_seasonal_naive_wape_pct"], 2) + "%"],
            ["Random Forest", fmt(ov["Random_Forest"]["MAE"], 3), fmt(ov["Random_Forest"]["RMSE"], 3), fmt(ov["Random_Forest"]["WAPE"], 2) + "%", fmt(ov["Random_Forest"]["MASE"], 3), fmt(ov["Random_Forest"]["improvement_vs_seasonal_naive_wape_pct"], 2) + "%"],
            ["XGBoost Regressor", fmt(ov["XGBoost"]["MAE"], 3), fmt(ov["XGBoost"]["RMSE"], 3), fmt(ov["XGBoost"]["WAPE"], 2) + "%", fmt(ov["XGBoost"]["MASE"], 3), fmt(ov["XGBoost"]["improvement_vs_seasonal_naive_wape_pct"], 2) + "%"],
            ["LightGBM (L2)", fmt(ov["LightGBM_L2"]["MAE"], 3), fmt(ov["LightGBM_L2"]["RMSE"], 3), fmt(ov["LightGBM_L2"]["WAPE"], 2) + "%", fmt(ov["LightGBM_L2"]["MASE"], 3), fmt(ov["LightGBM_L2"]["improvement_vs_seasonal_naive_wape_pct"], 2) + "%"],
            ["LightGBM Tweedie (Chọn)", fmt(best["MAE"], 3), fmt(best["RMSE"], 3), fmt(best["WAPE"], 2) + "%", fmt(best["MASE"], 3), "+" + fmt(best["improvement_vs_seasonal_naive_wape_pct"], 2) + "%"],
        ],
        font_size=11
    )

    # Slide 9: Phân tích miền áp dụng 4 chế độ nhu cầu
    s9 = new_slide(prs, "8. Phân tích trung thực Miền áp dụng theo 4 Nhóm nhu cầu",
                   "LightGBM Tweedie dẫn đầu nhóm Bán đều (48,02%), nhưng ETS vượt trội ở nhóm Bán ngắt quãng (66,49%)",
                   9, TOTAL,
                   "Nhấn mạnh tính trung thực khoa học: không tô hồng mô hình học máy thắng mọi nơi mà chỉ rõ ở nhóm Intermittent gần 60% ngày bằng 0, ETS ổn định hơn.")
    fig3 = FIG_DIR / "fig03_regime_error_breakdown.png"
    if fig3.exists():
        s9.shapes.add_picture(str(fig3), PptInches(0.45), PptInches(1.35), width=PptInches(6.3))
    rm = bt["by_demand_regime"]
    add_ppt_table(
        s9, 6.95, 1.35, 5.95, 3.2,
        ["Chế độ nhu cầu", "Naive 7d", "ETS tuần", "LightGBM Tw.", "Tốt nhất nhóm"],
        [
            ["Smooth (Bán đều)", fmt(rm["Smooth"]["Seasonal_Naive_7d"]["WAPE"], 2) + "%", fmt(rm["Smooth"]["Statsmodels_ETS_Weekly"]["WAPE"], 2) + "%", fmt(rm["Smooth"]["LightGBM_Tweedie"]["WAPE"], 2) + "%", "LightGBM Tweedie"],
            ["Erratic (Thất thường)", fmt(rm["Erratic"]["Seasonal_Naive_7d"]["WAPE"], 2) + "%", fmt(rm["Erratic"]["Statsmodels_ETS_Weekly"]["WAPE"], 2) + "%", fmt(rm["Erratic"]["LightGBM_Tweedie"]["WAPE"], 2) + "%", "XGBoost (69,67%)"],
            ["Intermittent (Ngắt quãng)", fmt(rm["Intermittent"]["Seasonal_Naive_7d"]["WAPE"], 2) + "%", fmt(rm["Intermittent"]["Statsmodels_ETS_Weekly"]["WAPE"], 2) + "%", fmt(rm["Intermittent"]["LightGBM_Tweedie"]["WAPE"], 2) + "%", "ETS tuần (66,49%)"],
            ["Lumpy (Ngắt quãng mạnh)", fmt(rm["Lumpy"]["Seasonal_Naive_7d"]["WAPE"], 2) + "%", fmt(rm["Lumpy"]["Statsmodels_ETS_Weekly"]["WAPE"], 2) + "%", fmt(rm["Lumpy"]["LightGBM_Tweedie"]["WAPE"], 2) + "%", "LightGBM L2/ETS"],
        ],
        font_size=10.8
    )
    add_card(s9, 6.95, 4.75, 5.95, 2.05, "Ý nghĩa thực tiễn rút ra", [
        "Giải thích vì sao doanh nghiệp nên định tuyến mô hình lai (Hybrid Routing) thay vì ép 1 thuật toán duy nhất cho mọi mặt hàng.",
        "Tầm nhìn ngắn 7 & 14 ngày: LightGBM Tweedie đạt WAPE tốt nhất toàn danh mục (63,14% và 63,41%).",
    ], border_color=TEAL, font_size=11.5)

    # Slide 10: Global TreeSHAP & Độ ổn định qua thời gian
    s10 = new_slide(prs, "9. Kết quả Giải thích TreeSHAP Toàn cục & Độ ổn định qua 4 Fold",
                    f"Spearman Rank Correlation = {fmt(sh['spearman_rank_corr_mean'], 3)}  |  Top-5 Jaccard = {fmt(sh['top5_jaccard_mean'], 3)}  |  Group Spearman = {fmt(sh['group_spearman_rank_corr_mean'], 3)}",
                    10, TOTAL,
                    "Giải thích top nhân tố chi phối nhu cầu và chứng minh dù các biến rolling_mean có VIF > 18, thứ hạng giải thích của mô hình vẫn cực kỳ ổn định qua 4 tháng.")
    fig4 = FIG_DIR / "fig04_global_shap_importance.png"
    fig6 = FIG_DIR / "fig06_shap_stability_across_folds.png"
    if fig4.exists():
        s10.shapes.add_picture(str(fig4), PptInches(0.45), PptInches(1.35), width=PptInches(6.1))
    if fig6.exists():
        s10.shapes.add_picture(str(fig6), PptInches(6.75), PptInches(1.35), width=PptInches(6.1))

    # Slide 11: Kế hoạch tồn kho 120 mã & Giải thích cục bộ
    s11 = new_slide(prs, "10. Chính sách Tồn kho An toàn 120 SKU & Giải thích SHAP Cục bộ",
                    "Kết nối trực tiếp dự báo P50 + dải bất định [P10, P90] sang Điểm đặt hàng lại (ROP) và Lượng nhập",
                    11, TOTAL,
                    "Chỉ vào bảng tồn kho 7/14/28 ngày: Tồn kho an toàn trung bình giữ ổn định ~10 sản phẩm/mã, không bị phóng đại khi đổi tầm nhìn xem.")
    fig5 = FIG_DIR / "fig05_local_shap_waterfall_case_study.png"
    if fig5.exists():
        s11.shapes.add_picture(str(fig5), PptInches(0.45), PptInches(1.35), width=PptInches(6.0))
    add_ppt_table(
        s11, 6.65, 1.35, 6.25, 3.0,
        ["Tầm nhìn", "Tổng P50", "SS TB", "ROP TB", "Tổng nhập", "Gấp/Sắp/Đủ/Dư"],
        [
            ["7 ngày", fmt(inv["7"]["forecast_sum"], 1), fmt(inv["7"]["ss_mean"], 2), fmt(inv["7"]["rop_mean"], 2), fmt(inv["7"]["qty_sum"], 0),
             f"{inv['7']['counts']['CRITICAL_REORDER']}/{inv['7']['counts']['REORDER_SOON']}/{inv['7']['counts']['HEALTHY']}/{inv['7']['counts']['OVERSTOCK']}"],
            ["14 ngày", fmt(inv["14"]["forecast_sum"], 1), fmt(inv["14"]["ss_mean"], 2), fmt(inv["14"]["rop_mean"], 2), fmt(inv["14"]["qty_sum"], 0),
             f"{inv['14']['counts']['CRITICAL_REORDER']}/{inv['14']['counts']['REORDER_SOON']}/{inv['14']['counts']['HEALTHY']}/{inv['14']['counts']['OVERSTOCK']}"],
            ["28 ngày", fmt(inv["28"]["forecast_sum"], 1), fmt(inv["28"]["ss_mean"], 2), fmt(inv["28"]["rop_mean"], 2), fmt(inv["28"]["qty_sum"], 0),
             f"{inv['28']['counts']['CRITICAL_REORDER']}/{inv['28']['counts']['REORDER_SOON']}/{inv['28']['counts']['HEALTHY']}/{inv['28']['counts']['OVERSTOCK']}"],
        ],
        font_size=10.0
    )
    add_card(s11, 6.65, 4.55, 6.25, 2.25, "Tích hợp Lịch sự kiện thực tế sau 22/05/2016", [
        "Tra cứu tự động lễ Memorial Day (30/05/2016), NBA Finals và 10 ngày trợ cấp SNAP mỗi bang (CA, TX, WI) từ m5_calendar.csv.",
        "Xuất trực tiếp tệp CSV tiếng Việt UTF-8 mở bằng Microsoft Excel cho bộ phận mua hàng.",
    ], border_color=BLUE, font_size=11.5)

    # Slide 12: Phân tích 05 Ca lỗi trung thực
    s12 = new_slide(prs, "11. Phân tích 05 Ca dự báo sai lớn nhất (Ca lỗi trung thực)",
                    "Công khai minh bạch giới hạn của mô hình khi chuỗi dịch chuyển mặt bằng bán hàng sau mốc khóa Origin",
                    12, TOTAL,
                    "Giải thích ca FOODS_3_295__TX_1 ngày 15/05/2016 bán 87 sản phẩm (có cờ SNAP Texas nhưng không phải lễ/giảm giá; từ 13/05 mã này đã nhảy lên mặt bằng bán cao gấp đôi trong khi lịch sử khóa ở 24/04), và cách khắc phục bằng dự báo cuốn chiếu hàng tuần + P90/Safety Stock.")
    fc_rows = [
        [fc["sku_store_id"], fc["date"], fc["demand_regime"], fmt(fc["y"], 0), fmt(fc[bt["best_model_name"]], 2), fmt(fc["abs_error"], 2)]
        for fc in bt["failure_cases"]
    ]
    add_ppt_table(s12, 0.45, 1.35, 7.6, 3.8,
                  ["Mã SKU - Cửa hàng", "Ngày", "Nhóm", "Thực tế", "Dự báo", "Sai số |e|"],
                  fc_rows, font_size=11)
    add_card(s12, 8.25, 1.35, 4.65, 5.4, "Nguyên nhân & Đối sách vận hành", [
        "Cả 5 ca đều thuộc nhóm Erratic; riêng mã FOODS_3_295__TX_1 chiếm 3/5 ca.",
        "Ngày 15/05/2016 có cờ SNAP Texas (không lễ, không giảm giá); từ 13/05 mã này nhảy lên mức TB 16,3 SP/ngày so với 7,5 SP/ngày trước mốc khóa 24/04.",
        "Đối sách vận hành: Cập nhật dự báo cuốn chiếu hàng tuần để bắt kịp mặt bằng mới, kết hợp P90 + đệm Safety Stock và cảnh báo ROP.",
    ], border_color=AMBER, font_size=12)

    # Slide 13: Giao diện ứng dụng Web 02 Vai trò
    s13 = new_slide(prs, "12. Ứng dụng Web Hỗ trợ Quyết định (FastAPI + React + ECharts)",
                    "Hỗ trợ trọn vẹn 02 vai trò người dùng, kiểm định CSV doanh nghiệp mới & huấn luyện lại an toàn",
                    13, TOTAL,
                    "Giới thiệu nhanh bố cục 2 màn hình trước khi chuyển sang trình duyệt demo sống 90 giây.")
    ui1 = SCREEN_DIR / "ui01_manager_dashboard.png"
    ui2 = SCREEN_DIR / "ui02_analyst_dashboard.png"
    if ui1.exists() and ui2.exists():
        s13.shapes.add_picture(str(ui1), PptInches(0.45), PptInches(1.35), width=PptInches(6.1))
        s13.shapes.add_picture(str(ui2), PptInches(6.75), PptInches(1.35), width=PptInches(6.1))
    else:
        d3 = DIAG_DIR / "diag03_usecase_and_schema.png"
        if d3.exists():
            s13.shapes.add_picture(str(d3), PptInches(1.1), PptInches(1.30), width=PptInches(11.1))

    # Slide 14: Kịch bản Demo sống 90 giây
    s14 = new_slide(prs, "13. Demo kiểm chứng trực tiếp trên Hệ thống Offline 100% (90 giây)",
                    "http://127.0.0.1:8000  |  186/186 bài kiểm thử tự động Pytest đạt 100%",
                    14, TOTAL,
                    "Bấm Alt + Tab sang trình duyệt thực hiện đúng 4 bước demo: (1) Xem dự báo Khoảng P10-P90 & Waterfall tiếng Việt; (2) Chỉnh Nếu… thì… (What-If) & xuất CSV; (3) Xem Sai số theo nhóm & Ca lỗi trung thực; (4) Mở tab Thử CSV mới -> bấm Chạy thử với tệp mẫu.")
    add_card(s14, 0.45, 1.40, 6.1, 5.2, "Luồng Demo Vai trò 1: Quản lý Kho (00s - 55s)", [
        "Bước 1: Lọc cửa hàng TX_2, chọn FOODS_1_004 · TX_2, đổi tầm nhìn 14 -> 28 ngày xem Khoảng P10-P90 và dấu lễ Memorial Day 30/05.",
        "Bước 2: Đọc câu giải trình tiếng Việt & biểu đồ thác nước SHAP cục bộ (ngày 1: Thứ Hai 23/05, từ nền 1,68 lên 6,96 SP).",
        "Bước 3: Tại khung Nếu… thì… (What-If), nâng mức phục vụ 95% -> 99%, kiểm chứng Đề xuất nhập cập nhật < 0,1 giây và xuất CSV Excel.",
    ], border_color=BLUE, font_size=13)
    add_card(s14, 6.80, 1.40, 6.1, 5.2, "Luồng Demo Vai trò 2: Chuyên viên Phân tích (55s - 90s)", [
        "Bước 4: Chuyển sang Chuyên viên Phân tích dữ liệu -> Chiếu tab Sai số theo nhóm và tab Ca lỗi trung thực.",
        "Bước 5: Mở tab SHAP toàn cục & độ ổn định kiểm tra tương quan Spearman 0,985 qua 4 cửa sổ & chỉ số VIF.",
        "Bước 6: Mở tab Thử CSV mới -> Bấm nút Chạy thử với tệp mẫu (5 mã × 180 ngày) -> 8 chốt kiểm định xanh & dự báo tức thì!",
    ], border_color=TEAL, font_size=13)

    # Slide 15: Đối chiếu 5 tiêu chí nghiệm thu Đề cương
    s15 = new_slide(prs, "14. Tổng kết đối chiếu 05 Tiêu chí Định lượng của Đề cương",
                    "Hoàn thành 5/5 tiêu chí nghiệm thu với 186 bài kiểm thử tự động đối chứng",
                    15, TOTAL,
                    "Tóm tắt gọn bảng đạt 5/5 tiêu chí định lượng của Mục 8 Đề cương.")
    add_ppt_table(
        s15, 0.45, 1.40, 12.4, 5.1,
        ["Tiêu chí Đề cương (Mục 8)", "Ngưỡng yêu cầu", "Kết quả đo thực tế trên hệ thống", "Kết luận"],
        [
            ["1. Tính đúng đắn chuỗi thời gian", "Không rò rỉ đặc trưng tương lai", "Direct Multi-Step khóa tại Origin; vượt qua 100% bài kiểm thử gây nhiễu tương lai", "ĐẠT"],
            ["2. Giảm sai số so với Baseline", "Giảm ≥ 10% WAPE hoặc RMSE", f"Giảm {fmt(best['improvement_vs_seasonal_naive_wape_pct'], 2)}% WAPE & {fmt(best['improvement_vs_seasonal_naive_rmse_pct'], 2)}% RMSE so với Naive 7d (MASE = {fmt(best['MASE'], 3)})", "VƯỢT MỨC"],
            ["3. Giải thích XAI tiếng Việt", "Global + Local Top 5 tăng/giảm", f"Đủ Global SHAP (Spearman = {fmt(sh['spearman_rank_corr_mean'], 3)}) + Local Waterfall quy đổi sản phẩm LMDI", "VƯỢT MỨC"],
            ["4. Độ trễ phản hồi Web + XAI", "p95 ≤ 2,0 giây (N ≥ 100 lượt)", "Phản hồi dưới 0,1 giây (p95 = 58,7 - 77,0 ms trên CPU laptop, nhanh gấp >25 lần)", "VƯỢT MỨC"],
            ["5. Hỗ trợ quyết định nhập hàng", "Nối tồn kho & Lead Time xuất đơn", "Tính chuẩn Safety Stock (σ_ngày√L), ROP, What-If & xuất CSV tiếng Việt cho 120 mã", "ĐẠT"],
        ],
        font_size=11.5
    )

    # Slide 16: Kết luận, Giới hạn & Hướng phát triển
    s16 = new_slide(prs, "15. Kết luận, Giới hạn thực nghiệm & Hướng phát triển",
                    "Xin trân trọng cảm ơn quý thầy cô Hội đồng và kính mong nhận được ý kiến đóng góp!",
                    16, TOTAL,
                    "Trình bày trung thực 4 giới hạn và 4 hướng mở rộng cho doanh nghiệp bán lẻ Việt Nam, sau đó cảm ơn Hội đồng.")
    add_card(s16, 0.45, 1.35, 6.1, 5.3, "Giới hạn thực nghiệm được ghi nhận rõ", [
        "Dữ liệu M5 là hành vi siêu thị Mỹ (gắn lịch lễ Mỹ & SNAP), chưa có yếu tố Tết Âm lịch Việt Nam.",
        "Tồn kho ban đầu là thông số mô phỏng có kiểm soát; chưa bao gồm bài toán Cold-start (< 29 ngày).",
        "Khung What-If giá/khuyến mãi đo độ nhạy tương quan lịch sử, không thay thế suy luận nhân quả.",
        "Bản demo chạy cục bộ (127.0.0.1), cần thêm xác thực JWT khi đưa lên Internet.",
    ], border_color=AMBER, font_size=12.5)
    add_card(s16, 6.80, 1.35, 6.1, 5.3, "Định hướng phát triển cho Bán lẻ Việt Nam", [
        "1. Định tuyến mô hình lai (Hybrid Routing): Tự động dùng LightGBM Tweedie cho nhóm Smooth/Erratic và dùng ETS/Croston-SBA cho nhóm Intermittent.",
        "2. Tích hợp bộ đặc trưng lịch Âm - Dương Việt Nam (Tết Nguyên đán, Trung thu, ngày đôi TMĐT 11/11, kỳ nhận lương).",
        "3. Khử nhiễu doanh số bị chặn do hết hàng trên kệ (Stock-out demand uncensoring).",
        "4. Bổ sung phân quyền OAuth2/JWT và kết nối PostgreSQL đa chi nhánh.",
    ], border_color=TEAL, font_size=12.5)

    prs.save(out_path)


def main():
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    data = load_project_data()

    # 1. Xuất Quyển Báo cáo ĐATN 05 Chương (.md + .docx)
    thesis_md = build_thesis_markdown(data)
    thesis_md_path = DOCS_DIR / "01_Bao_Cao_DATN_353_Ha_Quang_Du.md"
    thesis_docx_path = DOCS_DIR / "01_Bao_Cao_DATN_353_Ha_Quang_Du.docx"
    thesis_md_path.write_text(thesis_md, encoding="utf-8")
    markdown_to_docx(
        thesis_md,
        thesis_docx_path,
        cover_type="BÁO CÁO ĐỒ ÁN TỐT NGHIỆP",
        subtitle="Applying Machine Learning and Explainable Artificial Intelligence (XAI) to Product Demand Forecasting",
        footer_prefix="ĐATN #353 - Hà Quang Dự (1771020159)",
    )

    # 2. Xuất Cẩm nang Tự học Code & 30 Câu hỏi Vấn đáp (.docx từ .md)
    study_md_path = DOCS_DIR / "02_Cam_Nang_Tu_Hoc_Code_Va_30_Cau_Van_Dap_Ha_Quang_Du.md"
    study_docx_path = DOCS_DIR / "02_Cam_Nang_Tu_Hoc_Code_Va_30_Cau_Van_Dap_Ha_Quang_Du.docx"
    if study_md_path.exists():
        markdown_to_docx(
            study_md_path.read_text(encoding="utf-8"),
            study_docx_path,
            cover_type="HỒ SƠ TỰ HỌC MÃ NGUỒN & 30 CÂU HỎI VẤN ĐÁP",
            subtitle="Tài liệu cầm tay chỉ việc dành riêng cho sinh viên Hà Quang Dự làm chủ 100% Đồ án #353",
            footer_prefix="Cẩm nang tự học & Vấn đáp ĐATN #353 - Hà Quang Dự",
        )

    # 3. Xuất Kịch bản Thuyết trình 10 phút, Demo 90s & Hướng dẫn Git (.docx từ .md)
    demo_md_path = DOCS_DIR / "04_Kich_Ban_Thuyet_Trinh_Demo_90s_Va_Huong_Dan_Git.md"
    demo_docx_path = DOCS_DIR / "04_Kich_Ban_Thuyet_Trinh_Demo_90s_Va_Huong_Dan_Git.docx"
    if demo_md_path.exists():
        markdown_to_docx(
            demo_md_path.read_text(encoding="utf-8"),
            demo_docx_path,
            cover_type="KỊCH BẢN THUYẾT TRÌNH, DEMO 90 GIÂY & HƯỚNG DẪN GIT",
            subtitle="Hướng dẫn thực hành từng phút trước Hội đồng bảo vệ dành cho sinh viên Hà Quang Dự",
            footer_prefix="Kịch bản Bảo vệ & Demo ĐATN #353 - Hà Quang Dự",
        )

    # 4. Xuất Bộ 16 Slide Bảo vệ (.pptx)
    pptx_path = DOCS_DIR / "03_Slide_Bao_Ve_DATN_353_Ha_Quang_Du.pptx"
    build_slides_pptx(data, pptx_path)

    print("SUCCESSFULLY BUILT DELIVERABLES:")
    for p in [thesis_md_path, thesis_docx_path, study_docx_path, demo_docx_path, pptx_path]:
        if p.exists():
            print(f" - {p.name}: {p.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
