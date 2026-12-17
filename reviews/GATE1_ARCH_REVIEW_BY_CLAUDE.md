# Cổng G1: Kiểm toán kiến trúc, CSDL DuckDB và hợp đồng API

**Đồ án #353** · Hà Quang Dự (MSSV 1771020159, CNTT 17-12) · GVHD: ThS. Lê Thái Bảo
**Người kiểm:** Claude Research · **Ngày:** 17/12/2026
**Đối chiếu với:** Đề cương `De_Cuong_23_DATN_2026/353_1771020159_Ha_Quang_Du_De_Cuong_DATN.docx` và `ARCHITECTURE_AND_STAGE_GATES.md`

---

## 0. Kết luận

**Đạt cổng G1.** Ứng dụng Web chạy bằng một lệnh, dùng đúng mô hình LightGBM Tweedie và TreeSHAP thật của GPT Research, 87/87 test backend đều xanh.

Ba điều cần nhớ trước khi đưa số liệu vào quyển báo cáo (chi tiết ở Mục 8):

1. **Tồn kho an toàn đang bị tính lớn quá mức** do một lỗi công thức trong `ml_pipeline/inventory_policy.py`. Cần sửa trước khi chốt bảng kế hoạch nhập hàng.
2. **Giá trị SHAP gốc nằm trên thang log**, không phải đơn vị sản phẩm. Web đã quy đổi; quyển báo cáo phải viết đúng như vậy.
3. **What-If không phải kết luận nhân quả.** Ví dụ bật/tắt khuyến mãi chỉ cho biết mô hình phản ứng thế nào, không chứng minh khuyến mãi làm tăng bán.

---

## 1. Chạy thử trong 1 phút

Mở PowerShell tại thư mục dự án:

```powershell
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

- Giao diện: http://127.0.0.1:8000
- Tài liệu API (Swagger, thử từng API ngay trên trình duyệt): http://127.0.0.1:8000/docs
- Chạy test backend: `.venv\Scripts\python.exe -m pytest backend/test_backend_api.py -v`
- Chỉ khi sửa giao diện mới cần build lại: `cd frontend; npm install; npm run build`

---

## 2. Kiểm toán CSDL `data/retail_forecast.duckdb`

SHA-256 tại thời điểm kiểm: `fce73bea53f18c41d5824377a8bff0e6a7df10a8eef73162184e4a6c626b52b7`

| Hạng mục | Kỳ vọng | Thực tế đo được | Kết quả |
| :--- | :--- | :--- | :---: |
| Số dòng `daily_sales` | 131.040 | 131.040 (32 cột) | ✓ |
| Số mã trong `sku_catalog` | 120 | 120 | ✓ |
| Số ngày mỗi chuỗi | 1.092 | 1.092 ngày cho cả 120 chuỗi | ✓ |
| Khoảng thời gian | 3 năm gần cuối M5 | 27/05/2013 đến 22/05/2016 | ✓ |
| Cửa hàng / mặt hàng | nhiều điểm bán | 6 cửa hàng, 112 mặt hàng | ✓ |
| Cân bằng 4 nhóm nhu cầu | 4 nhóm | 30 mã mỗi nhóm (Smooth, Erratic, Intermittent, Lumpy) | ✓ |
| Dòng trùng | 0 | 0 | ✓ |
| Ô thiếu (null) | 0 | 0 | ✓ |
| Doanh số âm | 0 | 0 (min 0, max 207, trung bình 3,105) | ✓ |
| Tỷ lệ ngày không bán | đặc trưng bán lẻ | 36,108% | ✓ |
| Chỉ mục truy vấn | `idx_sales_sku_date` | có | ✓ |
| Quy mô theo Đề cương | 50.000 đến 200.000 dòng | 131.040 | ✓ |

**Quy tắc truy cập:** backend luôn mở DuckDB với `read_only=True` và đóng kết nối ngay sau mỗi truy vấn, nên không giữ khóa tệp khi Web đang chạy.

**Ghi chú:** `price_discount_pct` chạy từ 0 đến 98,24%. Đây là mức giảm so với giá tham chiếu suy ra từ dữ liệu, M5 không có cột "chương trình khuyến mãi" thật. Khi bảo vệ nên gọi là *tín hiệu giảm giá*, không gọi là *chiến dịch khuyến mãi*.

---

## 3. Hợp đồng ghép nối: `backend/` với `ml_pipeline/` và `artifacts/`

```mermaid
flowchart LR
    subgraph DL["Dữ liệu"]
        DB[("retail_forecast.duckdb<br/>read_only")]
        PQ["m5_panel_131k.parquet"]
    end
    subgraph ML["ml_pipeline (GPT)"]
        INF["ForecastExplainService<br/>forecast_sku()<br/>forecast_custom_csv()"]
    end
    subgraph AR["artifacts (GPT)"]
        MD["models/*.joblib"]
        JS["metrics, shap,<br/>inventory *.json"]
    end
    subgraph BE["backend (Claude)"]
        AD["service_adapter.py<br/>kiểm tra đầu vào<br/>quy đổi SHAP ra sản phẩm"]
        API["main.py<br/>REST API"]
    end
    FE["frontend/dist<br/>React + ECharts"]

    PQ --> INF
    MD --> INF
    INF --> AD
    JS --> AD
    DB --> AD
    AD --> API
    API --> FE
