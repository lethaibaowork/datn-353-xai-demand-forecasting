# Kịch Bản Thuyết Trình 10 Phút, Demo Kiểm Chứng 90 Giây & Hướng Dẫn Git
## ĐATN #353 - Sinh viên: Hà Quang Dự (`1771020159` - Lớp `CNTT 17-12`)

---

## 1. Chuẩn bị 5 phút trước khi bước vào phòng Bảo vệ

1. Mở sẵn **PowerShell** tại thư mục `C:\Users\thaib\OpenBot\Shared\DATN_353_Ha_Quang_Du` và khởi động máy chủ Web:
   ```powershell
   .venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
2. Mở sẵn trình duyệt với 2 tab:
   - Tab 1: `http://127.0.0.1:8000` (Giao diện Dashboard chính, phóng to màn hình `100%` hoặc `110%` cho rõ chữ trên máy chiếu).
   - Tab 2: `http://127.0.0.1:8000/docs` (Tài liệu Swagger API để chiếu nhanh nếu thầy cô hỏi kiến trúc Backend).
3. Mở sẵn tệp **`docs/03_Slide_Bao_Ve_DATN_353_Ha_Quang_Du.pptx`** ở chế độ *Presenter View* (để màn hình laptop của Dự hiện phần *Speaker Notes* nhắc lời, còn máy chiếu Hội đồng chỉ hiện Slide).
4. Yên tâm tuyệt đối về mạng phòng thi: Toàn bộ hệ thống (cả Dashboard chính lẫn trang `/docs` Swagger) đều chạy **Offline 100% trong máy của Dự**; tab **Thử CSV mới** cũng đã tích hợp sẵn nút **Chạy thử với tệp mẫu** chỉ cần bấm 1 cú nhấp chuột (hoặc chọn tệp `data/sample_enterprise_upload.csv` nếu Hội đồng yêu cầu thao tác chọn tệp).

---

## 2. Kịch bản Thuyết trình 10 Phút Khớp Từng Slide (16 Slide)

