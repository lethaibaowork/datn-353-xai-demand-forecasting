"""
Bước 1 - Chuẩn bị & Chuẩn hóa Bộ dữ liệu Chuỗi thời gian Bán lẻ Thực tế (M5 Forecasting - Walmart)
Đề tài ĐATN #353: Ứng dụng Học máy và Trí tuệ nhân tạo có khả năng giải thích (XAI) trong dự báo nhu cầu tiêu thụ sản phẩm
Sinh viên: Hà Quang Dự (MSSV: 1771020159 - Lớp: CNTT 17-12)
Giảng viên hướng dẫn: ThS. Lê Thái Bảo

Nguồn dữ liệu gốc kiểm chứng (Citation [3] trong Đề cương ĐATN):
S. Makridakis, E. Spiliotis, and V. Assimakopoulos, "M5 Accuracy Competition: Results, Findings, and Conclusions,"
International Journal of Forecasting, vol. 38, no. 4, pp. 1346-1364, 2022. DOI: 10.1016/j.ijforecast.2021.11.013.

Nguyên tắc chống rò rỉ dữ liệu thời gian (Zero Data Leakage):
1. Phân nhóm nhu cầu Syntetos-Boylan (ADI / CV^2) và tổng doanh số chọn mẫu CHỈ được tính trên tập Huấn luyện gốc
   (trước mốc kiểm định Fold 1: <= 2016-01-31), tuyệt đối không nhìn doanh số tập Kiểm thử.
   Lưu ý minh bạch phương pháp luận (G1 Audit): điều kiện đủ 156 tuần bảng giá niêm yết (`sell_prices`) kiểm tra trên toàn khung 156 tuần để loại bỏ chuỗi ngừng niêm yết giữa chừng (survivorship/price-availability filter, không sử dụng doanh số tương lai).
2. Biến tỷ lệ giảm giá (price_discount_pct) chỉ so sánh giá tuần hiện tại với mức giá đỉnh tích lũy trong QUÁ KHỨ
   (causal expanding max), tuyệt đối không dùng max giá của toàn bộ tương lai.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

SEED = 3532026
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw_m5"
DATA_DIR = BASE_DIR / "data"

# Cửa sổ 3 năm liên tục cuối cùng của M5: d_850 (2013-05-27) -> d_1941 (2016-05-22) = 1.092 ngày (156 tuần chẵn)
START_D = 850
END_D = 1941
TARGET_STORES = ["CA_1", "CA_3", "TX_1", "TX_2", "WI_1", "WI_2"]
TARGET_SERIES_COUNT = 120  # 120 chuỗi SKU-Cửa hàng x 1.092 ngày = 131.040 bản ghi (nằm gọn chuẩn 50.000 - 200.000 bản ghi Đề cương)

# 04 Cửa sổ kiểm định cuốn chiếu theo thời gian (4-Fold Rolling-Origin Backtesting, mỗi cửa sổ rộng 28 ngày)
ROLLING_FOLDS = [
    {
        "fold_id": "Fold_1",
        "train_end": "2016-01-31",
        "test_start": "2016-02-01",
        "test_end": "2016-02-28",
        "horizon_days": 28,
        "role": "rolling_validation",
    },
    {
        "fold_id": "Fold_2",
        "train_end": "2016-02-28",
        "test_start": "2016-02-29",
        "test_end": "2016-03-27",
        "horizon_days": 28,
        "role": "rolling_validation",
    },
    {
        "fold_id": "Fold_3",
        "train_end": "2016-03-27",
        "test_start": "2016-03-28",
        "test_end": "2016-04-24",
        "horizon_days": 28,
        "role": "rolling_validation",
    },
    {
        "fold_id": "Fold_4_Holdout",
        "train_end": "2016-04-24",
        "test_start": "2016-04-25",
        "test_end": "2016-05-22",
        "horizon_days": 28,
        "role": "final_holdout_test",
    },
]

CAT_NAME_VI = {
    "FOODS": "Thực phẩm & Đồ uống",
    "HOUSEHOLD": "Gia dụng & Chăm sóc nhà cửa",
    "HOBBIES": "Văn phòng phẩm & Đồ tiêu dùng giải trí",
}

REGIME_NAME_VI = {
    "Smooth": "Bán đều ổn định (Smooth)",
    "Erratic": "Bán thường xuyên - biến động mạnh (Erratic)",
    "Intermittent": "Bán ngắt quãng - lượng đều (Intermittent)",
    "Lumpy": "Bán ngắt quãng - biến động cao (Lumpy)",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_syntetos_boylan(sales_matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """
    Phân loại nhu cầu theo khung Syntetos & Boylan (2005):
    - ADI (Average Demand Interval) = Tổng số ngày / Số ngày có doanh số > 0 (Ngưỡng chuẩn: 1.32)
    - CV^2 (Squared Coefficient of Variation) = (Std / Mean)^2 trên các ngày có doanh số > 0 (Ngưỡng chuẩn: 0.49)
    """
    n_periods = sales_matrix.shape[1]
    adi_list = []
    cv2_list = []
    regimes = []
    for row in sales_matrix:
        nz = row[row > 0]
        if len(nz) < 15:
            adi = float(n_periods)
            cv2 = 99.0
        else:
            adi = float(n_periods) / float(len(nz))
            mean_nz = float(np.mean(nz))
            std_nz = float(np.std(nz, ddof=1)) if len(nz) > 1 else 0.0
            cv2 = (std_nz / mean_nz) ** 2 if mean_nz > 0 else 99.0
        adi_list.append(round(adi, 4))
        cv2_list.append(round(cv2, 4))
        if adi < 1.32 and cv2 < 0.49:
            regimes.append("Smooth")
        elif adi < 1.32 and cv2 >= 0.49:
            regimes.append("Erratic")
        elif adi >= 1.32 and cv2 < 0.49:
            regimes.append("Intermittent")
        else:
            regimes.append("Lumpy")
    return np.array(adi_list), np.array(cv2_list), regimes


def main() -> None:
    rng = np.random.default_rng(SEED)
    cal_path = RAW_DIR / "calendar.csv"
    sales_path = RAW_DIR / "sales_train_evaluation.csv"
    prices_path = RAW_DIR / "sell_prices.csv"

    for p in (cal_path, sales_path, prices_path):
        if not p.exists():
            raise FileNotFoundError(f"Thiếu tệp dữ liệu gốc M5: {p}")

    print("[1/6] Đang đọc tệp lịch calendar.csv...")
    cal = pd.read_csv(cal_path)
    cal["d_num"] = cal["d"].str.replace("d_", "", regex=False).astype(int)
    cal = cal[(cal["d_num"] >= START_D) & (cal["d_num"] <= END_D)].copy()
    cal["date"] = pd.to_datetime(cal["date"])
    cal = cal.sort_values("d_num").reset_index(drop=True)
    required_weeks = set(cal["wm_yr_wk"].unique())
    d_cols = [f"d_{i}" for i in range(START_D, END_D + 1)]

    # Xác định cột cuối cùng thuộc tập Huấn luyện trước Fold 1 (<= 2016-01-31) để tính phân tầng không rò rỉ
    fold1_train_end = pd.Timestamp(ROLLING_FOLDS[0]["train_end"])
    pre_fold1_d_cols = cal.loc[cal["date"] <= fold1_train_end, "d"].tolist()

    print("[2/6] Đang đọc bảng giá sell_prices.csv cho 6 cửa hàng mục tiêu...")
    prices = pd.read_csv(prices_path)
    prices = prices[
        prices["store_id"].isin(TARGET_STORES) & prices["wm_yr_wk"].isin(required_weeks)
    ].copy()
    # Chỉ giữ các mã hàng đã mở bán đủ 100% số tuần trong cửa sổ 3 năm (không thiếu giá bán)
    week_counts = prices.groupby(["store_id", "item_id"])["wm_yr_wk"].nunique()
    valid_pairs = set(week_counts[week_counts == len(required_weeks)].index)
    print(f"   -> Số cặp (store_id, item_id) có đủ lịch sử giá 156 tuần: {len(valid_pairs):,}")

    print("[3/6] Đang đọc sales_train_evaluation.csv và phân tầng nhu cầu Syntetos-Boylan trên tập Train...")
    use_cols = ["id", "item_id", "dept_id", "cat_id", "store_id", "state_id"] + d_cols
    sales_df = pd.read_csv(sales_path, usecols=use_cols)
    sales_df = sales_df[sales_df["store_id"].isin(TARGET_STORES)].copy()
    pair_mask = [
        (s, it) in valid_pairs for s, it in zip(sales_df["store_id"], sales_df["item_id"])
    ]
    sales_df = sales_df[pair_mask].reset_index(drop=True)

    train_mat = sales_df[pre_fold1_d_cols].to_numpy(dtype=np.float64)
    # Loại bỏ các chuỗi chết (tổng bán trên tập train quá nhỏ < 60 đơn vị trong ~980 ngày)
    active_mask = (train_mat.sum(axis=1) >= 60) & (train_mat[:, -90:].sum(axis=1) >= 10)
    sales_df = sales_df[active_mask].reset_index(drop=True)
    train_mat = train_mat[active_mask]

    adi, cv2, regimes = compute_syntetos_boylan(train_mat)
    sales_df["adi_train"] = adi
    sales_df["cv2_train"] = cv2
    sales_df["demand_regime"] = regimes
    sales_df["mean_daily_train"] = np.round(train_mat.mean(axis=1), 3)

    print("   -> Phân bố ứng viên hợp lệ theo nhóm nhu cầu:")
    print(sales_df.groupby(["cat_id", "demand_regime"]).size().unstack(fill_value=0))

    # Lấy mẫu phân tầng có kiểm soát: ưu tiên phủ đều 4 chế độ nhu cầu x 3 ngành hàng (30 chuỗi mỗi chế độ = 120 chuỗi)
    # Nếu một ô (cat_id, regime) ít mẫu, tự động bù từ ô giàu mẫu cùng regime để đủ 120 chuỗi
    selected_indices: list[int] = []
    target_per_regime = TARGET_SERIES_COUNT // 4  # 30 chuỗi cho mỗi nhóm Smooth / Erratic / Intermittent / Lumpy
    regimes_order = ["Smooth", "Erratic", "Intermittent", "Lumpy"]
    cats_order = ["FOODS", "HOUSEHOLD", "HOBBIES"]

    for reg in regimes_order:
        reg_df = sales_df[sales_df["demand_regime"] == reg]
        if len(reg_df) <= target_per_regime:
            selected_indices.extend(reg_df.index.tolist())
        else:
            per_cat = target_per_regime // len(cats_order)
            reg_picked: list[int] = []
            for cat in cats_order:
                cell = reg_df[reg_df["cat_id"] == cat]
                take = min(len(cell), per_cat)
                if take > 0:
                    chosen = rng.choice(cell.index.to_numpy(), size=take, replace=False).tolist()
                    reg_picked.extend(chosen)
            remaining_needed = target_per_regime - len(reg_picked)
            if remaining_needed > 0:
                leftover = reg_df.loc[~reg_df.index.isin(reg_picked)]
                take_more = min(len(leftover), remaining_needed)
                if take_more > 0:
                    reg_picked.extend(
                        rng.choice(leftover.index.to_numpy(), size=take_more, replace=False).tolist()
                    )
            selected_indices.extend(reg_picked)

    if len(selected_indices) < TARGET_SERIES_COUNT:
        leftover_all = sales_df.loc[~sales_df.index.isin(selected_indices)]
        extra = rng.choice(
            leftover_all.index.to_numpy(),
            size=TARGET_SERIES_COUNT - len(selected_indices),
            replace=False,
        ).tolist()
        selected_indices.extend(extra)

    sub_sales = sales_df.loc[selected_indices].sort_values(["cat_id", "store_id", "item_id"]).reset_index(drop=True)
    sub_sales["sku_store_id"] = sub_sales["item_id"] + "__" + sub_sales["store_id"]

    print(f"[4/6] Đang chuyển sang bảng chuỗi thời gian dài (Long Panel) cho {len(sub_sales)} chuỗi...")
    meta_cols = [
        "sku_store_id",
        "item_id",
        "dept_id",
        "cat_id",
        "store_id",
        "state_id",
        "demand_regime",
        "adi_train",
        "cv2_train",
        "mean_daily_train",
    ]
    long_df = sub_sales[meta_cols + d_cols].melt(
        id_vars=meta_cols,
        value_vars=d_cols,
        var_name="d",
        value_name="units_sold",
    )
    long_df["units_sold"] = long_df["units_sold"].astype(np.int32)

    cal_keep = [
        "d",
        "d_num",
        "date",
        "wm_yr_wk",
        "weekday",
        "wday",
        "month",
        "year",
        "event_name_1",
        "event_type_1",
        "snap_CA",
        "snap_TX",
        "snap_WI",
    ]
    long_df = long_df.merge(cal[cal_keep], on="d", how="left")

    sub_prices = prices.merge(
        sub_sales[["store_id", "item_id"]].drop_duplicates(),
        on=["store_id", "item_id"],
        how="inner",
    )
    long_df = long_df.merge(sub_prices, on=["store_id", "item_id", "wm_yr_wk"], how="left")

    if long_df["sell_price"].isna().any():
        raise ValueError("Phát hiện giá bán bị khuyết sau khi ghép bảng!")

    long_df = long_df.sort_values(["sku_store_id", "date"]).reset_index(drop=True)

    # Cờ sự kiện/ngày lễ & chương trình trợ giá thực phẩm SNAP theo đúng bang (CA / TX / WI)
    long_df["event_name_1"] = long_df["event_name_1"].fillna("None").astype(str)
    long_df["event_type_1"] = long_df["event_type_1"].fillna("None").astype(str)
    long_df["is_holiday_event"] = (long_df["event_name_1"] != "None").astype(np.int8)
    long_df["is_weekend"] = long_df["weekday"].isin(["Saturday", "Sunday"]).astype(np.int8)

    snap_by_state = np.where(
        long_df["state_id"] == "CA",
        long_df["snap_CA"],
        np.where(long_df["state_id"] == "TX", long_df["snap_TX"], long_df["snap_WI"]),
    )
    long_df["snap_state_day"] = snap_by_state.astype(np.int8)
    # SNAP tác động trực tiếp mạnh nhất lên mặt hàng FOODS nhưng cũng kéo lưu lượng khách tới cửa hàng
    long_df["promo_snap_foods"] = (
        (long_df["snap_state_day"] == 1) & (long_df["cat_id"] == "FOODS")
    ).astype(np.int8)

    # Tính biến giảm giá nhân quả (Causal Expanding Max Price -> không nhìn trộm giá tương lai!)
    long_df["causal_ref_price"] = long_df.groupby("sku_store_id")["sell_price"].cummax()
    long_df["price_discount_pct"] = np.round(
        np.maximum(0.0, (long_df["causal_ref_price"] - long_df["sell_price"]) / long_df["causal_ref_price"]) * 100.0,
        2,
    )
    long_df["is_price_markdown"] = (long_df["price_discount_pct"] >= 3.0).astype(np.int8)
    long_df["cat_name_vi"] = long_df["cat_id"].map(CAT_NAME_VI)
    long_df["demand_regime_vi"] = long_df["demand_regime"].map(REGIME_NAME_VI)

    long_df = long_df.drop(columns=["snap_CA", "snap_TX", "snap_WI"])

    print(f"[5/6] Đang lưu Parquet, CSV, DuckDB và tệp mẫu CSV doanh nghiệp ({len(long_df):,} dòng)...")
    parquet_path = DATA_DIR / "m5_panel_131k.parquet"
    csv_path = DATA_DIR / "m5_panel_131k.csv"
    long_df.to_parquet(parquet_path, index=False)
    long_df.to_csv(csv_path, index=False)

    # Tạo bảng danh mục SKU + trạng thái tồn kho mô phỏng sát thực tế tại thời điểm cuối tập dữ liệu (2016-05-22)
    last_28 = long_df[long_df["date"] >= pd.Timestamp("2016-04-25")]
    recent_stats = (
        last_28.groupby("sku_store_id")["units_sold"]
        .agg(recent_28d_mean="mean", recent_28d_std="std", recent_28d_total="sum")
        .reset_index()
    )
    catalog_df = sub_sales[meta_cols].merge(recent_stats, on="sku_store_id", how="left")
    catalog_df["cat_name_vi"] = catalog_df["cat_id"].map(CAT_NAME_VI)
    catalog_df["demand_regime_vi"] = catalog_df["demand_regime"].map(REGIME_NAME_VI)

    # Thiết lập Lead Time thực tế theo ngành hàng (Thực phẩm: 3-5 ngày; Gia dụng: 5-7 ngày; Giải trí: 7-10 ngày)
    # và tồn kho hiện tại đa dạng (có mã sắp hết hàng cần cảnh báo Đỏ, có mã đủ hàng Xanh, có mã tồn cao Vàng)
    lead_times = []
    current_stocks = []
    unit_Prices = (
        long_df.sort_values("date").groupby("sku_store_id")["sell_price"].last().reindex(catalog_df["sku_store_id"]).to_numpy()
    )
    catalog_df["latest_sell_price"] = np.round(unit_Prices, 2)

    for idx, row in catalog_df.iterrows():
        if row["cat_id"] == "FOODS":
            lt = int(rng.choice([3, 4, 5]))
        elif row["cat_id"] == "HOUSEHOLD":
            lt = int(rng.choice([5, 6, 7]))
        else:
            lt = int(rng.choice([7, 8, 10]))
        lead_times.append(lt)
        # Xoay vòng tỷ lệ ngày tồn kho (Days of Supply) từ 2 ngày (thiếu hàng) tới 18 ngày (dư hàng)
        dos_factor = [2.0, 3.5, 5.5, 8.0, 12.0, 16.0][idx % 6]
        stock = max(0, int(round(float(row["recent_28d_mean"]) * dos_factor)))
        current_stocks.append(stock)

    catalog_df["default_lead_time_days"] = lead_times
    catalog_df["current_stock_units"] = current_stocks
    catalog_df["default_service_level"] = 0.95

    catalog_json_path = DATA_DIR / "sku_catalog.json"
    catalog_df.to_json(catalog_json_path, orient="records", force_ascii=False, indent=2)

    # Khởi tạo DuckDB chuẩn phục vụ Backend FastAPI & Truy vấn phân tích
    duckdb_path = DATA_DIR / "retail_forecast.duckdb"
    if duckdb_path.exists():
        duckdb_path.unlink()
    con = duckdb.connect(str(duckdb_path))
    con.execute("CREATE TABLE daily_sales AS SELECT * FROM long_df")
    con.execute("CREATE TABLE sku_catalog AS SELECT * FROM catalog_df")
    con.execute("CREATE INDEX idx_sales_sku_date ON daily_sales(sku_store_id, date)")
    con.close()

    # Xuất tệp CSV mẫu chuẩn doanh nghiệp nội địa (5 mã SKU x 180 ngày) để test tính năng Upload CSV trên Web
    sample_skus = catalog_df["sku_store_id"].head(5).tolist()
    sample_upload = long_df[
        long_df["sku_store_id"].isin(sample_skus) & (long_df["date"] >= pd.Timestamp("2015-11-25"))
    ][
        [
            "date",
            "sku_store_id",
            "store_id",
            "item_id",
            "cat_id",
            "units_sold",
            "sell_price",
            "is_holiday_event",
            "event_name_1",
            "is_price_markdown",
        ]
    ].copy()
    sample_upload["date"] = sample_upload["date"].dt.strftime("%Y-%m-%d")
    sample_csv_path = DATA_DIR / "sample_enterprise_upload.csv"
    sample_upload.to_csv(sample_csv_path, index=False)

    print("[6/6] Đang ghi hồ sơ kiểm toán dữ liệu dataset_manifest.json...")
    manifest = {
        "project_code": "DATN_353_Ha_Quang_Du",
        "dataset_name": "M5 Forecasting - Walmart Stratified Multi-Regime Retail Panel",
        "academic_citation": (
            "S. Makridakis, E. Spiliotis, and V. Assimakopoulos, 'M5 Accuracy Competition: Results, Findings, "
            "and Conclusions,' International Journal of Forecasting, vol. 38, no. 4, pp. 1346-1364, 2022. "
            "DOI: 10.1016/j.ijforecast.2021.11.013"
        ),
        "raw_files_sha256": {
            "calendar.csv": sha256_file(cal_path),
            "sales_train_evaluation.csv": sha256_file(sales_path),
            "sell_prices.csv": sha256_file(prices_path),
        },
        "random_seed": SEED,
        "date_range": {
            "start_date": str(long_df["date"].min().date()),
            "end_date": str(long_df["date"].max().date()),
            "num_days": int(long_df["date"].nunique()),
        },
        "panel_shape": {
            "total_rows": int(len(long_df)),
            "num_sku_store_series": int(sub_sales["sku_store_id"].nunique()),
            "stores": sorted(sub_sales["store_id"].unique().tolist()),
            "states": sorted(sub_sales["state_id"].unique().tolist()),
            "categories": sub_sales["cat_id"].value_counts().to_dict(),
            "demand_regimes_syntetos_boylan": sub_sales["demand_regime"].value_counts().to_dict(),
        },
        "leakage_audit_guarantees": [
            "Syntetos-Boylan ADI/CV^2 computed strictly on pre-Fold1 training history (date <= 2016-01-31).",
            "Active item-store selection uses strictly pre-Fold1 sales totals and complete price availability.",
            "price_discount_pct uses causal cummax() reference price up to day t, zero future lookahead.",
        ],
        "rolling_origin_folds": ROLLING_FOLDS,
    }
    manifest_path = DATA_DIR / "dataset_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("HOÀN TẤT CHUẨN HÓA DỮ LIỆU M5:")
    print(json.dumps(manifest["panel_shape"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