```

### 3.1. Ai cung cấp gì

| Backend cần | Lấy từ | Backend làm gì thêm |
| :--- | :--- | :--- |
| Dự báo P10, P50, P90 từng ngày | `ForecastExplainService.forecast_sku()` | Kiểm tra mã, tầm nhìn (7/14/28), kiểu dữ liệu |
| SHAP cục bộ 27 đặc trưng | cùng hàm trên (`local_shap`) | Quy đổi từ thang log sang số sản phẩm (xem 3.2), tách top 5 tăng / top 5 giảm, viết câu giải thích tiếng Việt |
| Tồn kho an toàn, điểm đặt lại, lượng nhập | `inventory_policy.plan()` | Giữ nguyên số của `plan()`, không tự sửa |
| Bảng backtest, sai số theo nhóm | `artifacts/metrics/backtest_summary.json` | Chỉ đọc và định dạng |
| SHAP toàn cục, độ ổn định | `artifacts/shap/global_shap_summary.json` | Chỉ đọc và định dạng |
| Lịch sử, danh mục, bộ lọc | DuckDB (chỉ đọc) | Lọc theo cửa hàng, ngành, nhóm nhu cầu, trạng thái |
| CSV doanh nghiệp | `forecast_custom_csv()` | Làm sạch và báo cáo chất lượng dữ liệu **trước khi** gọi mô hình |

### 3.2. Quy đổi SHAP từ thang log sang số sản phẩm

LightGBM Tweedie dùng liên kết log, nên TreeSHAP cộng lại ra `ln(dự báo)`:

```text
ln(dự báo) = base + φ1 + φ2 + ... + φ27
```

Người quản lý kho không đọc được "lag_7 = +0,31". Backend chia phần chênh lệch ra số sản phẩm bằng phương pháp LMDI (trung bình logarit):

```text
L        = (dự báo - e^base) / (ln(dự báo) - base)
ảnh hưởng_i (sản phẩm) = L × φ_i

