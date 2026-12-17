# Cổng G3: Biên bản Nghiệm thu Cuối cùng & Bàn giao Hồ sơ Đồ án Tốt nghiệp #353

- **Sinh viên thực hiện:** Hà Quang Dự (`MSSV: 1771020159` · Lớp `CNTT 17-12` · Khóa K17, 2026 - 2027)
- **Giảng viên hướng dẫn:** ThS. Lê Thái Bảo
- **Đề tài:** Ứng dụng học máy và trí tuệ nhân tạo có khả năng giải thích trong dự báo nhu cầu tiêu thụ sản phẩm
- **Hội đồng kiểm toán chéo 3 Agent:** Gemini Research (Điều phối & Hồ sơ học thuật) · GPT Research (Pipeline Học máy/TreeSHAP & Kiểm toán G1/G2) · Claude Research (Ứng dụng Web Full-stack & Kiểm toán Độc lập G1/G2)
- **Ngày chốt nghiệm thu Cổng G3:** 17/12/2026

---

## 1. Xác nhận Cơ chế Vận hành Offline 100% trên Máy Cá Nhân

Toàn bộ mô hình Học máy, cơ sở dữ liệu và ứng dụng Web của Hà Quang Dự **chạy hoàn toàn ngoại tuyến (Offline 100%) ngay trên CPU laptop cá nhân thông thường**, không cần kết nối mạng Internet, không gọi API đám mây bên ngoài và không cần card đồ họa GPU rời:
1. **Dữ liệu & CSDL cục bộ:** Tệp `data/retail_forecast.duckdb` (`131.040` dòng M5 Walmart phân tầng) và `data/m5_calendar.csv` nằm sẵn trong ổ cứng, mở ở chế độ `read_only=True`.
2. **Mô hình & TreeSHAP cục bộ:** Các tệp trọng số `.joblib` (`LightGBM_Tweedie`, `LightGBM_Quantile_P10/P90`, `XGBoost`) chỉ nặng vài MB, nạp thẳng vào RAM khi bật máy chủ, suy luận kèm giải thích TreeSHAP 27 đặc trưng dưới `0,1 giây` (`p95` khoảng `59 - 77 ms`).
3. **Giao diện Web & Tài liệu Swagger `/docs` tự phục vụ nội bộ:** Cả bản đóng gói `frontend/dist` lẫn thư viện `Swagger UI 5.36.0` tại `backend/static/swagger/` đều lưu sẵn trên máy (đã vượt qua bài kiểm thử tự động khóa cứng mọi kết nối mạng ra ngoài trong `tests/test_gate2_independent_audit.py`). Khi vào phòng bảo vệ mất Wifi, Dự vẫn mở cả Dashboard lẫn `/docs` trơn tru 100%.

---

## 2. Tổng kết Xử lý Triệt để các Phát hiện qua 3 Cổng Kiểm định (G1 -> G2 -> G3)

