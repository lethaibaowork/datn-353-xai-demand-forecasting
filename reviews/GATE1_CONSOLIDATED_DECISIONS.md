# Biên Bản Chốt Cổng G1 & Phân Công Tự Chủ Chặng 2 -> G2 (3 Agent)

**Đồ án #353:** *Ứng dụng học máy và trí tuệ nhân tạo có khả năng giải thích trong dự báo nhu cầu tiêu thụ sản phẩm*  
**Sinh viên:** Hà Quang Dự (`MSSV: 1771020159`, Lớp `CNTT 17-12`) · **GVHD:** ThS. Lê Thái Bảo  
**Ngày chốt cổng G1->G2:** 17/12/2026  
**Thành phần tự review:** `Gemini Research` (Điều phối & Học thuật), `GPT Research` (ML/Thống kê/TreeSHAP), `Claude Research` (FastAPI/React/ECharts)

---

## 1. Tổng hợp Phát hiện từ Kiểm toán Chéo Cổng G1

Qua đối chiếu độc lập giữa [GATE1_DATA_REVIEW_BY_GPT.md](GATE1_DATA_REVIEW_BY_GPT.md) và [GATE1_ARCH_REVIEW_BY_CLAUDE.md](GATE1_ARCH_REVIEW_BY_CLAUDE.md), 3 agent thống nhất ghi nhận kết quả Chặng 1-2 và chốt **06 quyết định kỹ thuật bắt buộc** trước khi đóng gói quyển báo cáo 05 chương:

1. **[Sửa ngay - Lỗi công thức Tồn kho an toàn (`ml_pipeline/inventory_policy.py`)]:**
   - *Phát hiện (Claude):* Công thức cũ nhân `(sum(p90) - sum(p10)) / (2 * 1.28155)` với `sqrt(lt / h)`. Vì tổng bề rộng phân vị `sum(p90) - sum(p10)` tăng tuyến tính theo tầm nhìn `h`, tồn kho an toàn bị phóng đại theo `sqrt(h * lt)` (tăng từ `25,7` lên `51,1` đơn vị khi đổi nút xem từ 7 ngày sang 28 ngày dù `Lead Time` không đổi).
   - *Quyết định:* Sửa về ước lượng độ lệch chuẩn ngày $\hat{\sigma}_{\text{ngày}} = \frac{\max(0, \sum P_{90} - \sum P_{10})}{2 \times 1.28155 \times \max(h, 1)}$ và độ lệch chuẩn trong thời gian chờ giao hàng $\hat{\sigma}_{L} = \hat{\sigma}_{\text{ngày}} \sqrt{\max(L, 1)}$, từ đó $SS = \lceil z_{\alpha} \hat{\sigma}_{L} \rceil$. Chạy lại `ml_pipeline/run_all.py` để đồng bộ `artifacts/inventory/replenishment_plan_28d.json`.

2. **[Sửa ngay - Lịch ngày lễ & SNAP tương lai khi suy luận (`ml_pipeline/inference_service.py`)]:**
   - *Phát hiện (Claude & GPT):* Khi dự báo tương lai sau mốc `22/05/2016`, hàm suy luận đang đặt cứng `is_holiday_event = 0` và `snap_state_day = 0`, trong khi lịch công bố thực của M5 (`calendar.csv` tới `19/06/2016`) có 04 ngày lễ/sự kiện (`MemorialDay 30/05/2016`, `NBAFinalsStart 02/06/2016`, `Ramadan starts 07/06/2016`, `NBAFinalsEnd 19/06/2016`) và 10 ngày trợ cấp SNAP mỗi bang (`CA, TX, WI`).
   - *Quyết định:* Gemini đã trích xuất bảng tra nhẹ `data/m5_calendar.csv` (`1.969` ngày). GPT tích hợp tra cứu tự động `is_holiday_event`, `event_name_1` và `snap_CA/TX/WI` theo bang của cửa hàng vào `inference_service.py` (với dữ liệu CSV ngoài khung 2011-2016 thì dùng cột có sẵn trong CSV hoặc mặc định `0` kèm cảnh báo minh bạch).

3. **[Nâng cấp Sư phạm Mã nguồn & Biểu đồ 300 DPI (`ml_pipeline/` & `artifacts/figures/`)]:**
   - *Phát hiện (Gemini):* Mã nguồn `ml_pipeline/*.py` hiện viết gộp nhiều lệnh trên 1 dòng bằng dấu `;` và 6 hình `fig01..fig06.png` mới ở mức đồ thị mặc định đơn giản, chưa tối ưu cho sinh viên Hà Quang Dự tự học và nhúng vào quyển Word 05 chương.
   - *Quyết định:* GPT định dạng lại toàn bộ `ml_pipeline/*.py` chuẩn PEP8 nhiều dòng thoáng mắt, bổ sung docstring & chú thích tiếng Việt giải thích tường tận cho sinh viên, xử lý cảnh báo `forecast_custom_csv`, đồng thời vẽ lại `fig01..fig06.png` (300 DPI, nhãn tiếng Việt chuẩn xuất bản).

