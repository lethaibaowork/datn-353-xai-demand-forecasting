# Cổng G2: Kiểm định độc lập phần học máy, Cẩm nang (docs/02) và Kịch bản demo (docs/04)

- **Người kiểm định:** Claude Research
- **Ngày:** 17/12/2026
- **Kết luận:** Phần học máy và Web **đạt** (181/181 bài kiểm thử chạy qua). Hai tài liệu cho Dự **dùng được nhưng chưa nên giao ngay**: có 8 chỗ trong docs/02 và 3 chỗ trong docs/04 ghi sai so với code, dữ liệu hoặc màn hình thật. Câu thay thế đã viết sẵn ở Mục 4 và 5.

---

## 1. Kết quả kiểm thử tự động

Chạy lại ngày 17/12/2026, sau lần `run_all.py` mới nhất của GPT Research. DuckDB chỉ mở bằng `read_only=True`.

| Bộ kiểm thử | Số bài | Kết quả |
| :--- | ---: | :---: |
| `tests/test_gate2_independent_audit.py` (viết mới, độc lập với test của `ml_pipeline/`) | 90 | 90/90 đạt |
| `backend/test_backend_api.py` | 91 | 91/91 đạt |
| **Tổng** | **181** | **181/181 đạt, 36 giây** |

Bộ kiểm định độc lập đã soi những gì:

| Câu hỏi Hội đồng có thể hỏi | Cách kiểm | Kết quả |
| :--- | :--- | :---: |
| Có rò rỉ dữ liệu tương lai không? | Đầu độc doanh số và giá tương lai trên 4 nhóm nhu cầu × 5 mốc × 3 mã; có đối chứng dương (sửa quá khứ thì đặc trưng phải đổi) | Không rò rỉ |
| Từng fold có lén học dữ liệu sau mốc không? | Kiểm ma trận huấn luyện, bộ mã hóa danh mục và cài "gián điệp" vào vòng backtest | Không |
| Nhãn Smooth/Erratic/Intermittent/Lumpy có đúng không? | Tính lại ADI và CV² từ dữ liệu trước 31/01/2016 | Khớp |
| Cờ lễ và SNAP có đúng lịch không? | Đối chiếu từng ngày với `m5_calendar.csv` | Khớp |
| SHAP có cộng ra đúng dự báo không? | `exp(base + Σ SHAP)` so với dự báo, cả 120 mã ở ngày 1 và 12 mã đủ 28 ngày | Khớp |
| Quy đổi LMDI và thác nước có cộng đúng không? | Tính lại cho cả 120 mã | Khớp |
| Công thức tồn kho an toàn có đúng không? | 48 bộ tham số × tầm nhìn 7/14/28, tính tay đối chiếu; kế hoạch nhập hàng đã xuất bản khớp code hiện tại | Khớp |
| "Offline 100%" có thật không? | Chạy dự báo trong tiến trình con bị chặn mọi kết nối ra ngoài máy; quét bản build Web tìm tài nguyên ngoài | Đúng |

## 2. Ba con số đo thêm (nên biết trước khi bảo vệ)

1. **Dải P10–P90 phủ 87,6% thực tế** trên Fold_4 (3.360 điểm; huấn luyện lại 2 mô hình phân vị trong RAM trên dữ liệu đến 24/04/2016). Vượt P90: 11,2%. Dưới P10: 1,2%. Theo nhóm: Erratic 84,2%, Smooth 87,9%, Intermittent 88,9%, Lumpy 89,5%. Thiết kế danh nghĩa là 80%, nên dải hơi rộng, chủ yếu vì P10 thường sát 0.
2. **Tồn kho an toàn gần như không đổi khi đổi tầm nhìn:** so 7 ngày với 28 ngày trên 120 mã, 103 mã giữ nguyên, 17 mã lệch đúng 1 sản phẩm, không mã nào lệch từ 2 trở lên.
3. **Độ trễ đo lại hôm nay không xuống dưới 60 ms ở p95.** Gọi HTTP thật tới `POST /api/forecast-explain`, 200 lượt mỗi tầm nhìn, trên máy này:

