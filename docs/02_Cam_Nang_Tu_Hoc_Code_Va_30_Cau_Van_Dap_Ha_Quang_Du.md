# Cẩm Nang Tự Học Mã Nguồn & 30 Câu Hỏi Vấn Đáp Bảo Vệ Đồ Án Tốt Nghiệp
## Đề tài #353: Ứng dụng học máy và trí tuệ nhân tạo có khả năng giải thích trong dự báo nhu cầu tiêu thụ sản phẩm

- **Dành riêng cho sinh viên:** Hà Quang Dự (`MSSV: 1771020159` - Lớp `CNTT 17-12`)
- **Giảng viên hướng dẫn:** ThS. Lê Thái Bảo
- **Khoa Công nghệ thông tin - Trường Đại học Đại Nam (Khóa K17, 2026 - 2027)**

---

## PHẦN A. LỘ TRÌNH 03 NGÀY LÀM CHỦ 100% ĐỒ ÁN (DÀNH CHO HÀ QUANG DỰ)

Tài liệu này được biên soạn để Dự đọc từ đầu đến cuối là hiểu trọn vẹn từng công thức, từng tệp code và tự tin trả lời mọi câu hỏi của Hội đồng bảo vệ mà không cần học thuộc lòng máy móc.

### 1. Bức tranh toàn cảnh đồ án trong 5 câu ngắn gọn

1. **Bài toán thực tế:** Cửa hàng bán lẻ cần biết trước 7, 14 hay 28 ngày tới mỗi mặt hàng bán được bao nhiêu cái để nhập hàng vừa đủ (nhập thừa thì ứ vốn, hỏng hàng; nhập thiếu thì mất khách).
2. **Nút thắt kỹ thuật:** Các mô hình Học máy hiện đại như **LightGBM** dự báo chính xác hơn công thức trung bình truyền thống, nhưng lại là "hộp đen" (chỉ trả ra con số khô khan mà không giải thích lý do), khiến quản lý kho ngần ngại khi ký đơn nhập hàng.
3. **Lời giải của đồ án:** Kết hợp mô hình dự báo chuỗi thời gian **LightGBM Tweedie** (chuyên trị dữ liệu bán lẻ có nhiều ngày không bán được hàng) với kỹ thuật giải thích **TreeSHAP** (chỉ rõ từng yếu tố như sức mua 28 ngày qua, thứ trong tuần, giá bán, ngày lễ cộng thêm hay trừ bớt bao nhiêu sản phẩm vào con số dự báo).
4. **Dữ liệu thực nghiệm chuẩn quốc tế:** Sử dụng tập con phân tầng từ bộ dữ liệu **M5 Forecasting - Walmart** gồm **131.040 dòng** (`120` chuỗi sản phẩm - cửa hàng × `1.092` ngày từ `27/05/2013` đến `22/05/2016`), chia đều vào 4 chế độ nhu cầu thực tế: *Bán đều (Smooth)*, *Bán thất thường (Erratic)*, *Bán ngắt quãng (Intermittent)* và *Ngắt quãng thất thường (Lumpy)*.
5. **Sản phẩm phần mềm hoàn chỉnh chạy Offline 100% ngay trên máy cá nhân:** Hệ thống Web khởi chạy bằng 1 lệnh duy nhất (`FastAPI` + `DuckDB` + `React` + `Apache ECharts`, kể cả trang `/docs` cũng tự phục vụ nội bộ không cần Internet hay card đồ họa GPU rời), phục vụ đúng 02 vai trò người dùng theo Đề cương (*Quản lý kho/kinh doanh* và *Chuyên viên phân tích dữ liệu*), tốc độ phản hồi thực tế **dưới 0,1 giây** (`p95` khoảng `59 - 77 ms` trên CPU laptop, nhanh gấp hơn 25 lần yêu cầu `<= 2,0 giây` của Đề cương).

### 2. Kế hoạch 03 ngày học hiểu sâu từng phần

| Ngày học | Mục tiêu cần nắm chắc | Việc thực hành trực tiếp trên máy của Dự |
| :--- | :--- | :--- |
| **Ngày 1**<br>*(Hiểu dữ liệu & Chống rò rỉ)* | Hiểu vì sao chuỗi thời gian cấm trộn ngẫu nhiên ngày, hiểu 4 nhóm mặt hàng Syntetos-Boylan và 27 đặc trưng đầu vào. | Chạy Web lên cổng `8000`, bấm chuyển qua lại giữa mã hàng bán đều (`Smooth`) và bán ngắt quãng (`Intermittent`); mở đọc tệp `data/prepare_dataset.py` và `ml_pipeline/features.py`. |
| **Ngày 2**<br>*(Hiểu Học máy, SHAP & Tồn kho)* | Hiểu vì sao chọn `LightGBM_Tweedie`, cách quy đổi `SHAP` từ thang logarit ra số sản phẩm bằng `LMDI`, và công thức tồn kho an toàn `Safety Stock`. | Mở đọc `ml_pipeline/models_and_backtest.py`, `ml_pipeline/explain_shap.py`, `ml_pipeline/inventory_policy.py` và tab **Sổ tay công thức** ngay trên giao diện Web. |
| **Ngày 3**<br>*(Làm chủ Web API & Tập vấn đáp)* | Hiểu luồng một cú bấm chuột từ giao diện React gọi xuống API FastAPI, truy vấn DuckDB và vẽ biểu đồ ECharts; tập nói trôi chảy 10 phút bảo vệ. | Mở `http://127.0.0.1:8000/docs` bấm thử API; đọc `backend/main.py`, `backend/service_adapter.py`; tự trả lời 30 câu hỏi ở Phần C tài liệu này. |

---

## PHẦN B. GIẢI PHẪU MÃ NGUỒN TỪNG TẦNG (ĐỌC ĐẾN ĐÂU HIỂU NGAY ĐẾN ĐÓ)

### 1. Tầng Dữ liệu (`data/`)

