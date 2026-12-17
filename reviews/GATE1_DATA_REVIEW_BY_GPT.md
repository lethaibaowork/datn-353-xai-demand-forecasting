# Cổng G1: kiểm toán dữ liệu M5 và thiết kế dự báo

Ngày kiểm toán: 17/12/2026. Đây là tập con phân tầng của dữ liệu M5 Walmart thật, không phải toàn bộ M5. Nguồn học thuật ghi trong manifest: Makridakis, Spiliotis & Assimakopoulos (2022), *M5 Accuracy Competition: Results, Findings, and Conclusions*, DOI: 10.1016/j.ijforecast.2021.11.013. Kiểm toán mã và tệp tại chỗ; chưa xác minh lại SHA-256 với kho dữ liệu gốc bên ngoài.

## Số liệu đo trực tiếp từ Parquet

- 131.040 dòng, 120 chuỗi SKU-cửa hàng, mỗi chuỗi 1.092 ngày. Khoảng thực tế: **27/05/2013 đến 22/05/2016**. Chú thích trong mã nói 26/05/2013 là sai lệch một ngày, cần sửa trong phần tài liệu khi đồng bộ.
- Doanh số trung bình 3,105 sản phẩm/ngày; trung vị 1; phân vị 90 là 8; phân vị 99 là 23; tối đa 207. Ngày không bán: **36,108%**.
- Giá bán từ 0,07 đến 12,98 USD; trung vị 2,50; không có giá khuyết. Ngày có sự kiện: **8,059%**; SNAP: **32,967%**; cờ giảm giá: **6,888%**.
- Mỗi nhóm Smooth, Erratic, Intermittent, Lumpy có 30 chuỗi. Tỷ lệ ngày bằng 0 lần lượt khoảng 14,63%; 17,19%; 59,91%; 52,70%. Mỗi ngành FOODS, HOUSEHOLD, HOBBIES có 40 chuỗi.

## Kiểm toán rò rỉ

`prepare_dataset.py` tính tiêu chí chọn chuỗi, ADI và CV² từ ngày trước hoặc bằng 31/01/2016; dùng `cummax` theo chuỗi cho giá tham chiếu. Vì vậy **không thấy rò rỉ doanh số tương lai trong các bước này**. Tuy nhiên bộ lọc đủ 156 tuần giá xem cả giai đoạn, nên thành phần mẫu có **selection lookahead**: biết trước mã nào tiếp tục có giá tới cuối kỳ. Không thể tuyên bố 0% rò rỉ toàn quy trình chuẩn bị dữ liệu. `sku_catalog.json` tính tồn kho mô phỏng từ 28 ngày cuối và chỉ dùng cho demo sau 22/05/2016; không dùng làm đặc trưng backtest.

## Quyết định kỹ thuật

1. Dự báo trực tiếp 28 bước từ từng origin. Biến lag 7/14/21/28, trung bình trượt 7/14/28, độ lệch chuẩn 7/28 và tỷ lệ ngày bán 28 lấy từ lịch sử **tới origin**, giữ cố định suốt 28 bước; không dùng doanh số thật trong cửa sổ kiểm thử để cuốn chiếu.
2. Dùng lịch ngày đích, Fourier tuần/năm và sự kiện lịch có thể biết trước. Giá và chiết khấu ngày tương lai được **đóng băng ở giá origin** trong backtest; mô phỏng thay đổi giá là giả định kịch bản. SNAP/sự kiện tương lai chỉ được dùng nếu lịch đã công bố tại origin; đánh giá này giả định lịch M5 biết trước.
3. Đối sánh L2 với Tweedie (phù hợp mục tiêu không âm, nhiều số 0), cùng baseline mùa, ETS, Random Forest và XGBoost. Chọn mô hình điểm bằng WAPE trên holdout, không khẳng định Tweedie thắng trước khi có số chạy.
4. Fit mã danh mục riêng trên train từng fold. Giữ Fold 4 làm holdout cuối; kiểm tra theo tầm nhìn 7/14/28, nhóm nhu cầu và ngành hàng. Báo cáo sai số lớn và giới hạn dữ liệu phân tầng khi diễn giải.

## Điều kiện cần ghi trong báo cáo

M5 là dữ liệu bán lẻ Mỹ, không đại diện mặc nhiên cho doanh nghiệp Việt Nam. Giá tương lai, kế hoạch khuyến mãi và tồn kho thật chưa có. Tồn kho trong catalog là mô phỏng. Kiểm định Diebold-Mariano trên bản ghi SKU-ngày gộp chỉ mang tính tham khảo vì phụ thuộc chéo; cần kiểm định theo chuỗi hoặc bootstrap theo SKU trước khi kết luận học thuật mạnh.