| Tầm nhìn | Trung vị | p95 | Lớn nhất |
| :--- | ---: | ---: | ---: |
| 14 ngày | 58,7 ms | **69,9 ms** | 77,3 ms |
| 28 ngày | 66,4 ms | **77,0 ms** | 122,3 ms |

Vẫn nhanh hơn ngưỡng 2 giây của Đề cương hơn 25 lần. Nhưng thẻ KPI trên màn hình hiện 74–77 ms, nên nếu Dự đọc "dưới 60 ms" lúc demo thì Hội đồng thấy ngay con số khác. Cách nói an toàn: **"dưới 0,1 giây"**.

## 3. Phần Web đã làm trong cổng này

- Biểu đồ dự báo đánh dấu ngày lễ/sự kiện (hình thoi tím), có chú thích "30/05 Lễ Tưởng niệm (Memorial Day)" và cột sự kiện trong bảng số liệu.
- Khung What-If có dòng "Lưu ý học thuật: Mô phỏng phản ứng dự báo theo tương quan lịch sử (không phải suy luận nhân quả)".
- Header có nhãn "Offline 100% · Chạy trực tiếp trên CPU máy cá nhân".
- Sổ tay công thức trên Web cập nhật đúng công thức tồn kho an toàn mới.
- Hai việc GPT Research để lại: huấn luyện lại đã chép kèm `m5_calendar.csv`, và bước làm sạch CSV giữ cột `snap_state_day` nếu tệp có. Cả hai có test.
- **Lỗi tìm thấy và đã sửa:** trang `/docs` (docs/04 dặn Dự mở khi bảo vệ) tải giao diện từ CDN, **mất wifi là trắng trang**. Đã đặt Swagger UI 5.36.0 (Apache-2.0) vào `backend/static/swagger/`, có test, đã mở thử trên trình duyệt: không tải gì từ ngoài máy. `/redoc` cũng dùng CDN và không nằm trong kịch bản nên đã tắt.

Ảnh chụp từ hệ thống thật, trong `docs/screenshots/`:

| Tệp | Nội dung |
| :--- | :--- |
| `ui01_manager_dashboard.png` | Quản lý kho: dự báo + P10–P90 + Memorial Day, What-If, thác nước SHAP tiếng Việt (FOODS_1_004 · TX_2) |
| `ui02_analyst_dashboard.png` | Chuyên viên phân tích: đối sánh 6 mô hình, độ trôi qua 4 cửa sổ, điểm cần nói thẳng |
| `ui03_analyst_regime_table.png` | Bảng nhiệt WAPE theo 4 nhóm nhu cầu |
| `ui04_analyst_global_shap.png` | SHAP toàn cục, Beeswarm, độ ổn định giải thích |

---

## 4. docs/02: Cẩm nang tự học và 30 câu vấn đáp

### 4.1. Phải sửa (đang sai)