#### 1.1. Tệp `data/prepare_dataset.py`: Chuẩn hóa dữ liệu M5 Walmart
- **Đầu vào:** Ba tệp gốc của cuộc thi quốc tế M5 Walmart (`sales_train_evaluation.csv`, `calendar.csv`, `sell_prices.csv`).
- **Cách phân loại 4 chế độ nhu cầu (Ma trận Syntetos - Boylan - Croston, 2005):**
  Chỉ dùng dữ liệu huấn luyện trước ngày `31/01/2016` để tính 2 chỉ số cho mỗi mặt hàng:
  - **ADI (Average Demand Interval - Khoảng cách trung bình giữa hai ngày có khách mua):** Nếu trung bình cứ 1,05 ngày có người mua 1 lần thì `ADI = 1,05` (bán thường xuyên). Nếu 3 ngày mới có 1 ngày bán được hàng thì `ADI = 3,0` (bán ngắt quãng). Ngưỡng cắt chuẩn quốc tế là **`ADI = 1,32`**.
  - **CV² (Bình phương hệ số biến thiên kích thước đơn hàng trong những ngày có bán):** Đo xem mỗi lần bán được thì số lượng ổn định hay lúc 1 cái, lúc vọt lên 50 cái. Ngưỡng cắt chuẩn quốc tế là **`CV² = 0,49`**.
  - Kết hợp 2 ngưỡng trên tạo ra đúng **4 nhóm mặt hàng** (mỗi nhóm lấy cân bằng 30 chuỗi = tổng 120 chuỗi):
    1. **Smooth (Bán đều):** `ADI < 1,32` và `CV² < 0,49` (gần như ngày nào cũng bán, chỉ khoảng `14,6%` ngày bằng 0, lượng bán ổn định, dễ dự báo nhất).
    2. **Erratic (Bán thất thường):** `ADI < 1,32` và `CV² >= 0,49` (bán thường xuyên nhưng số lượng nhảy vọt thất thường).
    3. **Intermittent (Bán ngắt quãng):** `ADI >= 1,32` và `CV² < 0,49` (nhiều ngày bán bằng 0, nhưng hễ có khách mua thì lượng mua khá đều).
    4. **Lumpy (Ngắt quãng & thất thường):** `ADI >= 1,32` và `CV² >= 0,49` (vừa nghỉ bán nhiều ngày liên tiếp, vừa có những ngày nổ đơn lớn bất ngờ - nhóm khó nhất trong bán lẻ).
- **Điểm trung thực học thuật cần nhớ:** Khi chọn 120 chuỗi đại diện, script yêu cầu chuỗi có đủ bảng giá niêm yết trong 156 tuần để không bị rỗng giá bán giữa chừng. Trong báo cáo ta ghi rõ đây là *bộ lọc danh mục đang kinh doanh liên tục* (không nhìn trước doanh số bán tương lai).

#### 1.2. Tệp `data/retail_forecast.duckdb` và `data/m5_calendar.csv`
- **DuckDB** là hệ quản trị cơ sở dữ liệu phân tích nhúng gọn trong một tệp duy nhất (`retail_forecast.duckdb`), tốc độ đọc bảng `daily_sales` (`131.040` dòng) chỉ mất vài mili-giây mà không cần cài đặt máy chủ PostgreSQL cồng kềnh. Backend luôn mở ở chế độ **`read_only=True`** để an toàn tuyệt đối khi nhiều truy vấn chạy song song.
- **`m5_calendar.csv`** lưu lịch ngày lễ quốc gia Mỹ và lịch phát trợ cấp mua thực phẩm **SNAP** của 3 bang (`CA, TX, WI`) đến tận ngày `19/06/2016` (tức đủ 28 ngày tương lai sau ngày cuối `22/05/2016` của bảng doanh số).

---

### 2. Tầng Học máy & Giải thích XAI (`ml_pipeline/`)

#### 2.1. Tệp `ml_pipeline/features.py`: Trích xuất 27 đặc trưng không để doanh số hay giá tương lai lọt vào
Đây là tệp quan trọng số 1 khi Hội đồng hỏi về **Data Leakage (Rò rỉ dữ liệu tương lai)**.
- **Chiến lược dự báo trực tiếp đa bước (Direct Multi-Step Forecasting):**
  Giả sử hôm nay là ngày chốt sổ **`origin`** ($t_0 = \text{24/04/2016}$) và bạn cần dự báo một mạch 28 ngày tới ($t_0 + 1, t_0 + 2, \dots, t_0 + 28$):
  - Mọi biến lịch sử tiêu thụ (`lag_7, lag_14, lag_21, lag_28`, trung bình trượt `rolling_mean_7/14/28`, độ lệch chuẩn `rolling_std_7/28`, tỷ lệ ngày có bán `nonzero_rate_28`) và giá bán hiện hành (`sell_price`, `price_discount_pct`) **chỉ được đọc từ lịch sử đã khép sổ $\le t_0$** và giữ cố định tại mốc $t_0$.
  - Điều gì thay đổi theo từng ngày tương lai $d = t_0 + \text{step}$? Đó là biến khoảng cách tầm nhìn **`step`** ($1 \dots 28$), các biến **Lịch ngày đích** (`wday`, `month`, `is_weekend`, sóng điều hòa `week_sin/cos`, `year_sin/cos`) và **Sự kiện lịch đã công bố trước** (`is_holiday_event`, `snap_state_day`).
  - **Vì sao bước tạo đặc trưng này không rò rỉ tương lai?** Vì hàm `make_origin_features()` hoàn toàn bỏ qua cột `units_sold` và `sell_price` của bảng `future`. Trong `test_ml_pipeline.py` và `tests/test_gate2_independent_audit.py`, hệ thống có hàng chục bài kiểm thử tự động cố tình đầu độc doanh số và giá tương lai thành `999.999`, và ma trận đặc trưng `X` sinh ra **không thay đổi dù chỉ một chữ số thập phân**! *(Lưu ý trung thực về khâu chọn mẫu 156 tuần giá: xem Câu 3 bên dưới).*

#### 2.2. Tệp `ml_pipeline/models_and_backtest.py`: Đối sánh 06 mô hình điểm + 02 mô hình phân vị qua 04 cửa sổ thời gian
- **04 cửa sổ Rolling-Origin (`Fold_1`, `Fold_2`, `Fold_3`, `Fold_4_Holdout`):**
  - Ba cửa sổ đầu (`Fold_1..Fold_3`, từ tháng 02/2016 đến 24/04/2016) đóng vai trò **Validation** để chọn khách quan giữa `LightGBM_L2` và `LightGBM_Tweedie`. Trung bình 3 cửa sổ Validation, `LightGBM_Tweedie` đạt WAPE thấp hơn (`66,38%` so với `67,35%`), nên được chọn tự động làm mô hình chính thức.
  - Cửa sổ thứ tư (`Fold_4_Holdout`: `25/04/2016 -> 22/05/2016`, `120` chuỗi × `28` ngày = `3.360` điểm dự báo độc lập) chỉ dùng để đo kết quả báo cáo cuối cùng.
- **Vì sao hàm mất mát Tweedie (`objective='tweedie'`, `p = 1.3`) phù hợp với bán lẻ?**
  - Hàm mất mát bình phương thông thường (`L2 / MSE`) giả định sai số có phân phối chuẩn đối xứng (có thể dự báo ra số âm và bị kéo lệch bởi các ngày bán bằng 0).
  - Trong dữ liệu M5 của đồ án, có tới **36,11% số ngày không bán được sản phẩm nào (`units_sold = 0`)**, còn những ngày bán được thì lệch phải. Phân phối **Tweedie** với số mũ phương sai $1 < p < 2$ ($p = 1,3$, hay phân phối hợp chất Poisson-Gamma) sinh ra đúng một khối xác suất tại điểm `0` và đuôi dương liên tục cho các ngày có bán, đồng thời dùng hàm liên kết logarit (`log-link`) đảm bảo dự báo luôn dương ($\hat{y} = e^{\eta} > 0$).