4. **[Chuẩn hóa Diễn giải Khoa học trong Quyển Báo cáo, Giao diện Web & Slide]:**
   - *Quy đổi đơn vị SHAP:* Ghi rõ `LightGBM_Tweedie` dùng hàm liên kết `log`, nên giá trị TreeSHAP gốc $\phi_i$ cộng tính trên thang logarit ($\ln \hat{y} = \phi_0 + \sum \phi_i$); tầng `backend/service_adapter.py` áp dụng phân rã trung bình logarit **LMDI** để phân bổ chính xác sang đơn vị **sản phẩm** ($\exp(\phi_0) + \sum \Delta y_i = \hat{y}$) cho người quản lý kho dễ đọc.
   - *Miền áp dụng theo 4 chế độ nhu cầu Syntetos-Boylan:* Trình bày trung thực `LightGBM_Tweedie` được chọn tự động dựa trên WAPE trung bình tốt nhất qua 3 cửa sổ Validation (`Fold_1..Fold_3`: `66,38%` so với `LightGBM_L2` `67,35%`), đạt cải thiện **19,22% WAPE** và **21,18% RMSE** so với `Seasonal_Naive_7d` trên `Fold_4_Holdout`, thắng rõ ở nhóm bán đều (`Smooth`: WAPE `48,02%`), nhưng ở nhóm bán ngắt quãng (`Intermittent`: 59,91% ngày bằng 0) mô hình thống kê `Statsmodels_ETS_Weekly` đạt WAPE thấp hơn (`66,49%` vs `74,55%`).
   - *Ranh giới What-If & Lọc mẫu:* Khẳng định rõ mô phỏng thay đổi giá/khuyến mãi phản ánh *độ nhạy dự báo theo tương quan lịch sử* (không phải suy luận nhân quả), và điều kiện đủ 156 tuần bảng giá là *bộ lọc danh mục đang niêm yết* (không rò rỉ doanh số tương lai).

---

## 2. Phân Công Chặng 2 -> Cổng Kiểm Định Cuối G2/G3

| Agent | Nhiệm vụ Chặng 2 (Xây dựng & Hoàn thiện) | Nhiệm vụ Cổng G2 (Kiểm toán Chéo Độc lập) |
| :--- | :--- | :--- |
| **Gemini Research** | Soạn trọn bộ Quyển Báo cáo ĐATN 05 Chương (`.md` + `.docx`), Cẩm nang Tự học Code & 30 Câu hỏi Vấn đáp cho Hà Quang Dự (`.md` + `.docx`), Slide Bảo vệ 16 trang (`.pptx`), Kịch bản Demo 90s, `README.md`, `.gitignore`, sơ đồ kiến trúc 300 DPI, chụp giao diện thật sau sửa lỗi và đóng gói kho Git chuẩn. | Tổng hợp biên bản G2 từ GPT & Claude, xử lý dứt điểm mọi góp ý cuối, chạy full test E2E + benchmark độ trễ `p95` và bàn giao kết quả cuối cùng. |
| **GPT Research** | Sửa `inventory_policy.py` (mục 8.1), tích hợp `data/m5_calendar.csv` vào `inference_service.py` (mục 8.3 & 8.7), chuẩn hóa sư phạm PEP8 toàn bộ `ml_pipeline/*.py`, nâng cấp 6 hình `fig01..fig06.png` 300 DPI, chạy lại `run_all.py` + `pytest`, và chạy `docs/build_all_deliverables.py` cập nhật số tồn kho mới vào bộ tài liệu. | Ghi `reviews/GATE2_WEB_AND_THESIS_AUDIT_BY_GPT.md`: kiểm toán độc lập `backend/ + frontend/` của Claude và đối chiếu 100% con số, công thức, tài liệu tham khảo trong Báo cáo 05 Chương của Gemini với `artifacts/*.json`. |
| **Claude Research** | Tinh chỉnh ghi chú phi nhân quả trên khung What-If & hiển thị cờ ngày lễ tương lai trên biểu đồ dự báo `frontend/` (build lại `frontend/dist`), viết bộ test kiểm định độc lập `tests/test_gate2_independent_audit.py`. | Ghi `reviews/GATE2_ML_AND_STUDYGUIDE_AUDIT_BY_CLAUDE.md`: kiểm toán độc lập chống rò rỉ thời gian, tính cộng tính SHAP, bất biến Safety Stock theo tầm nhìn trên `ml_pipeline/` đã sửa của GPT, và đánh giá độ dễ hiểu của Hồ sơ Tự học dành cho sinh viên Hà Quang Dự. |