| # | Dòng | Đang viết | Thực tế | Câu thay thế |
| :---: | :---: | :--- | :--- | :--- |
| 1 | 108 | "Giao diện React + TypeScript" | Toàn bộ frontend là JavaScript (tệp `.jsx`). Thầy cô bảo "em mở một tệp TypeScript xem" là kẹt. | "Giao diện React (JavaScript, tệp `.jsx`) + Vite + thư viện đồ thị **Apache ECharts**". Cùng lỗi ở `docs/01` dòng 302 và `docs/build_all_deliverables.py` dòng 577. |
| 2 | 86 | Ví dụ thác nước "2,4 → +4,1 → Thứ Bảy +1,2 → 7,7" | Số tự đặt, không có trên Web. Ngày được giải thích là Thứ Hai, không phải Thứ Bảy. | "Ví dụ thật trên Web, mã FOODS_1_004 tại TX_2, Thứ Hai 23/05/2016: mức nền 1,68 sản phẩm → doanh số TB 28 ngày +2,92 → TB 7 ngày +0,88 → TB 14 ngày +0,72 → nhóm nhu cầu +0,53 → các yếu tố đẩy lên khác +0,66 → Thứ Hai −0,32 → các yếu tố còn lại −0,11 → dự báo 6,96 sản phẩm." |
| 3 | 167 (Câu 13) | "ngày 15/05/2016 không phải ngày lễ hay có giảm giá... đột biến mua gom cục bộ" | **15/05/2016 là ngày SNAP của Texas** (`snap_state_day = 1`), mô hình có biết cờ này. Và đây không phải một ngày lẻ: từ 13/05 mức bán đã nhảy lên (40, 32, 87, 32, 12, 20, 21, 26, 43, 31). 3 trong 5 ca sai nặng nhất là chính mã này. | "Ngày đó không phải lễ và không giảm giá, nhưng là ngày SNAP của Texas. Mô hình biết cờ SNAP nhưng không đoán được quy mô cú nhảy: từ 13/05 mã này chuyển sang một mức bán cao hơn hẳn (trung bình kỳ kiểm thử 16,3 sp/ngày so với 7,5 sp/ngày trong 28 ngày trước mốc). Vì đặc trưng lịch sử bị khóa tại 24/04, mô hình không thấy sự chuyển mức này. Cách khắc phục khi vận hành là chạy lại dự báo mỗi tuần. Nguyên nhân ngoài đời (mua gom, sự kiện địa phương) chỉ là giả thuyết, dữ liệu không chứng minh được." |
| 4 | 192 (Câu 18) | "giải thích chi tiết tại bước dự báo tương lai trên khung đặc trưng..." | Không trả lời câu hỏi "ngày nào". | "Dạ, biểu đồ giải thích cho **ngày dự báo đầu tiên** (`step = 1`), với dữ liệu hiện tại là Thứ Hai 23/05/2016. Ngày này được ghi ngay trên khung giải thích. Đổi tầm nhìn 7, 14 hay 28 ngày thì ngày được giải thích vẫn là ngày 1." |
| 5 | 181 (Câu 15) | `regime_code`: `0,1112` | `global_shap_summary.json` hiện là 0,1096 (Web hiện 0,110). | `0,1096` |
| 6 | 211 (Câu 23) | "nhập con số tồn kho thật và thời gian chờ hàng thật... vào khung What-If **hoặc tệp CSV**" | Tệp CSV tải lên không nhận tồn kho hay lead time. | "...người quản lý nhập trực tiếp tồn kho thật và thời gian chờ hàng thật vào khung What-If. Tệp CSV tải lên chỉ chứa lịch sử bán và giá." |
| 7 | 231 (Câu 26) và 107 | "từ chối doanh số âm hoặc **giá bán âm**" | Dòng có số lượng âm bị loại. Giá ≤ 0 **không** bị từ chối: nó được coi là thiếu và lấp bằng giá gần nhất. | "...loại dòng có doanh số âm; giá bán bằng 0 hoặc âm được coi là thiếu và lấp bằng giá gần nhất của chính mã đó, có ghi trong thẻ kiểm tra chất lượng..." |
| 8 | 20, 192, 224, 247 | "`p95 < 60 ms`", "`p95 = 58,7 ms`" | Đo lại: p95 69,9 ms (14 ngày), 77,0 ms (28 ngày). Xem Mục 2. | "phản hồi dưới 0,1 giây (p95 khoảng 70–80 ms trên laptop, nhanh hơn ngưỡng 2 giây hơn 25 lần)". Cùng con số cũ ở `docs/01` dòng 471, 499 và `docs/build_all_deliverables.py` dòng 702, 726, 1368, 1580, 1600. |

### 4.2. Nên sửa (không sai hẳn nhưng dễ bị vặn)