- **Hai mô hình phân vị `LightGBM_Quantile_P10` và `P90`:**
  - Không dùng để chấm điểm dự báo điểm (nên WAPE của P10/P90 tất nhiên cao hơn P50), mà dùng để tạo **dải dự báo thiết kế 80% (`[P10, P90]`, độ phủ thực tế đo trên `Fold_4_Holdout` đạt `87,6%`)**: khoảng cách giữa `P90` và `P10` cho biết ngày đó rủi ro dao động nhu cầu rộng hay hẹp để tính **Tồn kho an toàn**!

#### 2.3. Tệp `ml_pipeline/explain_shap.py` & Quy đổi LMDI trong `backend/service_adapter.py`
- **TreeSHAP là gì?** Dựa trên lý thuyết trò chơi hợp tác của Lloyd Shapley (Lundberg & Lee, 2017; Lundberg et al., 2020), TreeSHAP tính chính xác mức đóng góp $\phi_i$ của từng đặc trưng thứ $i$ vào kết quả dự báo so với mức nền trung bình $\phi_0$.
- **Điểm tinh tế cực kỳ ăn điểm trước Hội đồng (Quy đổi từ thang log sang số sản phẩm):**
  - Vì `LightGBM_Tweedie` dự báo qua hàm mũ $\hat{y} = \exp(\eta)$, tính chất cộng tính gốc của TreeSHAP nằm trên thang logarit:
    $$\ln(\hat{y}) = \phi_0 + \sum_{i=1}^{27} \phi_i$$
  - Nếu hiển thị nguyên $\phi_i = +0,31$ trên thang log cho thủ kho xem, thủ kho sẽ không hiểu `+0,31` là mấy thùng hàng!
  - Do đó, tầng `backend/service_adapter.py` áp dụng công thức **Phân rã trung bình logarit LMDI** (Ang, 2005):
    $$L(\hat{y}, y_0) = \frac{\hat{y} - y_0}{\ln(\hat{y}) - \ln(y_0)}, \quad \text{với } y_0 = e^{\phi_0}$$
    $$\Delta y_i = L(\hat{y}, y_0) \times \phi_i \quad (\text{đơn vị: sản phẩm})$$
  - Công thức này đảm bảo **khớp tổng tuyệt đối không dư phần trăm lẻ nào**:
    $$y_0 + \sum_{i=1}^{27} \Delta y_i = \hat{y}$$
    Nhờ vậy, biểu đồ Thác nước (Waterfall) trên Web nói rõ bằng tiếng Việt dễ hiểu. Ví dụ thật trên Web với mã `FOODS_1_004__TX_2` vào Thứ Hai `23/05/2016`: *"Mức nền cơ sở 1,68 sản phẩm -> Doanh số TB 28 ngày cộng thêm +2,92 -> TB 7 ngày +0,88 -> TB 14 ngày +0,72 -> Nhóm nhu cầu +0,53 -> Các yếu tố đẩy tăng khác +0,66 -> Thứ Hai đầu tuần kéo giảm -0,32 -> Các yếu tố còn lại -0,11 -> Dự báo cuối cùng = 6,96 sản phẩm"*.

#### 2.4. Tệp `ml_pipeline/inventory_policy.py`: Công thức Tồn kho an toàn không bị phóng đại
Khi biết dự báo từng ngày `p50` và dải phân vị `p10`, `p90` trong `h` ngày tới, cùng tồn kho hiện tại `stock`, thời gian chờ nhà cung cấp giao hàng `L` (`lead_time_days`) và mức phục vụ mong muốn $\alpha$ (mặc định `95%`, tương ứng hệ số phân phối chuẩn $z_{0,95} \approx 1,645$):
1. **Nhu cầu trung bình mỗi ngày:** $\bar{d} = \frac{1}{h} \sum_{t=1}^{h} P_{50, t}$
2. **Độ lệch chuẩn bất định nhu cầu 1 ngày** (ước lượng từ bề rộng trung bình giữa phân vị 90 và phân vị 10, trong đó $z_{0,90} - z_{0,10} = 2 \times 1,28155$):
   $$\hat{\sigma}_{\text{ngày}} = \frac{\max\left(0,\ \sum_{t=1}^{h} P_{90, t} - \sum_{t=1}^{h} P_{10, t}\right)}{2 \times 1,28155 \times h}$$
3. **Tồn kho an toàn trong thời gian chờ hàng $L$ ngày (Safety Stock):**
   $$SS = \left\lceil z_{\alpha} \times \hat{\sigma}_{\text{ngày}} \times \sqrt{L} \right\rceil$$
   *(Lưu ý: $SS$ chỉ phụ thuộc độ biến động ngày $\hat{\sigma}_{\text{ngày}}$, thời gian giao hàng $L$ và mức phục vụ $\alpha$; không bị phình to giả tạo khi người quản lý bấm đổi khung nhìn từ 7 ngày sang 28 ngày!)*
4. **Điểm đặt hàng lại (Reorder Point - ROP):**
   $$ROP = \left\lceil \bar{d} \times L + SS \right\rceil$$
   Khi tồn kho hiện tại $\le ROP$, hệ thống bật cảnh báo cần đặt hàng (`REORDER_SOON`), và nếu tồn kho thấp hơn cả lượng bán trong thời gian chờ hàng ($\text{stock} < \bar{d} \times L$) thì bật cảnh báo đỏ **Cần nhập gấp (`CRITICAL_REORDER`)**.
5. **Lượng đặt hàng khuyến nghị cho chu kỳ $h$ ngày:**
   $$Q_{\text{nhập}} = \max\left(0,\ \left\lceil \bar{d} \times (L + h) + SS - \text{stock} \right\rceil\right)$$

---

### 3. Tầng Dịch vụ Web & Giao diện (`backend/` & `frontend/`)

- **`backend/main.py`:** Khai báo 12 đường dẫn API rõ ràng, có thông báo lỗi tiếng Việt (`404` không thấy mã, `422` sai tham số hoặc CSV lỗi, `409` đang huấn luyện lại, `413` tệp quá 10 MB), tự phục vụ trang tài liệu `/docs` (Swagger UI đóng gói tĩnh cục bộ, rút mạng Wifi vẫn mở được bình thường) và gắn trực tiếp thư mục `frontend/dist` vào đường dẫn gốc `/` để chạy cả Web lẫn API Offline 100% bằng 1 lệnh.
- **`backend/service_adapter.py`:** Cầu nối thông minh nạp mô hình `ForecastExplainService`, quy đổi SHAP ra đơn vị sản phẩm, làm sạch và kiểm định chất lượng dữ liệu CSV doanh nghiệp tải lên (loại bỏ dòng doanh số âm, gộp dòng trùng, điền ngày khuyết với doanh số bằng `0`, coi giá bán `<= 0` là giá khuyết để lấp bằng giá hợp lệ gần nhất và báo cáo rõ mã thiếu lịch sử `< 29` ngày), đồng thời có cơ chế dự phòng an toàn (`fallback`) và huấn luyện lại nền vào thư mục riêng `backend/.retrain_runs/` (chép kèm đủ `m5_calendar.csv`) để không làm hỏng mô hình chính thức.
- **`frontend/src/`:** Giao diện **React (JavaScript, tệp `.jsx`) + Vite** + thư viện đồ thị tương tác **Apache ECharts**, chia tách rành mạch **02 Vai trò người dùng** trên thanh chuyển đổi đầu trang (kèm huy hiệu *"Offline 100% · Chạy trực tiếp trên CPU máy cá nhân"*):
  - **Quản lý kho (`#quan-ly`):** Bộ lọc -> 4 Thẻ KPI -> Biểu đồ lịch sử 90 ngày + Dự báo `Khoảng P10-P90` (có đánh dấu ngày lễ như *30/05 Lễ Tưởng niệm - Memorial Day*) -> Khung **`Nếu… thì… (What-If)`** -> Biểu đồ thác nước SHAP cục bộ tiếng Việt -> Bảng kế hoạch nhập hàng (**`Đề xuất nhập`**) & Xuất Excel CSV.
  - **Chuyên viên Phân tích dữ liệu (`#phan-tich`):** 6 tab chuyên sâu đúng tên trên màn hình: **Đối sánh mô hình · Sai số theo nhóm · Ca lỗi trung thực · SHAP toàn cục & độ ổn định · Thử CSV mới · Sổ tay công thức**.

