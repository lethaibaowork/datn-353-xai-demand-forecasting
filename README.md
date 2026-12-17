# ĐATN #353: Ứng dụng Học máy và Trí tuệ nhân tạo có khả năng giải thích (XAI) trong dự báo nhu cầu tiêu thụ sản phẩm

> **Khoa Công nghệ thông tin - Trường Đại học Đại Nam (Khóa K17, Năm học 2026 - 2027)**  
> **Sinh viên thực hiện:** Hà Quang Dự · **MSSV:** `1771020159` · **Lớp:** `CNTT 17-12`  
> **Giảng viên hướng dẫn:** ThS. Lê Thái Bảo

---

## 1. Giới thiệu tổng quan

Hệ thống giải quyết bài toán mâu thuẫn giữa **độ chính xác dự báo** và **tính minh bạch ra quyết định** trong quản trị tồn kho bán lẻ:
- **Dự báo chuỗi thời gian đa tầm nhìn (`7 / 14 / 28 ngày`) không rò rỉ đặc trưng tương lai, chạy Offline 100% trên CPU máy cá nhân:** Huấn luyện và đối sánh khách quan **06 mô hình điểm + 02 mô hình phân vị (`P10 / P90`)** thuộc 3 họ thuật toán (Thống kê `Seasonal Naive 7d` & `Holt-Winters/ETS`, Rừng ngẫu nhiên `Random Forest`, Cây tăng cường `XGBoost`, `LightGBM L2` & `LightGBM Tweedie`) qua **04 cửa sổ thời gian cuốn chiếu (Rolling-Origin Backtesting)** trên bộ dữ liệu thực nghiệm chuẩn quốc tế **M5 Forecasting - Walmart** (`131.040` bản ghi = `120` chuỗi SKU-Cửa hàng × `1.092` ngày, phân tầng cân bằng 4 chế độ nhu cầu Syntetos-Boylan: *Smooth, Erratic, Intermittent, Lumpy*). Toàn bộ mô hình, CSDL nhúng DuckDB, giao diện Web và trang tài liệu `/docs` đều vận hành 100% ngoại tuyến ngay trên máy cá nhân, không cần Internet hay GPU rời.
- **Giải thích minh bạch bằng TreeSHAP Toàn cục & Cục bộ:** Định lượng đóng góp của 27 đặc trưng kỹ thuật, quy đổi chính xác từ thang liên kết logarit (`log-link`) sang đơn vị **sản phẩm** bằng phép phân rã trung bình logarit **LMDI**, dịch sang nhãn nghiệp vụ tiếng Việt dễ hiểu kèm biểu đồ thác nước (**Local Waterfall**) và kiểm định độ ổn định giải thích qua thời gian (`Spearman rho`, `Top-5 Jaccard`, phân tích đa cộng tuyến `VIF`).
- **Ứng dụng Web hỗ trợ quyết định 02 vai trò (`FastAPI` + `DuckDB` + `React` + `Apache ECharts`):**
  1. **Quản lý Kho & Kinh doanh:** Lọc dự báo theo cửa hàng/ngành hàng/nhóm nhu cầu, xem dải bất định `P10 - P90`, đọc bảng giải trình nguyên nhân tăng/giảm bằng tiếng Việt, thử kịch bản **What-If** (tồn kho, thời gian chờ giao hàng *Lead Time*, mức phục vụ `90%/95%/99%`, thay đổi giá/sự kiện) và xuất **Kế hoạch nhập hàng (`.csv` UTF-8 mở trực tiếp trên Excel)**.
  2. **Chuyên viên Phân tích & Quản trị Dữ liệu:** Đối sánh thực nghiệm các mô hình theo cửa sổ thời gian và 4 chế độ nhu cầu, xem **Ca lỗi trung thực**, phân tích **SHAP Toàn cục & Độ ổn định**, tải lên **tệp CSV doanh nghiệp mới** để kiểm định chất lượng & dự báo tức thì, kích hoạt **Huấn luyện lại mô hình** an toàn ở nền và tra cứu **Sổ tay Công thức ôn vấn đáp**.

---

## 2. Khởi chạy nhanh toàn bộ Hệ thống chỉ với 01 lệnh

