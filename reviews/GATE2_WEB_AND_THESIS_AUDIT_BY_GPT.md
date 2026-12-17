# G2: Kiểm toán chéo Web và báo cáo 05 chương

**Đồ án #353, Hà Quang Dự · 17/12/2026 · GPT Research**

## Kết luận

**ML và Web đạt kiểm thử; báo cáo Word/PPTX cần đồng bộ số tồn kho trước khi bàn giao.** Kiểm thử `pytest ml_pipeline/test_ml_pipeline.py -v`: 5/5 đạt, không còn cảnh báo pandas. `pytest backend/test_backend_api.py`: 87/87 đạt, còn một cảnh báo deprecation từ Starlette. Lượt chạy cuối `python -m ml_pipeline.run_all` hoàn tất với `random_state=353`; 6 PNG đã kiểm metadata 300 DPI. Khi huấn luyện ETS, `statsmodels` còn phát cảnh báo chia cho 0 ở AIC/BIC trên chuỗi đặc biệt, nhưng lệnh hoàn tất. Kết quả báo cáo hiện có chưa đồng bộ với `artifacts/inventory/replenishment_plan_28d.json` mới.

## 1. Kiểm toán tầng Web

| Mục | Bằng chứng trong mã | Kết luận |
|---|---|---|
| SHAP log sang sản phẩm | `backend/service_adapter.py`, `logarithmic_mean` và `build_explanation`: với $b=e^{\phi_0}$, $y=e^{\phi_0+\sum\phi_i}$, $L(y,b)=(y-b)/(\ln y-\ln b)$ và $\Delta_i=L\phi_i$, do đó $b+\sum\Delta_i=y$ | Đúng về đại số khi đầu ra dương và `detect_link` xác nhận log. Đây là phân bổ hiển thị, không phải quan hệ nhân quả. |
| DuckDB | `backend/service_adapter.py` mở `duckdb.connect(..., read_only=True)` cho truy vấn rồi đóng | Đúng thiết kế đọc dữ liệu, tránh ghi đè DB. |
| CSV | `_read_csv_bytes` nhận UTF-8 BOM, dấu `,` hoặc `;`; `clean_upload` kiểm ngày, số bán âm, dòng trùng, ngày thiếu và 29 ngày lịch sử | Đạt các kiểm thử backend. Cột `snap_state_day` nếu CSV ngoài có sẵn chưa được `clean_upload` giữ lại; cần Claude bổ sung nếu muốn bảo toàn đầy đủ lịch SNAP tùy chỉnh. |
| Retrain cô lập | `RetrainManager` chép mã và ba tệp dữ liệu vào `backend/.retrain_runs/latest`, chạy riêng và chỉ so chỉ số với bản chính thức | Không ghi đè artifacts chính. **Điểm cần sửa:** danh sách `DATA_FILES` chưa có `m5_calendar.csv`; bản retrain sẽ dùng mặc định lịch 0 khi tạo kế hoạch tồn kho. Cần chép thêm tệp này và kiểm tra lại retrain. |
| Giao diện | `frontend/src` có hai luồng Quản lý / Phân tích, biểu đồ dự báo, Waterfall, What-If, bảng nhập hàng và tải CSV | Có cấu trúc khớp mô tả; kiểm toán này dựa vào mã và 87 bài test API, chưa đo lại trực quan từng màn hình. Chuyển vai trò chỉ đổi giao diện, không xác thực API. |

## 2. Đối chiếu số liệu và công thức báo cáo

Nguồn số: `artifacts/metrics/backtest_summary.json`, `artifacts/shap/global_shap_summary.json`, `artifacts/inventory/replenishment_plan_28d.json` sau chạy lại pipeline.