| Khung giờ | Slide | Nội dung cốt lõi Dự cần nói (Ngắn gọn, tự tin, đi thẳng vào số liệu) |
| :---: | :---: | :--- |
| **00:00 - 00:40** | **Slide 1 - 2** | Chào Hội đồng, giới thiệu tên đề tài và nêu ngay nỗi đau thực tế: Học máy dự báo bán lẻ chính xác hơn trung bình trượt nhưng là "hộp đen" khiến quản lý kho ngại ký đơn nhập hàng. Đồ án giải quyết bằng **LightGBM Tweedie + TreeSHAP tiếng Việt** trên Web hỗ trợ quyết định. |
| **00:40 - 01:45** | **Slide 3 - 4** | Nêu 04 mục tiêu cụ thể, phạm vi 02 vai trò người dùng (*Quản lý kho* và *Chuyên viên phân tích*) và ranh giới rõ ràng (tập trung dự báo 7-28 ngày, giải thích XAI, gợi ý tồn kho an toàn; không làm bài toán lộ trình xe giao hàng hay kết nối tự động ERP kế toán). |
| **01:45 - 03:00** | **Slide 5 - 6** | Giới thiệu bộ dữ liệu chuẩn quốc tế **M5 Walmart** (`131.040` dòng, `120` chuỗi × `1.092` ngày, `36,11%` ngày bán bằng 0), phân tầng cân bằng 4 nhóm nhu cầu Syntetos-Boylan (*Smooth, Erratic, Intermittent, Lumpy*) và sơ đồ **04 cửa sổ Rolling-Origin** cùng cơ chế **Direct Multi-Step** cắt cứng tại mốc `origin`, không để doanh số hay giá tương lai lọt vào đặc trưng. |
| **03:00 - 04:15** | **Slide 7 - 8** | Trình bày kiến trúc 04 tầng chạy Offline 100% trên CPU laptop (`DuckDB read_only` -> `LightGBM + TreeSHAP` -> `FastAPI + quy đổi LMDI` -> `React/ECharts`) và giải thích điểm nhấn kỹ thuật: quy đổi giá trị SHAP từ thang logarit sang đúng đơn vị **sản phẩm** bằng trung bình logarit LMDI, cùng công thức Tồn kho an toàn $SS = \lceil z_{\alpha} \hat{\sigma}_{\text{ngày}} \sqrt{L} \rceil$. |
| **04:15 - 06:00** | **Slide 9 - 11** | Chiếu kết quả định lượng Chương 4: `LightGBM_Tweedie` giảm **19,22% WAPE** và **21,18% RMSE** so với `Seasonal_Naive_7d` trên `Fold_4_Holdout` (`MASE = 0,867`, kiểm định DM có ý nghĩa cao). Nêu thẳng thắn phân tích theo 4 nhóm nhu cầu: `Tweedie` đạt sai số thấp nhất ở nhóm bán đều (`Smooth`: WAPE `48,02%`), còn ở nhóm bán ngắt quãng (`Intermittent`) mô hình thống kê `ETS` tốt hơn (`66,49%`). Chỉ rõ Top đặc trưng Global SHAP và độ ổn định qua 4 fold (`Spearman rho = 0,985`). |
| **06:00 - 07:00** | **Slide 12 - 13** | Phân tích **Ca lỗi trung thực** (`FOODS_3_295__TX_1` ngày `15/05/2016` bán 87 sản phẩm trong khi mô hình dự báo `8,91`: ngày đó có cờ SNAP nhưng không có lễ hay giảm giá, và từ `13/05` mã này đã chuyển lên mức bán cao hơn hẳn trong khi đặc trưng lịch sử khóa ở `24/04`) và bảng tổng kết đạt **5/5 Tiêu chí đánh giá của Đề cương** (tốc độ phản hồi Web **dưới 0,1 giây**, `p95` khoảng `59 - 77 ms`, nhanh hơn 25 lần ngưỡng `2,0 giây`). |
| **07:00 - 08:45** | **Slide 14**<br>*(Chuyển sang trình duyệt Demo sống 90 giây)* | Thực hiện đúng **04 thao tác Demo 90 giây** ở Mục 3 bên dưới. |
| **08:45 - 10:00** | **Slide 15 - 16** | Chuyển lại Slide kết luận: tóm lược đóng góp, nêu trung thực 04 giới hạn & hướng phát triển cho bán lẻ Việt Nam (bổ sung xác thực JWT khi đưa lên mạng, tích hợp lịch Tết Âm lịch Việt Nam, xử lý ngày hết kho và định tuyến mô hình lai `ETS + LightGBM`), cảm ơn Hội đồng và mời đặt câu hỏi. |

---

## 3. Kịch bản Demo Kiểm chứng Sống 90 Giây Trên Trình Duyệt

Khi tới Slide 14, Dự bấm `Alt + Tab` sang trình duyệt đang mở `http://127.0.0.1:8000` và làm gọn gàng 4 thao tác:

1. **Giây 00 - 30 (Vai trò Quản lý Kho - Dự báo & Giải thích SHAP tiếng Việt):**
   - Chỉ vào nhãn **"Offline 100% · Chạy trực tiếp trên CPU máy cá nhân"** trên đầu trang; ở màn hình **Quản lý kho**, lọc cửa hàng `TX_2` và chọn mã `FOODS_1_004 · TX_2`, bấm chuyển tầm nhìn từ `14 ngày` sang `28 ngày`.
   - Chỉ vào đồ thị chuỗi thời gian (lịch sử 90 ngày nối mượt sang đường dự báo `P50` và khoảng dự báo **`Khoảng P10-P90`**, có hình thoi tím đánh dấu ngày lễ *30/05 Lễ Tưởng niệm - Memorial Day*).
   - Cuộn nhẹ xuống khối giải thích tiếng Việt và biểu đồ thác nước **Waterfall** đã quy đổi ra đơn vị sản phẩm cho ngày dự báo đầu tiên (`Thứ Hai 23/05/2016`: từ mức nền `1,68` lên `6,96` sản phẩm).