Dự án đã đóng gói sẵn cơ sở dữ liệu `DuckDB`, các mô hình `LightGBM + TreeSHAP` đã huấn luyện và bản build giao diện tĩnh `frontend/dist` (nếu vừa tải kho từ GitHub về máy tính mới chưa có `.venv`, hãy chạy cài đặt môi trường một lần duy nhất ở Mục 4.1).

Mở **PowerShell** tại thư mục gốc dự án `DATN_353_Ha_Quang_Du` và chạy:

```powershell
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Sau đó mở trình duyệt truy cập:
- **Giao diện Web Dashboard chính (Offline 100%):** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Tài liệu REST API tương tác (Swagger UI tự phục vụ nội bộ không cần Internet):** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## 3. Cấu trúc thư mục dự án

```text
DATN_353_Ha_Quang_Du/
├── data/                        # Tầng dữ liệu chuẩn hóa & CSDL phân tích
│   ├── prepare_dataset.py       # Script chuẩn hóa M5 Walmart & phân tầng Syntetos-Boylan không rò rỉ
│   ├── m5_panel_131k.parquet    # Tập dữ liệu thực nghiệm 131.040 dòng (120 chuỗi x 1.092 ngày)
│   ├── m5_calendar.csv          # Lịch sự kiện, ngày lễ & trợ cấp SNAP (2011-01-29 -> 2016-06-19)
│   ├── sku_catalog.json         # Danh mục 120 mã hàng - cửa hàng & cấu hình tồn kho cơ sở
│   ├── retail_forecast.duckdb   # CSDL DuckDB phục vụ truy vấn tốc độ cao (read_only=True)
│   ├── sample_enterprise_upload.csv # Tệp CSV mẫu (5 mã x 180 ngày) để demo tính năng tải dữ liệu mới
│   └── dataset_manifest.json    # Hồ sơ kiểm chứng SHA-256 và định nghĩa 4 cửa sổ Rolling-Origin
├── ml_pipeline/                 # Tầng Học máy chuỗi thời gian, Thống kê & XAI TreeSHAP
│   ├── features.py              # Trích xuất 27 đặc trưng Direct Multi-Step chống rò rỉ tương lai
│   ├── models_and_backtest.py   # Huấn luyện & Backtesting 4 cửa sổ (Naive, ETS, RF, XGBoost, LightGBM)
│   ├── explain_shap.py          # Tính TreeSHAP toàn cục, độ ổn định qua 4 fold & kiểm định VIF
│   ├── inventory_policy.py      # Công thức Tồn kho an toàn (Safety Stock), Điểm đặt hàng lại (ROP)
│   ├── inference_service.py     # Dịch vụ suy luận thời gian thực (< 20 ms/lượt) cho Web & CSV mới
│   ├── run_all.py               # Script chạy tái lập toàn bộ thực nghiệm và sinh biểu đồ 300 DPI
│   └── test_ml_pipeline.py      # Kiểm thử tự động chống Data Leakage, cộng tính SHAP & độ trễ
├── artifacts/                   # Kết quả mô hình, số liệu JSON & 06 biểu đồ học thuật 300 DPI
│   ├── models/                  # Mô hình đã lưu (.joblib): LightGBM Tweedie, Quantile P10/P90, XGBoost
│   ├── metrics/                 # backtest_summary.json (MAE, RMSE, WAPE, sMAPE, MASE, DM test, Ca lỗi)
│   ├── shap/                    # global_shap_summary.json (Global SHAP, Beeswarm, Spearman/Jaccard, VIF)
│   ├── inventory/               # replenishment_plan_28d.json (Kế hoạch nhập hàng 120 mã ở 7/14/28 ngày)
│   └── figures/                 # fig01..fig06 (.png, 300 DPI, nhãn tiếng Việt chuẩn nhúng báo cáo)
├── backend/                     # Tầng Dịch vụ REST API (FastAPI)
│   ├── main.py                  # Điểm khởi động FastAPI phục vụ 12 API & giao diện tĩnh frontend/dist
│   ├── schemas.py               # Hợp đồng dữ liệu vào/ra kiểm tra chặt bằng Pydantic
│   ├── service_adapter.py       # Kết nối DuckDB + ML, quy đổi LMDI SHAP ra sản phẩm, kiểm định CSV
│   └── test_backend_api.py      # 91 bài kiểm thử tự động toàn diện API, biên lỗi, Swagger offline & hiệu năng
├── frontend/                    # Tầng Giao diện Người dùng (React JavaScript .jsx + Vite + Apache ECharts)
│   ├── src/                     # Mã nguồn giao diện 02 vai trò người dùng có chú thích tiếng Việt
│   └── dist/                    # Bản đóng gói tĩnh phục vụ trực tiếp qua cổng 8000 của FastAPI
├── tests/                       # 90 bài kiểm thử tích hợp đầu-cuối & kiểm toán độc lập cổng G2
├── docs/                        # Trọn bộ Hồ sơ Học thuật, Tự học & Bảo vệ dành cho Hà Quang Dự
│   ├── 01_Bao_Cao_DATN_353_Ha_Quang_Du.docx / .md          # Quyển Báo cáo ĐATN 05 Chương hoàn chỉnh
│   ├── 02_Cam_Nang_Tu_Hoc_Code_Va_30_Cau_Van_Dap_Ha_Quang_Du.docx / .md # Sách tự học code & 30 câu hỏi Hội đồng
│   ├── 03_Slide_Bao_Ve_DATN_353_Ha_Quang_Du.pptx           # Bộ 16 Slide thuyết trình bảo vệ (kèm Speaker Notes)
│   ├── 04_Kich_Ban_Thuyet_Trinh_Demo_90s_Va_Huong_Dan_Git.md # Kịch bản nói từng phút, demo 90s & đẩy GitHub
│   └── build_all_deliverables.py                           # Script tự động đồng bộ số liệu thật vào Word/PPTX
└── reviews/                     # Biên bản kiểm toán chéo qua các chặng của 3 Agent (G1 & G2)
```

---

## 4. Hướng dẫn cài đặt lại từ đầu & Chạy kiểm thử tái lập 100%

### 4.1. Cài đặt môi trường (nếu vừa clone từ GitHub hoặc sang máy tính mới chưa có `.venv`)
```powershell
python -m venv .venv
.venv\Scripts\pip install --upgrade pip
.venv\Scripts\pip install -r requirements.txt
```

### 4.2. Chạy toàn bộ bộ kiểm thử tự động (ML + Backend + Kiểm toán Độc lập)
```powershell
.venv\Scripts\python.exe -m pytest ml_pipeline/ backend/ tests/ -v
```

### 4.3. Huấn luyện lại toàn bộ thực nghiệm 4 cửa sổ & xuất lại biểu đồ 300 DPI (~2 phút)
```powershell
.venv\Scripts\python.exe -m ml_pipeline.run_all
```

### 4.4. Chỉnh sửa giao diện React (chỉ cần khi thay đổi mã trong `frontend/src`)
```powershell
cd frontend
npm install
npm run build
cd ..
```

---

## 5. Lộ trình Đọc hiểu Dự án nhanh nhất cho Sinh viên Hà Quang Dự

Để nắm chắc 100% đồ án trước buổi kiểm tra tiến độ và bảo vệ trước Hội đồng, Dự hãy mở đọc theo đúng thứ tự 3 tệp trong thư mục `docs/`:
1. **`docs/02_Cam_Nang_Tu_Hoc_Code_Va_30_Cau_Van_Dap_Ha_Quang_Du.docx` (hoặc `.md`):** Giải thích bình dân từng khái niệm, dẫn đọc từng tệp code quan trọng và trả lời mẫu 30 câu hỏi phản biện hóc búa nhất.
2. **`docs/04_Kich_Ban_Thuyet_Trinh_Demo_90s_Va_Huong_Dan_Git.md`:** Lời dẫn thuyết trình khớp từng slide và thao tác demo 90 giây trên trình duyệt.
3. **`docs/01_Bao_Cao_DATN_353_Ha_Quang_Du.docx` & `docs/03_Slide_Bao_Ve_DATN_353_Ha_Quang_Du.pptx`:** Toàn văn quyển khóa luận 05 chương và slide bảo vệ đã đồng bộ từng con số với phần mềm.