---

## PHẦN C. BỘ 30 CÂU HỎI & TRẢ LỜI MẪU VẤN ĐÁP HỘI ĐỒNG BẢO VỆ

### Nhóm 1: Dữ liệu chuỗi thời gian & Chống rò rỉ dữ liệu (Câu 1 - 6)

**Câu 1. Vì sao trong đồ án này em không dùng hàm `train_test_split(shuffle=True)` như các bài toán phân loại thông thường?**
> **Trả lời:** Thưa Hội đồng, dữ liệu doanh số bán lẻ là chuỗi thời gian có tính nhân quả một chiều từ quá khứ tới tương lai. Nếu trộn ngẫu nhiên (`shuffle=True`), mô hình sẽ học doanh số của ngày hôm sau để đoán ngày hôm trước, gây rò rỉ dữ liệu tương lai (*Data Leakage*) làm sai số thấp giả tạo nhưng khi chạy thực tế sẽ thất bại. Vì vậy, toàn bộ đồ án của em chia tách chặt theo trục thời gian tuần tự qua 04 cửa sổ cuốn chiếu (*Rolling-Origin*).

**Câu 2. Làm thế nào em chứng minh chắc chắn code sinh đặc trưng của em không bị rò rỉ dữ liệu tương lai khi dự báo xa 28 ngày?**
> **Trả lời:** Em áp dụng chiến lược dự báo trực tiếp đa bước (*Direct Multi-Step*) trong `ml_pipeline/features.py` và viết bài kiểm thử tự động `test_no_future_leakage` trong `test_ml_pipeline.py`. Cụ thể, tại mốc dự báo `origin`, mọi biến trễ (`lag_7..28`) và trung bình trượt (`rolling_mean_7..28`) chỉ lấy từ mảng lịch sử `<= origin`. Khi bài test cố tình sửa doanh số và giá bán của 28 ngày tương lai thành `999.999`, ma trận đặc trưng `X` không hề thay đổi (`assert_frame_equal` đạt 100%).

**Câu 3. Bộ dữ liệu thực nghiệm của em lấy từ đâu, quy mô bao nhiêu và có hoàn toàn sạch rò rỉ từ khâu chọn mẫu không?**
> **Trả lời:** Em sử dụng bộ dữ liệu chuẩn quốc tế **M5 Forecasting - Walmart** (Makridakis và cộng sự, 2022), trích xuất tập con phân tầng gồm `131.040` bản ghi (`120` chuỗi SKU - Cửa hàng tại 6 siêu thị thuộc 3 bang CA, TX, WI trong `1.092` ngày liên tục từ `27/05/2013` đến `22/05/2016`). Việc phân nhóm nhu cầu Syntetos-Boylan và xét tổng sản lượng chọn mẫu chỉ tính trước ngày `31/01/2016` (trước Fold 1). Tuy nhiên, em cũng báo cáo trung thực trong Chương 3 và Chương 5 rằng bộ lọc yêu cầu mặt hàng có đủ 156 tuần giá niêm yết là bộ lọc danh mục còn kinh doanh tới cuối kỳ (*active-catalog filter*), không sử dụng doanh số tương lai nhưng có tính chất lọc mặt hàng không ngừng bán giữa chừng.

**Câu 4. Tại sao em chia 120 mặt hàng thành đúng 4 nhóm `Smooth, Erratic, Intermittent, Lumpy` mỗi nhóm 30 mã?**
> **Trả lời:** Trong thực tế siêu thị, có mặt hàng ngày nào cũng bán đều (như sữa, bánh mì - `Smooth`), nhưng có mặt hàng vài ngày mới bán 1 cái (`Intermittent`) hoặc khách mua dồn theo lô thất thường (`Lumpy`, `Erratic`). Nếu chỉ chọn toàn mặt hàng bán đều thì sai số WAPE rất thấp nhưng thiếu trung thực. Em phân tầng cân bằng 30 chuỗi cho mỗi nhóm theo chuẩn ngưỡng `ADI = 1,32` và `CV² = 0,49` của Syntetos, Boylan & Croston (2005) để kiểm tra thẳng thắn mô hình Học máy mạnh ở đâu và yếu ở đâu.

**Câu 5. Biến `price_discount_pct` (tỷ lệ giảm giá) được tính như thế nào để không nhìn trước giá tương lai?**
> **Trả lời:** M5 không có cột phần trăm khuyến mãi sẵn mà chỉ có giá bán hàng tuần `sell_price`. Nếu lấy giá cao nhất của cả 3 năm làm giá gốc thì vô tình biết trước đợt tăng giá trong tương lai. Vì vậy, trong `prepare_dataset.py`, em dùng hàm `cummax()` (giá đỉnh tích lũy nhân quả tính từ đầu chuỗi tới đúng ngày `t`) làm giá tham chiếu để tính mức giảm giá tại ngày `t`.

**Câu 6. Khi dự báo cho tương lai sau ngày `22/05/2016` trên Web, hệ thống lấy thông tin ngày lễ và ngày trợ cấp SNAP ở đâu?**
> **Trả lời:** Lịch nghỉ lễ quốc gia và lịch phát trợ cấp thực phẩm SNAP của 3 bang tại Mỹ được công bố trước hàng năm. Cờ lễ và SNAP cho các ngày tương lai luôn được hệ thống tra cứu từ bảng `data/m5_calendar.csv` (có lịch chính thức tới `19/06/2016`, gồm lễ Memorial Day `30/05/2016`, chung kết NBA và 10 ngày SNAP mỗi bang); với các ngày vượt ra ngoài phạm vi lịch này thì cờ sự kiện tương lai mặc định bằng `0` (cột `is_holiday_event` hay `snap_state_day` trong tệp CSV tải lên mô tả những ngày lịch sử đã qua). Muốn áp dụng chính xác cho lễ Tết Việt Nam, doanh nghiệp chỉ cần thay bảng lịch sự kiện Việt Nam và kích hoạt huấn luyện lại.