| # | Dòng | Vấn đề | Gợi ý |
| :---: | :---: | :--- | :--- |
| 9 | 43 | "Smooth: ngày nào cũng bán" nhưng nhóm Smooth vẫn có 14,6% ngày bằng 0. | "gần như ngày nào cũng bán (khoảng 15% ngày vẫn bằng 0)" |
| 10 | 73 | "dải bất định 80%" dễ bị hiểu là đã đo được 80%. | "dải thiết kế 80% (đo trên Fold 4 phủ 87,6% thực tế)" |
| 11 | 134 (Câu 6) | Đọc như thể cột `is_holiday_event` của CSV tải lên đi vào dự báo tương lai. | "Cờ lễ và SNAP cho các ngày tương lai luôn lấy từ `m5_calendar.csv`; ngoài phạm vi lịch này thì bằng 0. Muốn dùng lễ Việt Nam cần thay lịch và huấn luyện lại." |
| 12 | 152, 155 (Câu 9) | "dẫn đầu tuyệt đối" trong khi chỉ hơn L2 0,4 điểm (48,02 so với 48,42). "Cây quyết định dễ khớp nhiễu" bị chính bảng kết quả bác: Random Forest đạt 67,25%, sát ETS 66,49%. | "đạt WAPE thấp nhất, nhỉnh hơn L2 0,4 điểm". Với Intermittent: "ETS tốt nhất, Random Forest theo sát; ba mô hình boosting kém hơn rõ. Em chưa làm thí nghiệm riêng để khẳng định nguyên nhân." |
| 13 | 205 (Câu 21) | "**Nhóm chúng em** đã phát hiện": đây là đồ án cá nhân. "bất biến" là nói quá. | "Em đã chuẩn hóa công thức... nên tồn kho an toàn gần như không đổi theo tầm nhìn xem (103/120 mã giữ nguyên, 17 mã lệch 1 sản phẩm)." |
| 14 | 57, 63 | "chống rò rỉ 100%", "an toàn tuyệt đối" mâu thuẫn nhẹ với chính Câu 3 (bộ lọc 156 tuần giá là lọc có nhìn tới cuối kỳ). | "Ở bước tạo đặc trưng, không có doanh số hay giá tương lai lọt vào (có test tự động). Giới hạn còn lại nằm ở bước chọn mã, xem Câu 3." |
| 15 | 110, 230 | Tên tab khác màn hình, Dự sẽ tìm không ra. | Tên thật: **Đối sánh mô hình · Sai số theo nhóm · Ca lỗi trung thực · SHAP toàn cục & độ ổn định · Thử CSV mới · Sổ tay công thức** |

### 4.3. Đã đối chiếu và đúng, giữ nguyên

- Quy mô dữ liệu: 131.040 dòng, 120 chuỗi, 6 cửa hàng, 36,11% ngày bằng 0, 27 đặc trưng.
- Câu 7 và 8: toàn bộ số WAPE, RMSE, MASE, điểm validation 66,38% so với 67,35%, Tweedie thắng L2 ở cả 3 fold.
- Câu 10 (giải thích sMAPE), Câu 11 (DM = −10,03, Newey-West bậc 6).
- Câu 17: VIF 50,68 / 33,85 / 18,26; Spearman 0,985; Jaccard 0,889; Spearman nhóm 0,981.
- Câu 24: quy tắc 4 mức cảnh báo kho.
- Câu 25: nạp sẵn mô hình trong `lifespan`, 130 cây × 31 lá (chỉ sửa con số p95).
- 12 đường dẫn API.

Độ dễ đọc: tốt. Cách đi từ bài toán tới code rồi mới tới câu hỏi vấn đáp là đúng cho người học trong 3 ngày.

---

## 5. docs/04: Kịch bản thuyết trình, demo 90 giây và Git

### 5.1. Phải sửa

**A. Dòng 56–67, phần Git sẽ hỏng ngay lệnh đầu tiên.** Thư mục dự án chưa hề được `git init` (`fatal: not a git repository`). Dung lượng sẽ đẩy lên khoảng 22 MB, không phải "dưới 15 MB". Dòng 61 ghi "3 lệnh" nhưng liệt kê 4. Thay bằng:

> Thư mục dự án đã có sẵn tệp `.gitignore` (bỏ qua `.venv/`, `node_modules/` và dữ liệu thô nặng), nên phần đẩy lên chỉ khoảng 22 MB. Lần đầu tiên, mở PowerShell tại thư mục dự án và chạy lần lượt:
>
> ```powershell
> git init -b main
> git add .
> git status
> git commit -m "Do an tot nghiep 353 - Ha Quang Du"
> git remote add origin https://github.com/<TEN_GITHUB_CUA_DU>/datn-353-xai-demand-forecasting.git
> git push -u origin main
> ```
>
> Ở lệnh `git status`, nhìn qua danh sách tệp một lần để chắc không có tệp riêng tư, rồi mới chạy `git commit`.

