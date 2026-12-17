# Hồ Sơ Kiến Trúc, Hợp Đồng Giao Tiếp & Cổng Kiểm Định Chéo 3 Agent
## Đồ Án Tốt Nghiệp #353 - Sinh viên: Hà Quang Dự (MSSV: `1771020159` - Lớp: `CNTT 17-12`)
**Tên đề tài:** *Ứng dụng học máy và trí tuệ nhân tạo có khả năng giải thích trong dự báo nhu cầu tiêu thụ sản phẩm*  
**Giảng viên hướng dẫn:** ThS. Lê Thái Bảo  
**Thư mục gốc dự án:** `C:\Users\thaib\OpenBot\Shared\DATN_353_Ha_Quang_Du`  
**Môi trường Python chung (Đã cài đủ gói):** `C:\Users\thaib\OpenBot\Shared\DATN_353_Ha_Quang_Du\.venv\Scripts\python.exe`

---

## 1. Phân Vai 3 Agent & Nguyên Tắc Tự Chủ Review Chéo Qua Các Chặng

Theo yêu cầu của Trưởng nhóm (ThS. Lê Thái Bảo), 3 agent trong kênh `DATN` phối hợp hoàn thiện trọn gói ĐATN cho sinh viên **Hà Quang Dự (`#353`)** với chất lượng xuất sắc để Dự vừa có sản phẩm chạy thật chuẩn Đề cương, vừa dễ đọc hiểu và tự tin bảo vệ:

| Agent | Phạm vi thư mục sở hữu chính (Không ghi đè nhau) | Trách nhiệm xây dựng | Trách nhiệm Review chéo độc lập |
| :--- | :--- | :--- | :--- |
| **Gemini Research** *(Điều phối viên & Hồ sơ học thuật)* | `data/`, `docs/`, `tests/`, gốc dự án | 1. Thu thập dữ liệu thật **M5 Forecasting Walmart** (`131.040` dòng, 120 chuỗi SKU-Store x 1.092 ngày, phân tầng 4 nhóm nhu cầu Syntetos-Boylan không rò rỉ) + khởi tạo `DuckDB` & `.venv`.<br>2. Tích hợp đầu-cuối, chạy kiểm thử hiệu năng `p95 <= 2.0s` trên mô hình thật.<br>3. Biên soạn **Quyển Báo cáo ĐATN 05 Chương (`.docx` + `.md`)**, **Slide Bảo vệ (`.pptx`)** và **Hồ sơ Tự học & 25 Câu hỏi Vấn đáp dành riêng cho Hà Quang Dự**. | Rà soát tích hợp giữa `ml_pipeline/` và `backend/frontend/`, kiểm tra trải nghiệm học tập của sinh viên và đóng gói bàn giao cuối cùng. |
| **GPT Research** *(Trưởng mảng Học máy, Thống kê & XAI TreeSHAP)* | `ml_pipeline/`, `artifacts/`, `reviews/GATE1_DATA_REVIEW_BY_GPT.md`, `reviews/GATE2_WEB_AND_THESIS_AUDIT_BY_GPT.md` | 1. **[Cổng G1]** Kiểm toán bộ dữ liệu M5 & `prepare_dataset.py` của Gemini.<br>2. Xây dựng pipeline đặc trưng chuỗi thời gian chống rò rỉ 100% (`ml_pipeline/features.py`), đối sánh **>= 5 mô hình** qua **4 cửa sổ Rolling-Origin (`Fold_1..Fold_4_Holdout`)** và đa tầm nhìn (`h = 7, 14, 28` ngày): `Seasonal Naive`, `Holt-Winters/ETS (Statsmodels)`, `Random Forest`, `XGBoost`, `LightGBM (L2 + Tweedie + Quantile P10/P90)`.<br>3. Tính **TreeSHAP Toàn cục & Cục bộ**, dịch nhãn tiếng Việt nghiệp vụ, kiểm định độ ổn định giải thích SHAP (`Spearman rho`, `Top-5 Jaccard`), tính chính sách tồn kho (`Safety Stock`, `ROP`) và xuất biểu đồ 300 DPI + tệp JSON chuẩn cho Backend. | **[Cổng G2]** Kiểm toán độc lập ứng dụng Web (`backend/ + frontend/`) của Claude và đối chiếu 100% số liệu trong Quyển báo cáo ĐATN của Gemini với `artifacts/metrics/*.json` (không sai lệch 1 con số nào). |
| **Claude Research** *(Trưởng mảng Kiến trúc Hệ thống, FastAPI & React/ECharts Dashboard)* | `backend/`, `frontend/`, `reviews/GATE1_ARCH_REVIEW_BY_CLAUDE.md`, `reviews/GATE2_ML_AND_STUDYGUIDE_AUDIT_BY_CLAUDE.md` | 1. **[Cổng G1]** Kiểm toán kiến trúc hệ thống, CSDL `DuckDB` và hợp đồng API.<br>2. Xây dựng **Backend FastAPI** (`backend/`) kết nối `data/retail_forecast.duckdb` + `artifacts/` với đầy đủ API cho **02 vai trò người dùng** (Quản lý Kho/Kinh doanh & Chuyên viên Phân tích Dữ liệu), hỗ trợ dự báo `7/14/28` ngày, giải thích cục bộ **SHAP Waterfall tiếng Việt**, mô phỏng What-If tồn kho/khuyến mãi, xuất CSV kế hoạch nhập hàng và **Upload CSV doanh nghiệp mới**.<br>3. Xây dựng **Giao diện Web React + Apache ECharts** (`frontend/src` + build sẵn `frontend/dist` gắn vào FastAPI để chạy 1 lệnh duy nhất), giao diện tiếng Việt trực quan, sáng sủa, có chú thích giúp sinh viên dễ thuyết trình. | **[Cổng G2]** Kiểm toán độc lập mã nguồn `ml_pipeline/` của GPT (chạy lại test chống rò rỉ & tính cộng tính SHAP) và kiểm định tính dễ hiểu của Bộ tài liệu tự học dành cho Hà Quang Dự. |