---

### Nhóm 2: Thuật toán Học máy & Kết quả Thực nghiệm (Câu 7 - 13)

**Câu 7. Em đã đối sánh những mô hình nào và mô hình nào đạt kết quả tốt nhất?**
> **Trả lời:** Em đối sánh 06 mô hình dự báo điểm thuộc 3 họ bắt buộc của Đề cương (cùng 02 mô hình phân vị P10/P90):
> 1. Họ thống kê: `Seasonal_Naive_7d` (lấy doanh số cùng thứ tuần trước) và `Statsmodels_ETS_Weekly` (làm trơn hàm mũ Holt-Winters chu kỳ 7 ngày).
> 2. Họ Rừng ngẫu nhiên: `Random_Forest`.
> 3. Họ Cây quyết định tăng cường Gradient Boosting: `XGBoost`, `LightGBM_L2` và `LightGBM_Tweedie`.
> Trên 3 cửa sổ Validation (`Fold_1..Fold_3`), `LightGBM_Tweedie` đạt WAPE trung bình thấp nhất (`66,38%`) nên được chọn làm mô hình triển khai. Trên tập kiểm thử độc lập cuối `Fold_4_Holdout`, `LightGBM_Tweedie` đạt **WAPE = 64,34%**, **RMSE = 3,709**, **MASE = 0,867**, giảm **19,22% WAPE** và **21,18% RMSE** so với `Seasonal_Naive_7d` (vượt xa ngưỡng mục tiêu giảm >= 10% của Đề cương).

**Câu 8. Tại sao trên tập `Fold_4_Holdout` tổng thể, `LightGBM_L2` có WAPE `64,29%` thấp hơn một chút so với `LightGBM_Tweedie` (`64,34%`), nhưng hệ thống vẫn dùng `LightGBM_Tweedie`?**
> **Trả lời:** Đây là nguyên tắc kỷ luật chống chọn mô hình nhìn trước tập Test (*Test-set peeking*). Quy trình chọn mô hình của em khóa cứng chỉ dựa trên điểm trung bình của 3 cửa sổ Validation (`Fold_1, Fold_2, Fold_3`), nơi `LightGBM_Tweedie` thắng ở cả 3 fold (`69,50%`, `65,75%`, `63,88%`). Trên `Fold_4_Holdout`, hai mô hình tương đương sát nút về WAPE (`64,34%` vs `64,29%`), nhưng `LightGBM_Tweedie` lại có chỉ số chuẩn hóa theo chuỗi **MASE tốt hơn đáng kể (`0,867` so với `0,892` của L2)** nhờ xử lý tốt hơn các chuỗi có nhiều ngày bán bằng 0.

**Câu 9. Có phải `LightGBM_Tweedie` thắng ở tất cả mọi nhóm mặt hàng không?**
> **Trả lời:** Dạ không, và đây là phát hiện thực nghiệm rất quan trọng được em phân tích kỹ ở Chương 4. Khi tách theo 4 nhóm nhu cầu Syntetos-Boylan trên `Fold_4_Holdout`:
> - Ở nhóm **Bán đều (`Smooth`)**, `LightGBM_Tweedie` đạt WAPE thấp nhất với **48,02%** (nhỉnh hơn `LightGBM_L2` `48,42%` là `0,40` điểm phần trăm, và vượt xa Naive `64,93%`, ETS `50,22%`).
> - Ở nhóm **Bán thất thường (`Erratic`)**, `XGBoost` nhỉnh nhất (`69,67%`), theo sát là `LightGBM_L2` (`70,52%`) và `Tweedie` (`70,88%`).
> - Ở nhóm **Ngắt quãng & thất thường (`Lumpy`)**, `LightGBM_L2` (`68,46%`), `ETS` (`68,46%`) và `Tweedie` (`68,70%`) ngang ngửa nhau.
> - Riêng ở nhóm **Bán ngắt quãng thuần túy (`Intermittent` - gần 60% số ngày không bán hàng)**, mô hình thống kê `Statsmodels_ETS_Weekly` đạt WAPE tốt nhất (**66,49%**), `Random Forest` theo sát ở mức `67,25%`, còn ba mô hình boosting (`XGBoost`, `LightGBM_L2`, `LightGBM_Tweedie` `74,55%`) có sai số cao hơn rõ. Giả thuyết hợp lý là quá trình tăng cường tuần tự theo phần dư trên chuỗi quá thưa dễ nhạy cảm với nhiễu biến ngoại sinh hơn so với làm trơn mùa vụ bảo thủ hoặc lấy trung bình rừng ngẫu nhiên (em ghi nhận đây là quan sát thực nghiệm để định hướng mô hình lai ở Chương 5).

**Câu 10. Vì sao chỉ số `sMAPE` trong bảng kết quả lại cao quanh mức 90% - 101%, thậm chí cao hơn cả `Seasonal_Naive_7d`?**
> **Trả lời:** Đây là đặc tính toán học nổi tiếng của công thức `sMAPE = 200 * |y - y_hat| / (|y| + |y_hat|)` trên dữ liệu bán lẻ có nhiều ngày bằng 0 (Hyndman & Athanasopoulos, 2021). Khi thực tế ngày đó không bán được cái nào (`y = 0`), nếu `Seasonal Naive` dự báo đúng `0` thì tử số bằng `0`; ngược lại, bất kỳ mô hình hồi quy liên tục nào dự báo một số dương rất nhỏ như `y_hat = 0,2` sản phẩm đều lập tức bị phạt kịch khung `200 * 0,2 / (0 + 0,2) = 200%`! Vì vậy, với dữ liệu có 36,11% số 0 như M5, hai chỉ số phản ánh đúng hiệu quả kinh doanh kho vận là **WAPE** (tổng sai số chia tổng sản lượng) và **MASE** (sai số chuẩn hóa theo Naive từng chuỗi).

**Câu 11. Kiểm định thống kê Diebold-Mariano trong báo cáo nói lên điều gì và có giới hạn gì?**
> **Trả lời:** Kiểm định Diebold-Mariano (1995) so sánh chuỗi chênh lệch sai số tuyệt đối giữa từng mô hình với `Seasonal_Naive_7d` (có hiệu chỉnh tự tương quan Newey-West bậc 6 cho chu kỳ tuần). Giá trị thống kê `DM = -10,03` (`p < 10^-20`) cho thấy mức giảm sai số của `LightGBM_Tweedie` không phải do ngẫu nhiên. Tuy nhiên, em cũng ghi chú rõ giới hạn: vì phép kiểm định tính trên tập bản ghi SKU-ngày gộp có tương quan chéo giữa các mặt hàng cùng cửa hàng, nên `p-value` chỉ mang tính tham khảo củng cố chứ không diễn giải tuyệt đối như chuỗi đơn lẻ độc lập.