2. **Giây 30 - 55 (Mô phỏng What-If & Xuất Kế hoạch Nhập hàng):**
   - Tại khung **`Nếu… thì… (What-If)`**: đổi mức phục vụ từ `95%` lên `99%` hoặc tăng thời gian chờ hàng `Lead Time`, chỉ cho Hội đồng thấy **Tồn kho an toàn** và **`Đề xuất nhập`** cập nhật tức thì **dưới 0,1 giây** (chỉ vào dòng ghi chú học thuật ngay trên khung: *"Mô phỏng phản ứng dự báo theo tương quan lịch sử, không phải suy luận nhân quả"*).
   - Bấm nút xuất `.csv` kế hoạch nhập hàng tiếng Việt xuống máy.
3. **Giây 55 - 75 (Chuyển sang Vai trò Chuyên viên Phân tích dữ liệu - Xem Nhóm hàng & Ca lỗi):**
   - Bấm nút **`Chuyên viên Phân tích dữ liệu`** trên thanh đầu trang.
   - Bấm nhanh tab **`Sai số theo nhóm`** (chỉ vào bảng nhiệt WAPE 4 nhóm *Smooth / Erratic / Intermittent / Lumpy*) và tab **`Ca lỗi trung thực`** (chỉ vào 5 ca dự báo lệch lớn nhất được công khai minh bạch).
4. **Giây 75 - 90 (Thử CSV doanh nghiệp mới chỉ với 1 cú nhấp chuột):**
   - Bấm tab **`Thử CSV mới`**, nhấp ngay nút **`Chạy thử với tệp mẫu`** (`900` dòng, `5` mã hàng), chỉ vào cả 8 mục kiểm định chất lượng dữ liệu đều báo xanh và biểu đồ dự báo + giải thích SHAP vừa sinh ra tức thì cho dữ liệu mới!

---

## 4. Hướng dẫn Quản lý Git & Đẩy Lên GitHub Cá Nhân Của Dự

Thư mục dự án đã được cấu hình sẵn tệp `.gitignore` chuẩn (tự động bỏ qua `.venv/`, `node_modules/`, `backend/.retrain_runs/` và dữ liệu thô nặng trên 300 MB), nên phần mã nguồn, mô hình và dữ liệu chuẩn hóa đẩy lên chỉ khoảng **22 MB**.

Khi Dự muốn khởi tạo kho Git lần đầu và đẩy toàn bộ dự án lên tài khoản GitHub cá nhân của mình để gửi link cho Giảng viên hướng dẫn:

1. Đăng nhập GitHub của Dự, bấm **New repository**, đặt tên ví dụ: `datn-353-xai-demand-forecasting` (để chế độ *Private* và mời tài khoản GitHub của GVHD, hoặc *Public* theo hướng dẫn của thầy; **không** tích tạo sẵn README để tránh xung đột).
2. Mở PowerShell tại thư mục dự án và chạy lần lượt các lệnh sau:
   ```powershell
   git init -b main
   git add .
   git status
   git commit -m "Do an tot nghiep 353 - Ha Quang Du"
   git remote add origin https://github.com/<TEN_GITHUB_CUA_DU>/datn-353-xai-demand-forecasting.git
   git push -u origin main
   ```
   *(Ở bước `git status`, Dự nhìn lướt qua danh sách tệp một lần để chắc chắn không có tệp cá nhân ngoài ý muốn rồi mới chạy `git commit`).*
3. Mỗi tuần khi Dự tự chỉnh sửa thêm ghi chú hoặc thử nghiệm tham số mới, lưu lại lịch sử làm việc minh bạch bằng:
   ```powershell
   git add .
   git commit -m "Cap nhat thu nghiem va tai lieu on tap tuan X"
   git push
   ```