Tính chất:  e^base + Σ ảnh hưởng_i = dự báo      (khớp chính xác, không dư)
```

Đây là **một cách phân bổ để hiển thị**. Trong quyển báo cáo nên ghi rõ: giá trị SHAP gốc trên thang log, biểu đồ Web trình bày phần đóng góp đã quy đổi ra sản phẩm.

### 3.3. Khi thiếu mô hình hoặc artifact

- `GET /api/health` cho biết từng tệp có hay thiếu và đang chạy chế độ `ml` hay `fallback`.
- Thiếu mô hình: backend trả dự báo thống kê dự phòng, có `engine = "fallback"` và giao diện hiện cảnh báo vàng. Số dự phòng không bao giờ được trình bày như kết quả LightGBM.
- GPT chạy lại và ghi artifact mới: backend tự nạp lại.
- Nút huấn luyện lại trên Web ghi vào `backend/.retrain_runs/latest/`, **không ghi đè** `artifacts/` chính thức.

---

## 4. Đối chiếu Đề cương

### 4.1. Hai vai trò người dùng (Mục 4.2)

| Đề cương yêu cầu | Nằm ở đâu trên Web | Kết quả |
| :--- | :--- | :---: |
| **Quản lý kinh doanh / Kho** | | |
| Lọc dự báo theo cửa hàng, nhóm hàng | Thanh bộ lọc đầu trang | ✓ |
| Dự báo 7 đến 28 ngày theo mã hàng, điểm bán | Nút chọn 7 / 14 / 28 ngày + biểu đồ dự báo | ✓ |
| Giải thích nguyên nhân tăng giảm (Waterfall) | Khối "Vì sao mô hình dự báo con số này?" | ✓ |
| Hiển thị khoảng sai số lịch sử | Dải P10 đến P90 + sai số tập kiểm thử của nhóm nhu cầu chứa mã đang xem | ✓ |
| Bảng gợi ý lượng nhập theo tồn kho hiện tại | Bảng kế hoạch nhập hàng + bảng What-If | ✓ |
| Xuất kế hoạch nhập hàng | Nút xuất CSV (theo đúng bộ lọc đang chọn) | ✓ |
| **Chuyên viên phân tích / Quản trị dữ liệu** | | |
| Nạp dữ liệu mới, kiểm tra chất lượng | Tab "Tải CSV" | ✓ |
| Kích hoạt huấn luyện lại | Tab so sánh mô hình, mục "Huấn luyện lại mô hình" | ✓ |
| Theo dõi độ trôi sai số mô hình | Tab so sánh mô hình, biểu đồ sai số qua 4 cửa sổ thời gian | ✓ |
| Giải thích toàn cục (Importance, Beeswarm) | Tab SHAP toàn cục | ✓ |

### 4.2. Năm tiêu chí đánh giá (Mục 8)

| Tiêu chí | Ngưỡng | Bằng chứng | Kết quả |
| :--- | :--- | :--- | :---: |
| 1. Không rò rỉ dữ liệu tương lai | 100% | Thuộc phạm vi `ml_pipeline/`, kiểm độc lập ở cổng G2 | chờ G2 |
| 2. Giảm sai số so với Seasonal Naive | WAPE hoặc RMSE giảm ≥ 10% | WAPE 79,65 → 64,34 (giảm 19,2%); RMSE 4,705 → 3,709 (giảm 21,2%), tập Fold_4_Holdout | ✓ |
| 3. SHAP toàn cục + cục bộ, nhãn tiếng Việt | có cả hai, top 5 tăng/giảm | Đã xem trực tiếp trên trình duyệt | ✓ |
| 4. Độ trễ dự báo + SHAP cục bộ | p95 ≤ 2,0 giây, N = 100 lượt lặp lại | N = 100 lượt, mã `FOODS_1_004__TX_2`, 28 ngày: trung vị 51,1 ms, **p95 58,7 ms**, lớn nhất 106,4 ms, 0 lỗi | ✓ |
| 5. Nối dự báo với tồn kho và lead time | xuất danh sách cần nhập | Bảng kế hoạch + xuất CSV | ✓ (xem lỗi 8.1) |

Số đo ở tiêu chí 4 là thời gian gọi API trên máy chạy Web (localhost), chưa gồm thời gian trình duyệt vẽ biểu đồ và độ trễ mạng.

---

## 5. Thiết kế API

Tất cả trả JSON (trừ tệp CSV), thông báo lỗi bằng tiếng Việt.

| # | Phương thức và đường dẫn | Tham số chính | Trả về | Vai trò |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `GET /api/health` | không | Trạng thái DB, mô hình, từng artifact, giao diện | Chung |
| 2 | `GET /api/overview` | `horizon` | KPI toàn danh mục, thông tin mô hình | Chung |
| 3 | `GET /api/catalog` | `store_id`, `cat_id`, `demand_regime`, `status`, `q`, `horizon` | Danh sách mã + các lựa chọn cho bộ lọc | Quản lý |
| 4 | `POST /api/forecast-explain` | JSON, xem bên dưới | Lịch sử 90 ngày, dự báo P10/P50/P90, kế hoạch tồn kho, SHAP, sai số lịch sử, thời gian xử lý | Quản lý |
| 5 | `GET /api/replenishment-plan` | như bộ lọc ở #3 | Bảng kế hoạch nhập hàng + tổng hợp KPI | Quản lý |
| 6 | `GET /api/replenishment-plan/export-csv` | như #5 + `delimiter=comma\|semicolon` | Tệp CSV tiêu đề tiếng Việt, mở được bằng Excel | Quản lý |
| 7 | `GET /api/analytics/backtest` | không | Chỉ số theo mô hình, cửa sổ, nhóm nhu cầu, ca lỗi | Phân tích |
| 8 | `GET /api/analytics/global-shap` | không | Tầm quan trọng, beeswarm, độ ổn định, VIF | Phân tích |
| 9 | `POST /api/upload-csv-forecast` | multipart `file` (tối đa 10 MB) + `horizon` | Báo cáo chất lượng dữ liệu + dự báo + SHAP từng mã | Phân tích |
| 10 | `GET /api/sample-csv` | không | Tệp CSV mẫu | Phân tích |
| 11 | `POST /api/admin/retrain` | không | `202` bắt đầu chạy nền | Phân tích |
| 12 | `GET /api/admin/retrain` | không | Trạng thái, thời gian chạy, so số mới với số chính thức | Phân tích |

**Ví dụ yêu cầu cho #4:**

```json
{
  "sku_store_id": "FOODS_1_004__TX_2",
  "horizon": 14,
  "current_stock": 40,
  "lead_time_days": 7,
  "service_level": 0.95,
  "price_change_pct": -10,
  "force_promo": null
}
```

Chỉ `sku_store_id` là bắt buộc. `horizon` mặc định 14; các trường còn lại bỏ trống thì lấy giá trị trong danh mục.

**Quy ước lỗi:**

| Mã | Khi nào |
| :-: | :--- |
| 404 | Không tìm thấy mã hàng |
| 409 | Đang có một lần huấn luyện lại chạy dở |
| 413 | Tệp CSV vượt 10 MB |
| 422 | Sai tham số (ví dụ `horizon = 10`, `service_level = 2`) hoặc CSV không đạt kiểm tra |

**Ranh giới bảo mật:** đây là bản demo chạy trên `127.0.0.1`, chưa có đăng nhập. Việc chuyển vai trò trên giao diện là chuyển màn hình, không phải phân quyền. Nếu đưa lên mạng thì phải thêm xác thực, trước hết cho `/api/admin/retrain`.

---

## 6. Bố cục Dashboard tiếng Việt

### 6.1. Vai trò Quản lý Kho & Kinh doanh (`#quan-ly`)