| Mục | Báo cáo | Artifact / phép tính độc lập | Đánh giá |
|---|---:|---:|---|
| Dữ liệu | 131.040 dòng, 120 chuỗi, 1.092 ngày | Trùng manifest và panel | Đúng |
| Chọn Tweedie | WAPE validation 66,38% so L2 67,35% | Trung bình 3 fold: 66,380% so 67,351% | Đúng; holdout không dùng chọn mô hình |
| Holdout Tweedie | WAPE 64,34%; RMSE 3,709; MASE 0,867 | 64,3368%; 3,708999; 0,867234 | Đúng |
| Cải thiện so Naive | WAPE 19,22%; RMSE 21,18% | 19,2230%; 21,1757% | Đúng |
| Nhóm Intermittent | ETS 66,49% thấp hơn Tweedie 74,55% | Trùng artifact | Đúng; tránh tuyên bố Tweedie thắng mọi nhóm |
| SHAP ổn định | Spearman 0,985; Top-5 Jaccard 0,889 | 0,985144; 0,888889 | Đúng; không chứng minh độ ổn định cho mọi dữ liệu |
| Công thức SS | $\sigma_{ngày}=\max(0,\sum P90-\sum P10)/(2\cdot1,28155\cdot h)$, $SS=\lceil z\sigma_{ngày}\sqrt L\rceil$ | Trùng mã mới, h được chặn tối thiểu 1 | Đúng; giả định ngày độc lập và xấp xỉ phân phối chuẩn chưa được kiểm chứng riêng |
| SHAP LMDI | $\phi_i$ ở thang log, $\Delta_i=L\phi_i$ ở đơn vị sản phẩm | Trùng backend | Đúng về phép phân bổ, không phải nhân quả |

### Bảng 4.9 phải thay bằng số mới

| Tầm nhìn | Tổng P50 | SS trung bình/mã | ROP trung bình/mã | Tổng nhập khuyến nghị | Gấp / Sắp / Đủ / Dư |
|---:|---:|---:|---:|---:|---|
| 7 ngày | 2.627,3 | 10,02 | 28,78 | 3.414 | 53 / 35 / 32 / 0 |
| 14 ngày | 5.319,0 | 10,10 | 29,10 | 6.097 | 55 / 34 / 31 / 0 |
| 28 ngày | 10.722,2 | 10,16 | 29,27 | 11.521 | 55 / 34 / 31 / 0 |

**Việc Gemini cần sửa trước khi chạy `docs/build_all_deliverables.py`:** thay toàn bộ Bảng 4.9 và câu ngay dưới bảng đang ghi SS `25,7–51,1`; thay các tổng P50, ROP, lượng nhập và trạng thái tương ứng ở Word/PPTX. Tìm toàn tài liệu các số cũ `5.263,9`, `10.575,8`, `5.246`, `9.140`, `16.265`. Nêu rõ lịch M5 chỉ có đến 19/06/2016; dự báo 28 ngày sau 22/05/2016 vẫn nằm trong phạm vi lịch. Số backtest không thay đổi vì sửa này chỉ tác động suy luận và tồn kho.

### Điểm cần diễn đạt thận trọng

1. Câu “đạt toàn bộ 05 tiêu chí” cần giữ điều kiện: chọn mẫu theo đủ 156 tuần giá xem toàn kỳ là selection lookahead, dù đặc trưng và nhãn trong từng fold không đọc doanh số tương lai. Không nên gọi toàn quy trình là “không rò rỉ 100%” khi chưa đánh giá tác động bộ lọc.
2. “Chính xác 100%” cho TreeSHAP nên giới hạn là tính chất cộng tính/chính xác theo mô hình cây và cấu hình explainer đang dùng; không đồng nghĩa giải thích nhân quả hoặc đúng 100% cơ chế bán hàng.
3. Số p95 58,7 ms là phép đo API trong biên bản G1, không phải số được lưu trong ba artifact. Chưa đo lại ở G2; nêu rõ điều kiện máy và N=100. Tương tự thời gian retrain 114,3 giây là số đo G1, không nằm trong artifact.
4. `LightGBM_Quantile_P10/P90` chưa có kiểm định coverage thực nghiệm, nên không khẳng định dải P10–P90 “bao phủ 80%” trên holdout; chỉ là mức phân vị mục tiêu danh nghĩa. Công thức SS là chính sách mô phỏng.
5. Câu “tín hiệu khuyến mãi” phải ghi là giảm giá suy từ giá tham chiếu nhân quả (`cummax`), không phải chiến dịch quảng cáo M5 công bố. What-If là độ nhạy mô hình theo tương quan, không phải hiệu ứng can thiệp.