**Câu 12. Vì sao hai mô hình `LightGBM_Quantile_P10` và `P90` lại có WAPE âm phần trăm cải thiện so với Naive?**
> **Trả lời:** Vì `P10` được huấn luyện bằng hàm mất mát Pinball Loss ($\alpha = 0,1$) để cố ý dự báo **cận dưới** (90% khả năng thực tế cao hơn nó), còn `P90` ($\alpha = 0,9$) cố ý dự báo **cận trên** (chỉ 10% khả năng vượt quá nó). Chúng không phải dự báo trung tâm như `P50`/Tweedie mà dùng để đo biên độ rủi ro `P90 - P10` phục vụ tính tồn kho an toàn.

**Câu 13. Hãy nêu 1 ca dự báo sai lớn nhất (Ca lỗi trung thực) của hệ thống và giải thích nguyên nhân?**
> **Trả lời:** Ca sai số tuyệt đối lớn nhất trên `Fold_4_Holdout` là mã **`FOODS_3_295__TX_1`** vào ngày Chủ Nhật **`15/05/2016`** (nhóm `Erratic`): thực tế bán vọt lên **87 sản phẩm**, trong khi `LightGBM_Tweedie` dự báo **8,91 sản phẩm** (sai số tuyệt đối `78,09` sản phẩm). Ngày hôm đó không phải lễ quốc gia và không có giảm giá niêm yết, nhưng **là ngày phát trợ cấp SNAP của bang Texas (`snap_state_day = 1`)**. Mô hình có biết cờ SNAP này, nhưng không đoán được quy mô cú nhảy vì từ ngày `13/05/2016` mặt hàng này đã chuyển sang một mặt bằng tiêu thụ cao hơn hẳn (trung bình cả kỳ kiểm thử `16,3` sản phẩm/ngày, với nhiều ngày vọt lên `40, 32, 87, 32`, so với mức chỉ `7,5` sản phẩm/ngày trong 28 ngày trước mốc khóa lịch sử `24/04/2016` - và 3 trong 5 ca sai lớn nhất là chính mã này). Cách khắc phục thực tế khi vận hành là chạy cập nhật dự báo định kỳ hàng tuần để bám kịp mặt bằng mới, kết hợp cận trên `P90` và đệm `Safety Stock`.

---

### Nhóm 3: Trí tuệ nhân tạo giải thích được - TreeSHAP, LMDI & Độ ổn định (Câu 14 - 19)

**Câu 14. TreeSHAP khác gì so với biểu đồ `feature_importances_` mặc định có sẵn trong LightGBM hay Random Forest?**
> **Trả lời:** `feature_importances_` mặc định (đếm số lần chia nhánh hoặc mức giảm phương sai Gain) có 2 nhược điểm lớn: (1) Chỉ cho biết tầm quan trọng chung toàn mô hình chứ **không giải thích được cho từng mã hàng ở một ngày cụ thể** và không cho biết đặc trưng đó làm **tăng hay giảm** nhu cầu; (2) Có thể thiếu tính nhất quán (inconsistent) khi cây thay đổi cấu trúc. Ngược lại, **TreeSHAP** (Lundberg và cộng sự, 2020) tính nghiệm giá trị Shapley chính xác trong thời gian đa thức trên cấu trúc cây, đảm bảo cả tính cộng tính cục bộ (*Local Accuracy*) lẫn tính nhất quán (*Consistency*).

**Câu 15. Trên toàn bộ danh mục 120 mặt hàng, những đặc trưng nào quan trọng nhất theo Global TreeSHAP?**
> **Trả lời:** Theo `global_shap_summary.json` trung bình qua 4 cửa sổ kiểm định, Top 5 đặc trưng có ảnh hưởng toàn cục (`mean |SHAP|`) lớn nhất là:
> 1. `rolling_mean_28` (Doanh số trung bình 28 ngày đã biết): `0,5396`
> 2. `rolling_mean_14` (Doanh số trung bình 14 ngày đã biết): `0,1804`
> 3. `rolling_mean_7` (Doanh số trung bình 7 ngày đã biết): `0,1777`
> 4. `regime_code` (Nhóm chế độ nhu cầu của mặt hàng): `0,1096`
> 5. `rolling_std_28` (Độ biến động doanh số 28 ngày): `0,0916` (tiếp theo sát nút là `wday` - Thứ trong tuần `0,0883` và `nonzero_rate_28` `0,0563`).
> Điều này rất hợp lý về mặt nghiệp vụ bán lẻ: quy mô sức mua nền gần nhất (28, 14, 7 ngày), chế độ bán của mặt hàng và nhịp mua sắm theo thứ trong tuần quyết định phần lớn sản lượng.

**Câu 16. Tại sao giá trị SHAP gốc của `LightGBM_Tweedie` không mang đơn vị sản phẩm, và hệ thống của em đã xử lý thế nào để hiển thị trên Web?**
> **Trả lời:** Vì `LightGBM_Tweedie` dùng hàm liên kết `log`, nên tổng `base_value + sum(shap_values)` bằng `ln(dự báo)` chứ không bằng `dự báo`. Để người quản lý kho đọc hiểu trực tiếp bằng đơn vị **sản phẩm**, trong `backend/service_adapter.py` hệ thống dùng hệ số trung bình logarit **LMDI**: $L = (\hat{y} - e^{\text{base}}) / (\ln \hat{y} - \text{base})$, rồi nhân từng $\phi_i$ với $L$. Phép biến đổi này bảo toàn đúng dấu tăng/giảm, giữ nguyên tỷ lệ đóng góp tương đối giữa 27 đặc trưng và cộng khớp 100% từ mức nền $e^{\text{base}}$ tới con số dự báo $\hat{y}$.

**Câu 17. Hệ số đa cộng tuyến `VIF` là gì và vì sao em lại kiểm tra `VIF` cùng độ ổn định SHAP qua 4 cửa sổ thời gian?**
> **Trả lời:** Trong chuỗi thời gian, `rolling_mean_7`, `rolling_mean_14` và `rolling_mean_28` tất nhiên tương quan tuyến tính rất mạnh với nhau (kết quả đo thực tế: `VIF` của `rolling_mean_14` lên tới `50,68`, `rolling_mean_28` là `33,85`, `rolling_mean_7` là `18,26`, vượt ngưỡng cảnh báo `VIF > 10`). Khi các biến đầu vào tương quan cao, mô hình cây ở fold này có thể chia nhánh nhiều hơn ở `rolling_mean_14`, sang fold sau nhường bớt cho `rolling_mean_28`. Vì thế em đo độ ổn định thứ hạng SHAP qua 4 cửa sổ thời gian cả ở cấp biến lẻ (`Spearman rho = 0,985`, `Top-5 Jaccard = 0,889`) và cấp **nhóm đặc trưng nghiệp vụ** (*Lịch sử tiêu thụ, Lịch, Danh mục, Giá, Sự kiện, Tầm nhìn* - đạt `Group Spearman rho = 0,981`), chứng minh lời giải thích của hệ thống rất ổn định qua các tháng.