Đọc từ trên xuống theo đúng thứ tự một người quản lý suy nghĩ: *tình hình chung → mã này bán bao nhiêu → vì sao → nhập bao nhiêu*.

```text
┌────────────────────────────────────────────────────────────────┐
│ Dự báo nhu cầu & XAI             [ Quản lý kho | Phân tích ]   │
├────────────────────────────────────────────────────────────────┤
│ Cửa hàng ▾  Ngành ▾  Nhóm nhu cầu ▾  Trạng thái ▾  Mã ▾        │
│                                      [ 7 | 14 | 28 ngày ]      │
├──────────────┬──────────────┬──────────────┬───────────────────┤
│ Nhu cầu      │ Mã cần       │ Lượng nhập   │ Sai số mô hình    │
│ dự báo       │ nhập hàng    │ gợi ý        │ và tốc độ XAI     │
├──────────────┴──────────────┴───────┬──────┴───────────────────┤
│ DỰ BÁO MÃ ĐANG CHỌN                 │ THỬ KỊCH BẢN (What-If)   │
│                                     │  Tồn kho hiện tại  ──●── │
│  lịch sử 90 ngày  ┊  dự báo         │  Chờ hàng (ngày)   ─●─── │
│      ╱╲    ╱╲     ┊  ░░ P10-P90 ░░  │  Mức phục vụ   90/95/99% │
│  ╱╲╱  ╲╱╲╱  ╲╱╲   ┊  ── P50 ──      │  Thay đổi giá      ──●── │
│                   ┊                 │  → Tồn kho an toàn       │
│                                     │  → Lượng nên nhập        │
├─────────────────────────────────────┴──────────────────────────┤
│ VÌ SAO MÔ HÌNH DỰ BÁO CON SỐ NÀY?                              │
│  Câu giải thích bằng tiếng Việt                                │
│  Mức nền ▓▓▓▓ → +yếu tố A ▓▓ → -yếu tố B ▓ → ... → Dự báo ▓▓▓▓ │
│  [ Top 5 đẩy tăng ]  [ Top 5 kéo giảm ]  [ Bảng 27 yếu tố ]    │
│  Sai số lịch sử của nhóm nhu cầu này                           │
├────────────────────────────────────────────────────────────────┤
│ KẾ HOẠCH NHẬP HÀNG                               [ Xuất CSV ]  │
│  Mã | Trạng thái | Tồn | Dự báo | An toàn | Đặt lại | Nên nhập │
│  (bấm một dòng để xem biểu đồ và giải thích của mã đó)         │
└────────────────────────────────────────────────────────────────┘
```

Trạng thái luôn hiện bằng **biểu tượng + chữ + màu**, không chỉ bằng màu: Cần nhập gấp, Sắp phải nhập, Đủ hàng, Dư hàng.