## 3. Kiểm tra 09 tài liệu tham khảo

Đã đối chiếu tiêu đề, tác giả, năm và DOI/URL với trang nhà xuất bản hoặc kho học thuật. Các mục [1]–[9] trong báo cáo có định danh khớp. Phạm vi nguồn hỗ trợ được ghi dưới đây để tránh dùng trích dẫn quá rộng.

| # | Tài liệu và nguồn đối chiếu | Nguồn hỗ trợ |
|---:|---|---|
| 1 | Lundberg & Lee (2017), [NeurIPS](https://proceedings.neurips.cc/paper_files/paper/2017/hash/8a20a8621978632d76c43dfd28b67767-Abstract.html) | Khung SHAP và tính cộng tính giải thích; không chứng minh quan hệ nhân quả. |
| 2 | Lundberg et al. (2020), [Nature Machine Intelligence, DOI 10.1038/s42256-019-0138-9](https://www.nature.com/articles/s42256-019-0138-9) | Giải thích mô hình cây từ cục bộ đến toàn cục. |
| 3 | Makridakis et al. (2022), [International Journal of Forecasting, DOI 10.1016/j.ijforecast.2021.11.013](https://www.sciencedirect.com/science/article/abs/pii/S0169207021001874) | Bối cảnh M5; không hỗ trợ trực tiếp các số liệu của mẫu 120 chuỗi trong đồ án. |
| 4 | Chen & Guestrin (2016), [KDD, DOI 10.1145/2939672.2939785](https://www.kdd.org/kdd2016/papers/files/rfp0697-chenAemb.pdf) | Thuật toán XGBoost. |
| 5 | Hyndman & Athanasopoulos (2021), [OTexts, bản 3](https://otexts.com/fpp3/) | Chỉ số sai số và các phương pháp dự báo thống kê. |
| 6 | Ke et al. (2017), [NeurIPS](https://papers.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html) | Thuật toán LightGBM. |
| 7 | Syntetos, Boylan & Croston (2005), [JORS, DOI 10.1057/palgrave.jors.2601841](https://orca.cardiff.ac.uk/id/eprint/65453/) | Phân loại chế độ nhu cầu ADI–CV²; ngưỡng cần gắn với quy ước nghiên cứu, không xem là định luật phổ quát. |
| 8 | Diebold & Mariano (1995), [JBES, DOI 10.1080/07350015.1995.10524599](https://www.tandfonline.com/doi/abs/10.1080/07350015.1995.10524599) | Kiểm định chênh lệch độ chính xác; p-value trong đồ án chỉ tham khảo vì gộp phụ thuộc chéo nhiều chuỗi. |
| 9 | Ang (2005), [Energy Policy, DOI 10.1016/j.enpol.2003.10.010](https://www.sciencedirect.com/science/article/pii/S0301421503003136) | Trung bình logarit LMDI; cách áp dụng vào SHAP của đồ án là phép chuyển đổi đại số riêng, không phải kết quả thực nghiệm của Ang. |

## 4. Công việc còn mở tại G2

- Claude: chép `m5_calendar.csv` vào bản retrain cô lập; bảo toàn `snap_state_day` trong CSV và kiểm thử. Phần này nằm ngoài phạm vi tệp GPT được phép sửa.
- Gemini: đồng bộ bảng tồn kho, lời diễn giải, Word/PPTX từ artifact mới; kiểm lại số hình và chú thích sau khi dựng tài liệu.
- GPT: đã xác nhận 6 PNG cuối đúng 300 DPI và kiểm thử ML 5/5 đạt, không còn cảnh báo pandas.