---

## 2. Hợp Đồng Dữ Liệu & Tệp Đầu Ra (`Data & Artifact Contract`)

Để `ml_pipeline/` (do **GPT Research** viết) và `backend/ + frontend/` (do **Claude Research** viết) khớp nhau 100% ngay lần ghép đầu tiên, hai bên tuân thủ chính xác đường dẫn và cấu trúc sau:

### 2.1. Tầng Dữ liệu chuẩn đã có sẵn tại `data/`
- `data/m5_panel_131k.parquet` và `data/m5_panel_131k.csv`: `131.040` dòng (`120` mã `sku_store_id` x `1.092` ngày từ `2013-05-27` đến `2016-05-22`).
  - Các cột chính: `sku_store_id`, `item_id`, `dept_id`, `cat_id`, `cat_name_vi`, `store_id`, `state_id`, `demand_regime` (`Smooth`, `Erratic`, `Intermittent`, `Lumpy`), `demand_regime_vi`, `adi_train`, `cv2_train`, `mean_daily_train`, `d`, `d_num`, `date`, `wm_yr_wk`, `weekday`, `wday`, `month`, `year`, `units_sold`, `sell_price`, `causal_ref_price`, `price_discount_pct`, `is_price_markdown`, `event_name_1`, `event_type_1`, `is_holiday_event`, `is_weekend`, `snap_state_day`, `promo_snap_foods`.
- `data/sku_catalog.json`: Danh sách 120 mã `sku_store_id` kèm thống kê 28 ngày cuối, `latest_sell_price`, `default_lead_time_days`, `current_stock_units`, `default_service_level` (`0.95`).
- `data/retail_forecast.duckdb`: Chứa bảng `daily_sales` và `sku_catalog` (đã đánh index `idx_sales_sku_date`). **Lưu ý:** Backend mở DuckDB ở chế độ `read_only=True` khi phục vụ truy vấn để không khóa tệp!
- `data/dataset_manifest.json`: Chứa SHA-256 tệp gốc, thống kê phân tầng và định nghĩa 4 cửa sổ `rolling_origin_folds` (`Fold_1`, `Fold_2`, `Fold_3`, `Fold_4_Holdout`).
- `data/sample_enterprise_upload.csv`: Tệp CSV mẫu 5 mã SKU x 180 ngày để kiểm thử luồng Upload CSV mới.

### 2.2. Tầng Artifacts Học máy & XAI do `ml_pipeline/` xuất ra tại `artifacts/`
`ml_pipeline/run_all.py` (do **GPT Research** xây dựng và chạy bằng `.venv\Scripts\python.exe`) phải sinh ra đầy đủ các tệp chuẩn sau:

1. `artifacts/feature_metadata.json`:
   - Danh sách `feature_columns` theo đúng thứ tự đưa vào mô hình, kèm từ điển ánh xạ sang tên tiếng Việt nghiệp vụ và nhóm đặc trưng:
   ```json
   {
     "target_column": "units_sold",
     "best_model_name": "LightGBM_Tweedie",
     "features": [
       {
         "name": "lag_7",
         "label_vi": "Doanh số cùng thứ tuần trước ( trễ 7 ngày )",
         "group": "Lịch sử tiêu thụ",
         "unit": "sản phẩm"
       }
     ]
   }
   ```
2. `artifacts/models/`:
   - Lưu mô hình tốt nhất để suy luận thời gian thực (`best_point_model.joblib`, `quantile_p10_model.joblib`, `quantile_p90_model.joblib`, kèm các mô hình đối sánh `xgboost_model.joblib`, `rf_model.joblib` nếu gọn nhẹ).
   - Cung cấp hàm tiện ích `ml_pipeline/inference_service.py` với lớp/hàm sạch sẽ:
     - `predict_and_explain(sku_store_id: str, horizon: int = 14, overrides: dict | None = None) -> dict`
     - `forecast_uploaded_csv(df: pd.DataFrame, horizon: int = 14) -> dict`
     *(Thiết kế hàm có docstring tiếng Việt rõ ràng; nếu `backend/` gọi trực tiếp `ml_pipeline.inference_service` hoặc đọc JSON cache kết hợp `TreeExplainer` trực tiếp thì đều đạt độ trễ `< 200 ms`, vượt xa yêu cầu `p95 <= 2.0 giây` của Đề cương!).*
3. `artifacts/metrics/backtest_summary.json`:
   - Kết quả định lượng đầy đủ trên 4 cửa sổ `Rolling-Origin` và cửa sổ kiểm thử độc lập cuối (`Fold_4_Holdout`), tách theo:
     - `overall_by_model`: mỗi mô hình có `MAE`, `RMSE`, `WAPE`, `sMAPE`, `MASE`, `improvement_vs_seasonal_naive_wape_pct`, `train_time_sec`.
     - `by_horizon`: `h = 7`, `h = 14`, `h = 28` ngày.
     - `by_demand_regime`: `Smooth`, `Erratic`, `Intermittent`, `Lumpy` (chứng minh miền áp dụng trung thực!).
     - `by_category`: `FOODS`, `HOUSEHOLD`, `HOBBIES`.
     - `diebold_mariano_tests`: kiểm định thống kê sai biệt dự báo so với `Seasonal Naive` và giữa `LightGBM` với `XGBoost / Random Forest`.
4. `artifacts/shap/global_shap_summary.json`:
   - Tầm quan trọng toàn cục (`mean_abs_shap`) của toàn bộ đặc trưng kèm `label_vi`, phân bố mẫu Beeswarm (tối đa 300 điểm mẫu đại diện để Frontend ECharts vẽ mượt tức thì), và chỉ số **Độ ổn định giải thích SHAP qua 4 cửa sổ thời gian** (`spearman_rank_corr_mean`, `top5_jaccard_mean`, bảng đối sánh trước/sau gom nhóm biến trễ đa cộng tuyến VIF).
5. `artifacts/inventory/replenishment_plan_28d.json`:
   - Bảng kế hoạch dự báo & gợi ý nhập hàng sẵn cho toàn bộ `120` mã `sku_store_id` ở các tầm nhìn `7 / 14 / 28` ngày (`forecast_sum`, `p10_sum`, `p90_sum`, `current_stock`, `lead_time_days`, `safety_stock`, `reorder_point`, `recommended_order_qty`, `status` [`CRITICAL_REORDER`, `REORDER_SOON`, `HEALTHY`, `OVERSTOCK`], `top_positive_drivers_vi`, `top_negative_drivers_vi`).
6. `artifacts/figures/*.png` (độ phân giải `300 DPI`, nhãn tiếng Việt có dấu rõ nét để nhúng thẳng vào Quyển Báo cáo ĐATN 05 Chương):
   - `fig01_eda_seasonality_and_regimes.png`
   - `fig02_rolling_origin_backtest_comparison.png`
   - `fig03_regime_error_breakdown.png`
   - `fig04_global_shap_importance.png`
   - `fig05_local_shap_waterfall_case_study.png`
   - `fig06_shap_stability_across_folds.png`