**Câu 18. Biểu đồ SHAP cục bộ trên Web đang giải thích cho ngày nào trong chu kỳ dự báo?**
> **Trả lời:** Dạ, biểu đồ thác nước trên Web giải thích chi tiết cho **ngày dự báo đầu tiên** (`step = 1`, ứng với Thứ Hai `23/05/2016` trên tập dữ liệu M5 hiện tại). Ngày được giải thích luôn hiển thị rõ ngay trên tiêu đề khung giải thích; khi người dùng bấm đổi tầm nhìn xem 7, 14 hay 28 ngày thì biểu đồ thác nước vẫn giữ cố định giải thích cho ngày dự báo đầu tiên đó để dễ đối chiếu nhất quán.

**Câu 19. Nếu một quản lý kho không biết gì về Toán hay AI, nhìn vào màn hình của em họ đọc hiểu bằng cách nào?**
> **Trả lời:** Hệ thống có 3 lớp dịch sang ngôn ngữ đời thường: (1) Không hiện tên cột kỹ thuật `nonzero_rate_28` hay `wday`, mà dịch toàn bộ sang nhãn tiếng Việt như *"Tỷ lệ ngày có bán trong 28 ngày"*, *"Thứ trong tuần của ngày cần dự báo"*; (2) Biểu đồ thác nước màu xanh (đẩy tăng) và màu đỏ/cam (kéo giảm) tính sẵn ra số lượng sản phẩm; (3) Ngay phía trên biểu đồ có một đoạn văn giải trình tự động bằng tiếng Việt tóm tắt 3 lý do lớn nhất.

---

### Nhóm 4: Quản trị Tồn kho & Mô phỏng What-If (Câu 20 - 24)

**Câu 20. Từ con số dự báo nhu cầu, hệ thống tính ra số lượng hàng cần nhập bổ sung như thế nào?**
> **Trả lời:** Hệ thống kết hợp 4 đại lượng trong `ml_pipeline/inventory_policy.py`: nhu cầu dự báo trung bình ngày $\bar{d}$, độ lệch chuẩn bất định ngày $\hat{\sigma}_{\text{ngày}}$ suy từ khoảng phân vị `[P10, P90]`, thời gian chờ giao hàng `Lead Time` ($L$ ngày) và mức phục vụ mong muốn (90%, 95% hoặc 99%). Từ đó tính Tồn kho an toàn $SS = \lceil z_{\alpha} \hat{\sigma}_{\text{ngày}} \sqrt{L} \rceil$, Điểm đặt hàng lại $ROP = \lceil \bar{d} \cdot L + SS \rceil$ và Lượng nhập khuyến nghị $Q = \max(0, \lceil \bar{d}(L + h) + SS - \text{Tồn hiện tại} \rceil)$.

**Câu 21. Vì sao Tồn kho an toàn (`Safety Stock`) chỉ nhân với $\sqrt{\text{Lead Time}}$ mà không nhân với $\sqrt{\text{Tầm nhìn dự báo } h}$?**
> **Trả lời:** Về nghiệp vụ chuỗi cung ứng, tồn kho an toàn dùng để chống đứt hàng **trong khoảng thời gian chờ nhà cung cấp giao hàng (`Lead Time`)** kể từ lúc phát lệnh đặt hàng. Nếu nhân với $\sqrt{h}$, chỉ cần người quản lý bấm nút xem dự báo từ 7 ngày sang 28 ngày là tồn kho an toàn bị phình gấp đôi dù thời gian giao hàng vẫn là 5 ngày! Em đã chuẩn hóa công thức $\hat{\sigma}_{\text{ngày}}\sqrt{L}$ để tồn kho an toàn gần như không đổi theo tầm nhìn xem (đối chiếu 7 ngày và 28 ngày trên 120 mã: `103/120` mã giữ nguyên tuyệt đối, `17` mã chỉ chênh đúng `1` sản phẩm do biên độ `P90 - P10` trung bình ngày thay đổi nhẹ qua hàm làm tròn trần).

**Câu 22. Khi kéo thanh trượt giảm giá `-10%` ở khung What-If trên Web và thấy dự báo tăng nhẹ, em có được kết luận là "giảm giá 10% sẽ giúp siêu thị bán tăng X sản phẩm" không?**
> **Trả lời:** **Tuyệt đối không được kết luận nhân quả như vậy ạ!** Mô hình LightGBM được huấn luyện trên dữ liệu quan sát lịch sử (*observational data*), không phải thí nghiệm ngẫu nhiên có đối chứng (A/B testing) hay mô hình suy luận nhân quả (*Causal Inference*). Trong lịch sử siêu thị, giảm giá có thể đi kèm xả hàng tồn cuối mùa hoặc trưng bày đầu kệ. Do đó, khung What-If chỉ cho biết **mô hình dự báo phản ứng thế nào theo tương quan lịch sử đã học**, giúp người quản lý tham khảo độ nhạy chứ không khẳng định quan hệ nhân quả.

**Câu 23. Dữ liệu tồn kho hiện tại (`current_stock_units`) và `Lead Time` trong hệ thống có phải của thật Walmart công bố không?**
> **Trả lời:** Dạ không, bộ dữ liệu M5 gốc của Walmart chỉ công bố doanh số, giá bán và lịch sự kiện chứ không công bố tồn kho trong kho của từng siêu thị. Do đó, các thông số `current_stock_units` và `default_lead_time_days` trong `sku_catalog.json` là **thông số mô phỏng có kiểm soát** để kiểm thử luồng hỗ trợ quyết định nhập kho, và trên giao diện Web người quản lý có thể nhập trực tiếp con số tồn kho thật cùng thời gian chờ hàng thật của kho mình vào khung **Nếu… thì… (What-If)** (tệp CSV tải lên chỉ chứa lịch sử doanh số, giá bán và cờ sự kiện tùy chọn).

**Câu 24. Bốn mức trạng thái cảnh báo kho (`CRITICAL_REORDER`, `REORDER_SOON`, `HEALTHY`, `OVERSTOCK`) được phân định theo quy tắc nào?**
> **Trả lời:**
> - **Cần nhập gấp (`CRITICAL_REORDER`):** Tồn kho hiện tại thấp hơn cả nhu cầu dự kiến trong thời gian chờ hàng ($\text{stock} < \bar{d} \times L$), nguy cơ cháy hàng rất cao trước khi lô hàng mới kịp về.
> - **Sắp phải nhập (`REORDER_SOON`):** Tồn kho đủ qua ngày chờ hàng nhưng đã chạm hoặc thấp hơn Điểm đặt hàng lại ($\bar{d} \times L \le \text{stock} \le ROP$), cần lên đơn đặt hàng ngay để bảo vệ đệm an toàn.
> - **Dư hàng (`OVERSTOCK`):** Số ngày đủ bán (`Days of Supply = stock / d_bar`) vượt quá `2 * (L + h)` ngày, cảnh báo đọng vốn lưu động.
> - **Đủ hàng (`HEALTHY`):** Nằm trong vùng an toàn tối ưu còn lại.

---

### Nhóm 5: Kiến trúc Phần mềm, Hiệu năng & Hướng phát triển (Câu 25 - 30)