### 6.2. Vai trò Chuyên viên Phân tích (`#phan-tich/<tab>`)

```text
┌────────────────────────────────────────────────────────────────┐
│ [Mô hình] [Nhóm hàng] [Ca lỗi] [SHAP] [Tải CSV] [Sổ tay]       │
└────────────────────────────────────────────────────────────────┘
   │          │           │        │       │         │
   │          │           │        │       │         └ 8 thẻ công thức để ôn vấn đáp
   │          │           │        │       └ tải tệp → kiểm tra chất lượng → dự báo + SHAP
   │          │           │        └ tầm quan trọng + beeswarm + độ ổn định + VIF
   │          │           └ 5 ca dự báo sai nặng nhất, kèm cách đọc
   │          └ bảng nhiệt sai số: mô hình × 4 nhóm nhu cầu
   └ so sánh mô hình + độ trôi sai số qua 4 cửa sổ + nút Huấn luyện lại
```

---

## 7. Những gì đã chạy để kiểm chứng

| Việc kiểm | Cách làm | Kết quả |
| :--- | :--- | :--- |
| Test backend | `pytest backend/test_backend_api.py` | **87 passed**, 1 cảnh báo thư viện (Starlette), 15,4 giây |
| Build giao diện | `npm run build` (Vite 6.4.6) | Thành công, ra `frontend/dist` |
| Trang `/` phục vụ bản build | test `test_real_build_is_served` + mở trình duyệt | Đạt |
| Vai trò Quản lý | Lọc `TX_2`, đổi 14 → 28 ngày, kéo What-If, bấm dòng trong bảng, xuất CSV | KPI và bảng cập nhật; CSV ra 23 dòng đúng bộ lọc |
| What-If | Mức phục vụ 95% → 99% | Tồn an toàn 97 → 137, lượng nhập 356 → 396 |
| Vai trò Phân tích | Mở cả 6 tab, tải tệp CSV mẫu (900 dòng, 5 mã) | Đủ 6 tab hiển thị; 5/5 mã có dự báo và SHAP |
| Huấn luyện lại | Bấm nút trên Web, chạy thật | 114,3 giây; WAPE 64,3368, RMSE 3,7090, MAE 2,0528, **trùng số chính thức** |
| Không đụng tệp chính thức | So SHA-256 `artifacts/`, `data/` (trừ `raw_m5`), `ml_pipeline/` (trừ `__pycache__`) trước và sau khi huấn luyện lại | Không tệp nào thay đổi |
| Độ trễ, toàn danh mục | 240 lượt `POST /api/forecast-explain` (120 mã × 7 và 28 ngày) | Trung vị 51 ms, p95 58 ms, lớn nhất 64 ms |

---

## 8. Phát hiện và việc cần xử lý

Claude không sửa `ml_pipeline/` và `artifacts/` (ngoài phạm vi ghi). Các mục dưới đây giao đúng chủ sở hữu.

### 8.1. [Ưu tiên 1, GPT] Tồn kho an toàn bị phóng đại theo √h

`ml_pipeline/inventory_policy.py:9` hiện viết:

```python
sigma=max(0,(sum(p90)-sum(p10))/(2*1.28155))*math.sqrt(max(lt,1)/max(h,1))
```

`sum(p90) - sum(p10)` là tổng độ rộng của `h` ngày, tức xấp xỉ `h × σ_ngày`. Nhân tiếp với `√(lt/h)` cho ra `σ_ngày × √(h × lt)`, trong khi công thức chuẩn là `σ_ngày × √lt`.

**Dấu hiệu dễ thấy khi bảo vệ:** tồn kho an toàn dùng để chống thiếu hàng *trong lúc chờ giao*, nên nó không nên lớn lên chỉ vì ta chọn xem dự báo dài hơn. Vậy mà trên Web nó tăng gấp đôi khi bấm từ 7 sang 28 ngày (mã `FOODS_1_004`: 53 → 75 → 106). Hội đồng hỏi câu này là khó trả lời.

**Đề xuất sửa:**

```python
sigma_ngay = max(0, sum(p90) - sum(p10)) / (2 * 1.28155 * max(h, 1))
sigma = sigma_ngay * math.sqrt(max(lt, 1))
```

Tác động đo trên cả 120 mã, mức phục vụ 95%:

| Tầm nhìn | Tồn an toàn TB (hiện tại) | Tồn an toàn TB (sau sửa) | Gấp / Sắp / Ổn (hiện tại) | Gấp / Sắp / Ổn (sau sửa) |
| :--- | ---: | ---: | :---: | :---: |
| 7 ngày | 25,7 | 10,0 | 53 / 55 / 12 | 53 / 35 / 32 |
| 14 ngày | 36,1 | 10,1 | 54 / 57 / 9 | 54 / 34 / 32 |
| 28 ngày | 51,1 | 10,1 | 55 / 64 / 1 | 55 / 33 / 32 |

Sau khi sửa cần chạy lại `run_all` để `replenishment_plan_28d.json` khớp. Web không cần sửa gì.

### 8.2. [Ưu tiên 1, GPT + Gemini] Cách viết về SHAP trong quyển báo cáo

`local_shap.predicted_value` mà `inference_service` trả ra là `base + Σφ`, tức **`ln` của dự báo**. Không được ghi giá trị này hoặc từng φ kèm đơn vị "sản phẩm". Cách quy đổi Web đang dùng ở Mục 3.2.

### 8.3. [Ưu tiên 2, GPT] Ngày lễ và SNAP tương lai bị đặt bằng 0 khi suy luận

`ml_pipeline/inference_service.py:22` tạo khung tương lai với `is_holiday_event = 0` và `snap_state_day = 0`, trong khi backtest dùng lịch thật. Sai số backtest vì vậy có thể lạc quan hơn chất lượng dự báo thật trên Web vào tuần có lễ. Chọn một trong hai: truyền lịch tương lai đã biết vào, hoặc ghi rõ vào phần giới hạn ở Chương 5.

### 8.4. [Ưu tiên 2, Gemini] What-If giá và khuyến mãi không phải quan hệ nhân quả

Đo trên một mã: giá +10% không đổi dự báo; giá −10% cho 113,76 và −30% cho 116,89 (gốc 106,53); ép bật khuyến mãi cho 108,82. Mô hình học tương quan từ dữ liệu quan sát. Kịch bản demo và slide nên nói "mô hình phản ứng như sau", tránh nói "giảm giá 10% sẽ bán thêm X sản phẩm".

### 8.5. [Ưu tiên 2, Gemini] Đề cương yêu cầu Git, dự án chưa là kho Git

Mục 5.2, 7 và 9 của Đề cương yêu cầu mã nguồn trên Git/GitHub và đẩy hằng tuần. Thư mục dự án hiện chưa có `.git`. Ngoài ra Mục 7 còn cần README hướng dẫn cài đặt và video demo.

### 8.6. [Ưu tiên 2, Gemini] Trình bày trung thực: Tweedie không thắng ở mọi nhóm

| Nhóm nhu cầu | WAPE LightGBM Tweedie | Mô hình tốt nhất của nhóm |
| :--- | ---: | :--- |
| Smooth (bán đều) | 48,02 | LightGBM Tweedie |
| Erratic (bán thất thường) | 70,88 | XGBoost, 69,67 |
| Intermittent (bán ngắt quãng) | 74,55 | ETS, 66,49 |
| Lumpy (ngắt quãng và thất thường) | 68,70 | LightGBM L2, 68,46 |

Toàn danh mục, LightGBM L2 có WAPE 64,289, nhỉnh hơn Tweedie (64,337) một chút. Câu "Tweedie là mô hình tốt nhất" cần đi kèm tiêu chí và tập dùng để chọn. Trong mã, mô hình được chọn trên 3 cửa sổ validation, không phải trên holdout; câu chữ trong `GATE1_DATA_REVIEW_BY_GPT.md` và quyển báo cáo nên thống nhất theo mã.

### 8.7. [Ưu tiên 3] Các điểm nhỏ

- **GPT:** `forecast_custom_csv` tự gán nhóm `Smooth` khi thiếu cột, bỏ qua im lặng mã dưới 29 dòng, và cố định tồn kho 0 / lead time 7. Web đã kiểm và cảnh báo trước, nhưng ai gọi thẳng hàm sẽ không thấy.
- **GPT:** vài cảnh báo API pandas sắp bỏ ở `features.py:62`, `features.py:65`, `inference_service.py:26`.
- **Gemini:** `ARCHITECTURE_AND_STAGE_GATES.md:27` ghi dữ liệu bắt đầu 26/05/2013, thực tế là 27/05/2013.
- **Claude:** `npm audit` báo 1 cảnh báo mức trung bình ở gói frontend, chưa xử lý. Không chặn bản demo chạy trên máy cá nhân.