| Hạng mục phát hiện | Người phát hiện | Cách khắc phục & Kiểm chứng tại G3 | Trạng thái |
| :--- | :---: | :--- | :---: |
| Nhân thừa $\sqrt{h}$ trong công thức `Safety Stock` làm phình tồn kho an toàn theo tầm nhìn | Claude (G1) | GPT sửa `ml_pipeline/inventory_policy.py` chuẩn hóa theo $\hat{\sigma}_{\text{ngày}}\sqrt{L}$ và chạy lại `run_all.py`; SS trung bình ổn định ở `10,02 / 10,10 / 10,16` SP cho `7 / 14 / 28` ngày (`103/120` mã giữ nguyên tuyệt đối). | **Đã đóng** |
| Cờ lễ và trợ cấp SNAP tương lai sau `22/05/2016` bị gán `0` | Claude (G1) | Trích xuất `data/m5_calendar.csv` tới `19/06/2016`; GPT tích hợp tra cứu lễ *Memorial Day 30/05/2016* & SNAP 3 bang; Claude vẽ mốc lễ trực quan trên biểu đồ ECharts. | **Đã đóng** |
| Bản huấn luyện lại cô lập thiếu `m5_calendar.csv` & làm sạch CSV rơi cột `snap_state_day` | GPT (G2) | Claude cập nhật `RetrainManager.DATA_FILES` và `clean_upload` trong `backend/service_adapter.py`, bổ sung bài test tự động xác nhận. | **Đã đóng** |
| Trang `/docs` Swagger tải CDN ngoài gây trắng trang khi mất Wifi | Claude (G2) | Đóng gói tĩnh `Swagger UI 5.36.0` vào `backend/static/swagger/`, tắt `/redoc` phụ thuộc CDN, bổ sung test quét tài nguyên ngoại tuyến. | **Đã đóng** |
| Số liệu Bảng 4.9 cũ và 11 điểm lệch câu chữ trong Cẩm nang (`docs/02`), Kịch bản (`docs/04`), Báo cáo (`docs/01`) & Slide (`docs/03`) | GPT & Claude (G2) | Gemini đồng bộ toàn bộ Bảng 4.9 mới, sửa `React (JavaScript .jsx)`, ví dụ Waterfall thật (`1,68 -> 6,96`), sự thật cờ SNAP ngày `15/05/2016`, độ trễ `< 0,1 giây`, quy tắc lấp giá `<= 0`, lệnh `git init -b main` và tên chuẩn 6 tab trên Web; viết `tests/test_gate3_deliverables_sync.py` khóa cứng không còn bất kỳ chuỗi cũ nào. | **Đã đóng** |

---

## 3. Kết quả Kiểm thử Tự động Toàn Hệ thống tại Cổng G3

- `ml_pipeline/test_ml_pipeline.py`: **5/5 đạt**
- `backend/test_backend_api.py`: **91/91 đạt**
- `tests/test_gate2_independent_audit.py`: **90/90 đạt**
- `tests/test_gate3_deliverables_sync.py`: **4/4 đạt** (quét tự động nội dung `.md`, `.docx`, `.pptx`, số lượng 13 hình nhúng báo cáo và 16 slide có Speaker Notes)
- **Tổng cộng: 190/190 bài kiểm thử tự động đạt 100%.**

---

## 4. Danh mục Hồ sơ Bàn giao Hoàn chỉnh cho Hà Quang Dự

1. **Phần mềm Full-stack chạy ngay bằng 1 lệnh (`C:\Users\thaib\OpenBot\Shared\DATN_353_Ha_Quang_Du`):**
   - Lệnh chạy: `.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`
2. **Quyển Báo cáo ĐATN 05 Chương hoàn chỉnh (nhúng 13 biểu đồ/sơ đồ/ảnh chụp giao diện 300 DPI):**
   - `docs/01_Bao_Cao_DATN_353_Ha_Quang_Du.docx` (và bản `.md`)
3. **Sách Cẩm nang Tự học Mã nguồn trong 3 Ngày & 30 Câu Hỏi - Đáp Phản biện Hội đồng:**
   - `docs/02_Cam_Nang_Tu_Hoc_Code_Va_30_Cau_Van_Dap_Ha_Quang_Du.docx` (và bản `.md`)
4. **Bộ 16 Slide Bảo vệ Widescreen 16:9 (nhúng sẵn lời dẫn thuyết trình trong Speaker Notes từng slide):**
   - `docs/03_Slide_Bao_Ve_DATN_353_Ha_Quang_Du.pptx`
5. **Kịch bản Thuyết trình 10 Phút, Demo Sống 90 Giây & Hướng dẫn Đẩy GitHub Cá Nhân:**
   - `docs/04_Kich_Ban_Thuyet_Trinh_Demo_90s_Va_Huong_Dan_Git.docx` (và bản `.md`)