**Câu 25. Mô hình có chạy hoàn toàn Offline trên laptop không, và làm thế nào hệ thống đạt tốc độ dự báo kèm tính toán TreeSHAP 27 đặc trưng dưới 0,1 giây (`p95` khoảng 70 - 80 ms), trong khi Đề cương cho phép tới 2 giây?**
> **Trả lời:** Dạ toàn bộ hệ thống chạy **Offline 100% trực tiếp trên CPU máy cá nhân** (đã có bài kiểm thử chặn sạch kết nối mạng ngoài vẫn dự báo bình thường, kể cả trang `/docs` cũng tự phục vụ nội bộ không cần Wifi). Tốc độ phản hồi dưới `0,1 giây` đạt được nhờ 3 quyết định kiến trúc trong `ml_pipeline/inference_service.py` và `backend/`:
> 1. Nạp sẵn mô hình `LightGBM` và khởi tạo sẵn đối tượng `shap.TreeExplainer` vào bộ nhớ RAM ngay khi bật FastAPI (`lifespan`), không đọc lại tệp `.joblib` ở từng request.
> 2. Thuật toán `TreeSHAP` có độ phức tạp đa thức theo số nút lá cây quyết định (`130` cây × `31` lá rất gọn nhẹ), chỉ mất ~10 - 15 ms trên CPU laptop thông thường.
> 3. Truy vấn lịch sử từ DuckDB cục bộ ở chế độ `read_only=True` không qua ORM hay máy chủ đám mây.

**Câu 26. Khi người dùng tải một tệp CSV doanh nghiệp mới lên tab `Thử CSV mới`, hệ thống kiểm tra những lỗi dữ liệu gì trước khi chạy dự báo?**
> **Trả lời:** Tầng `service_adapter.py` kiểm tra nghiêm ngặt qua 8 chốt chất lượng: (1) Dung lượng tệp `<= 10 MB` và mã hóa ký tự hợp lệ (nhận cả dấu phẩy `,` và chấm phẩy `;`); (2) Đủ 6 cột bắt buộc (`date, sku_store_id, cat_id, store_id, units_sold, sell_price`); (3) Loại bỏ dòng có ngày sai định dạng hoặc doanh số âm, gộp cộng dồn dòng trùng ngày-SKU, điền ngày bị khuyết bằng doanh số `0`; (4) Với giá bán `<= 0` hoặc để trống, hệ thống coi là giá thiếu và tự lấp bằng mức giá hợp lệ gần nhất của chính mã đó (ghi rõ số ô đã lấp trên thẻ kiểm tra chất lượng); (5) Kiểm tra mỗi mã hàng phải có tối thiểu **29 ngày lịch sử** để tính đủ `lag_28` và `rolling_mean_28`, báo rõ mã nào hợp lệ và mã nào bị bỏ qua.

**Câu 27. Chức năng "Huấn luyện lại mô hình" trên giao diện Chuyên viên phân tích hoạt động ra sao để không làm treo Web hay ghi đè hỏng mô hình đang chạy?**
> **Trả lời:** Khi bấm nút Huấn luyện lại, API `POST /api/admin/retrain` trả về mã `202 Accepted` ngay lập tức và chạy tiến trình huấn luyện ở luồng nền (*background thread/process*), đồng thời khóa cờ chống bấm trùng (`409 Conflict` nếu đang chạy). Toàn bộ kết quả huấn luyện mới được ghi cô lập vào thư mục `backend/.retrain_runs/latest/` để đối chiếu chỉ số WAPE/RMSE mới với bản chính thức mà không ghi đè trực tiếp vào `artifacts/` khi chưa nghiệm thu.

**Câu 28. Tại sao em chọn DuckDB thay vì cài PostgreSQL hoặc MySQL cho đồ án này?**
> **Trả lời:** Bài toán dự báo chuỗi thời gian chủ yếu thực hiện truy vấn phân tích quét theo cột (*OLAP*: lọc theo khoảng ngày, nhóm ngành, tính tổng/trung bình trên hàng trăm nghìn dòng). DuckDB là CSDL phân tích hướng cột nhúng trực tiếp vào Python, đọc/ghi tệp Parquet và SQL cực nhanh ở tốc độ mili-giây, đồng thời giúp đóng gói toàn bộ đồ án để thầy cô hoặc Hội đồng tải từ GitHub về chạy lên chỉ bằng đúng 1 lệnh mà không cần cấu hình dịch vụ CSDL nền. Khi nâng cấp lên môi trường doanh nghiệp nhiều người ghi đồng thời, tầng `ServiceAdapter` được tách độc lập nên có thể chuyển chuỗi kết nối sang PostgreSQL dễ dàng.

**Câu 29. Hệ thống Web hiện tại có những giới hạn kỹ thuật nào nếu muốn triển khai thực tế lên Internet cho một chuỗi siêu thị tại Việt Nam?**
> **Trả lời:** Em xác định rõ 04 việc cần nâng cấp khi đưa lên môi trường Production thực tế:
> 1. **Bảo mật & Phân quyền:** Hiện tại việc chuyển giữa 2 vai trò trên Web là chuyển chế độ giao diện phục vụ demo cục bộ (`127.0.0.1`); khi đưa lên mạng cần bổ sung đăng nhập `JWT / OAuth2` và khóa quyền truy cập API `/api/admin/retrain`.
> 2. **Bản địa hóa lịch Việt Nam:** Thay bảng `m5_calendar.csv` (lễ Mỹ & trợ cấp SNAP) bằng lịch Âm - Dương Việt Nam (Tết Nguyên đán, Trung thu, 30/4 - 1/5, ngày đôi thương mại điện tử 9/9, 11/11, ngày nhận lương).
> 3. **Xử lý kiểm duyệt doanh số bị chặn do hết hàng (*Stock-out censoring*):** Nếu ngày đó kho hết sạch hàng nên bán bằng 0 thì không được hiểu nhầm là nhu cầu khách bằng 0.
> 4. **Mô hình hóa chuyên biệt cho nhóm hàng bán ngắt quãng (`Intermittent`):** Tích hợp cơ chế chọn mô hình lai (*Hybrid Routing*), dùng `ETS / Croston-SBA` cho nhóm `Intermittent` và `LightGBM_Tweedie` cho nhóm `Smooth / Erratic / Lumpy`.

**Câu 30. Đóng góp cốt lõi nhất của đồ án này mà bản thân em tâm đắc nhất là gì?**
> **Trả lời:** Điểm em tâm đắc nhất là đồ án không dừng lại ở việc gọi thư viện chấm điểm một mô hình Học máy trên Notebook, mà xây dựng được một **chuỗi khép kín trung thực, chạy Offline 100% và có thể tin dùng được**: từ kiểm chứng không để doanh số tương lai lọt vào đặc trưng bằng 186 bài test tự động, phân tích công bằng cả nhóm hàng mô hình thắng (`Smooth`) lẫn nhóm hàng mô hình thống kê thắng (`Intermittent`), quy đổi giá trị toán học `TreeSHAP` trên thang log sang đúng đơn vị **sản phẩm** kèm lời giải thích tiếng Việt tự nhiên, đến nối thẳng vào bài toán tính tồn kho an toàn và xuất kế hoạch đặt hàng trong **dưới 0,1 giây**.