**B. Dòng 29, câu về ca lỗi sai sự thật.** "đột biến 87 sản phẩm không có cờ lễ/khuyến mãi báo trước": ngày đó có cờ SNAP, mà chính Web gọi SNAP là "Khuyến mãi (cờ SNAP trong dữ liệu M5)". Thay bằng:

> `FOODS_3_295__TX_1` ngày `15/05/2016` bán 87 sản phẩm trong khi mô hình đoán 8,9. Ngày đó có cờ SNAP nhưng không có lễ hay giảm giá; từ 13/05 mã này đã chuyển sang mức bán cao hơn hẳn, còn mô hình chỉ biết lịch sử đến 24/04.

Cùng câu cũ ở `docs/build_all_deliverables.py` dòng 1553 (nội dung slide).

**C. Dòng 29 và 44, "p95 < 60 ms" và "cập nhật tức thì dưới 60 ms".** Thay bằng "dưới 0,1 giây". Xem Mục 2.

### 5.2. Nên sửa cho khớp màn hình thật

| Dòng | Kịch bản ghi | Trên màn hình là |
| :---: | :--- | :--- |
| 26 | "chống rò rỉ dữ liệu 100%" | Nên nói "không để doanh số hay giá tương lai lọt vào đặc trưng" (lý do ở mục 14 bên trên) |
| 28 | "Tweedie thắng tuyệt đối ở nhóm bán đều" | Nên nói "thấp nhất ở nhóm bán đều" (hơn L2 0,4 điểm) |
| 41 | "vùng tin cậy P10 - P90" | Chú giải trên biểu đồ: **Khoảng P10–P90**. Đây là khoảng dự báo, khác khoảng tin cậy |
| 44 | khung "Thử kịch bản (What-If)" | **Nếu… thì… (What-If)** |
| 44 | "Lượng nên nhập" | **Đề xuất nhập** |
| 47 | nút "Phân tích dữ liệu" góc trên bên phải | Nút **Chuyên viên Phân tích dữ liệu** ở đầu trang (vị trí trái hay phải tùy độ rộng màn hình) |
| 48 | tab "Nhóm hàng", tab "Ca lỗi" | **Sai số theo nhóm**, **Ca lỗi trung thực** |
| 50 | tab "Tải CSV", chọn tệp từ máy | Tab **Thử CSV mới**. Có sẵn nút **Chạy thử với tệp mẫu**: bấm một lần là xong, không cần mở hộp chọn tệp trước mặt Hội đồng |

### 5.3. Đã thử trên trình duyệt và chạy đúng

Lệnh khởi động ở dòng 10, lọc và chọn `FOODS_1_004 · TX_2`, ba tầm nhìn 7/14/28, dấu Memorial Day, câu giải thích tiếng Việt, thác nước, dòng lưu ý không nhân quả, hai nút xuất CSV, 6 tab phân tích, tệp mẫu 900 dòng / 5 mã với cả 8 mục kiểm tra chất lượng màu xanh, và `/docs`.

---

## 6. Giới hạn của lần kiểm định này

- Chỉ kiểm trên tập con M5 120 chuỗi và máy này. Chưa thử dữ liệu bán lẻ Việt Nam.
- Độ trễ là một lần đo trên máy đang chạy việc khác, sẽ xê dịch theo máy.
- Độ phủ 87,6% đo trên một cửa sổ 28 ngày (Fold 4), chưa đo trên 3 fold còn lại.
- Chưa bấm thử huấn luyện lại đầy đủ từ nút trên Web trong lần này (chỉ chạy test của phần đó).
- Không sửa `ml_pipeline/`, `artifacts/`, `docs/01_*`..`docs/04_*`. Các sửa ở Mục 4 và 5 dành cho Gemini Research áp dụng, kể cả bản `.docx`/`.pptx` sinh từ `docs/build_all_deliverables.py`.

## 7. Chạy lại

```powershell
.venv\Scripts\python.exe -m pytest tests/test_gate2_independent_audit.py backend/test_backend_api.py -q
```