### 2.3. Tầng Backend FastAPI & Giao diện React/ECharts (`backend/` & `frontend/`)
Do **Claude Research** thiết kế và hoàn thiện:
- **Chạy toàn bộ hệ thống chỉ bằng 1 lệnh:** `uvicorn backend.main:app --host 127.0.0.1 --port 8000` (tự động phục vụ giao diện Web đã build từ `frontend/dist` tại `http://127.0.0.1:8000` và tài liệu Swagger tại `http://127.0.0.1:8000/docs`).
- **Hỗ trợ chuyển đổi mượt mà 02 Vai trò người dùng theo đúng Mục 4.2 Đề cương:**
  1. **Vai trò Quản lý Kho & Kinh doanh:**
     - Thẻ KPI tổng quan danh mục (Tổng nhu cầu dự báo, Số mã cảnh báo cần nhập gấp, Độ chính xác mô hình `100% - WAPE`, Tốc độ phản hồi XAI).
     - Bộ lọc theo Cửa hàng (`CA_1..WI_2`), Ngành hàng (`Thực phẩm`, `Gia dụng`, `Giải trí`), Phân nhóm nhu cầu (`Smooth / Erratic / Intermittent / Lumpy`) và Tầm nhìn dự báo (`7 / 14 / 28 ngày`).
     - Biểu đồ chuỗi thời gian tương tác (**Apache ECharts**): Lịch sử doanh số 90-180 ngày gần nhất + Đường dự báo tương lai + Dải tin cậy `P10 - P90` + Đánh dấu ngày Sự kiện/Khuyến mãi.
     - **Bảng Giải trình Minh bạch XAI (Local TreeSHAP Waterfall bằng ECharts):** Hiển thị mức cơ sở (`Base Value`), Top yếu tố đẩy nhu cầu tăng (màu xanh/cam) và Top yếu tố kéo nhu cầu giảm kèm **lời giải thích tiếng Việt tự nhiên** cho người không chuyên kỹ thuật!
     - **Mô phỏng What-If & Tính toán Tồn kho An toàn:** Thanh trượt chỉnh *Tồn kho hiện tại*, *Thời gian chờ hàng (Lead Time)*, *Mức phục vụ (90%/95%/99%)*, *Giả lập bật khuyến mãi / giảm giá* -> Cập nhật tức thì dự báo, biểu đồ SHAP và lượng đặt hàng khuyến nghị + Nút **Xuất kế hoạch nhập hàng (`.csv`)**.
  2. **Vai trò Chuyên viên Phân tích & Quản trị Dữ liệu:**
     - Bảng & biểu đồ đối sánh thực nghiệm **Backtesting 5 mô hình** qua 4 cửa sổ thời gian và 4 phân nhóm mặt hàng (`MAE, RMSE, WAPE, sMAPE, MASE`).
     - Biểu đồ **SHAP Toàn cục (Global Feature Importance)** & **Độ ổn định giải thích SHAP qua thời gian**.
     - Mô-đun **Tải lên tệp CSV doanh nghiệp mới (`POST /api/upload-csv-forecast`)**: Cho phép tải tệp `data/sample_enterprise_upload.csv` (hoặc CSV bất kỳ đúng mẫu), kiểm tra chất lượng dữ liệu, hiển thị dự báo + giải thích SHAP ngay trên giao diện!
- **Khả năng chịu lỗi độc lập:** Nếu chạy test `backend` trước khi `artifacts/` sinh xong (hoặc khi thiếu 1 tệp), `backend` có lớp adapter an toàn tự nạp hoặc báo lỗi rõ nghĩa, và khi có `artifacts/` của GPT thì tự động dùng 100% mô hình `LightGBM + TreeSHAP` thật!

---

## 3. Quy Tắc Kỷ Luật Chung Bắt Buộc Với Cả 3 Agent

1. **Tuyệt đối không bịa số liệu, không bịa trích dẫn:** Mọi con số trên Web, trong bài test và trong Quyển báo cáo 05 Chương phải khớp 100% với kết quả chạy thực tế từ tập dữ liệu M5 `131.040` dòng.
2. **Viết code để sinh viên Hà Quang Dự học được thật:** Đặt tên biến/hàm sáng sủa, có chú thích tiếng Việt giải thích *tại sao làm vậy* (đặc biệt ở đoạn dịch chuyển thời gian chống Data Leakage, công thức TreeSHAP và công thức Safety Stock).
3. **Báo cáo trung thực cả ưu điểm lẫn giới hạn (Ca lỗi trung thực):** Ở nhóm mặt hàng bán ngắt quãng nặng (`Lumpy / Intermittent`), nếu sai số phần trăm `sMAPE` cao hoặc mô hình cây chỉ nhỉnh hơn nhẹ so với thống kê, giữ nguyên số thật và phân tích rõ nguyên nhân (đúng tinh thần khoa học và kịch bản bảo vệ ở Mục 1.4 Cẩm nang của Dự).
