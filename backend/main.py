"""
ĐIỂM KHỞI ĐỘNG CỦA ỨNG DỤNG WEB - ĐATN #353 Hà Quang Dự.

Chạy cả Web lẫn API bằng MỘT lệnh, đứng ở thư mục gốc dự án:

    .venv\\Scripts\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

Rồi mở trình duyệt:
    http://127.0.0.1:8000        -> Dashboard (bản React đã build trong frontend/dist)
    http://127.0.0.1:8000/docs   -> Tài liệu API tự sinh (Swagger), bấm thử được từng API

Tệp này cố ý ngắn: mỗi hàm chỉ nhận yêu cầu HTTP, gọi sang `service_adapter.py`, trả kết quả.
Mọi logic (dự báo, SHAP, tồn kho, kiểm tra CSV) nằm bên adapter.
"""
from __future__ import annotations

import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from backend import schemas
from backend.service_adapter import PROJECT_ROOT, ServiceAdapter, SkuNotFound, UploadError

# Một số máy Windows khai báo sai kiểu tệp .js là text/plain, khiến trình duyệt không chạy React.
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")

# Giao diện trang /docs (Swagger UI) để sẵn trên máy. Mặc định FastAPI tải nó từ CDN, mất mạng là trắng trang.
SWAGGER_DIR = Path(__file__).resolve().parent / "static" / "swagger"

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_HORIZONS = (7, 14, 28)


def check_horizon(horizon: int) -> int:
    if horizon not in ALLOWED_HORIZONS:
        raise HTTPException(status_code=422, detail="Tầm nhìn dự báo phải là 7, 14 hoặc 28 ngày.")
    return horizon


def create_app(adapter: ServiceAdapter | None = None, dist_dir: Path | None = None) -> FastAPI:
    """Tạo ứng dụng FastAPI. Bài kiểm thử truyền vào adapter riêng để thử chế độ dự phòng."""
    adapter = adapter or ServiceAdapter()
    dist_dir = dist_dir or PROJECT_ROOT / "frontend" / "dist"

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        adapter.get_ml_service()  # nạp mô hình ngay khi bật server, để lần bấm đầu tiên không phải chờ
        yield

    app = FastAPI(
        title="ĐATN #353 - Dự báo nhu cầu tiêu thụ & AI giải thích được",
        description="API cho Dashboard dự báo nhu cầu bán lẻ (LightGBM + TreeSHAP). Sinh viên: Hà Quang Dự - 1771020159.",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None,  # /docs được khai báo bên dưới, dùng tệp Swagger UI trên máy
        redoc_url=None,  # ReDoc cũng tải từ CDN, đồ án chỉ cần /docs
    )
    app.state.adapter = adapter

    app.mount("/swagger-static", StaticFiles(directory=SWAGGER_DIR), name="swagger-static")

    @app.get("/docs", include_in_schema=False)
    def api_docs() -> HTMLResponse:
        return get_swagger_ui_html(
            openapi_url=app.openapi_url,
            title=app.title + " - API",
            swagger_js_url="/swagger-static/swagger-ui-bundle.js",
            swagger_css_url="/swagger-static/swagger-ui.css",
            swagger_favicon_url="/swagger-static/favicon-32x32.png",
            swagger_ui_parameters={"validatorUrl": None},
        )

    # ------------------------------------------------------------ Lỗi -> câu tiếng Việt
    @app.exception_handler(SkuNotFound)
    async def sku_not_found(_: Request, exc: SkuNotFound) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": f"Không tìm thấy mã hàng - cửa hàng '{exc}' trong danh mục."})

    @app.exception_handler(UploadError)
    async def bad_upload(_: Request, exc: UploadError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": exc.message, "quality": exc.report})

    # ----------------------------------------------------------------- Trạng thái & KPI
    @app.get("/api/health", response_model=schemas.HealthResponse, tags=["Chung"],
             summary="Kiểm tra CSDL và mô hình đã sẵn sàng chưa")
    def health() -> Any:
        return {**adapter.health(), "frontend_built": (dist_dir / "index.html").exists()}

    @app.get("/api/overview", response_model=schemas.OverviewResponse, tags=["Chung"],
             summary="Các thẻ KPI tổng quan")
    def overview(horizon: int = Query(28)) -> Any:
        return adapter.overview(check_horizon(horizon))

    # ------------------------------------------- Vai trò 1: Quản lý Kho & Kinh doanh
    @app.get("/api/catalog", response_model=schemas.CatalogResponse, tags=["Quản lý kho"],
             summary="Danh mục 120 mã hàng - cửa hàng, có bộ lọc")
    def catalog(store_id: str | None = None, cat_id: str | None = None, demand_regime: str | None = None,
                status: str | None = None, q: str | None = None, horizon: int = Query(28)) -> Any:
        return adapter.list_catalog(check_horizon(horizon), store_id=store_id, cat_id=cat_id,
                                    demand_regime=demand_regime, status=status, q=q)

    @app.post("/api/forecast-explain", response_model=schemas.ForecastExplainResponse, tags=["Quản lý kho"],
              summary="Dự báo + dải P10-P90 + tồn kho + giải thích SHAP cho một mã (có What-If)")
    def forecast_explain(body: schemas.ForecastExplainRequest) -> Any:
        return adapter.forecast_explain(body)

    @app.get("/api/replenishment-plan", response_model=schemas.ReplenishmentResponse, tags=["Quản lý kho"],
             summary="Bảng cảnh báo và kế hoạch nhập hàng")
    def replenishment_plan(store_id: str | None = None, cat_id: str | None = None, demand_regime: str | None = None,
                           status: str | None = None, q: str | None = None, horizon: int = Query(28)) -> Any:
        return adapter.replenishment_plan(check_horizon(horizon), store_id=store_id, cat_id=cat_id,
                                          demand_regime=demand_regime, status=status, q=q)

    @app.get("/api/replenishment-plan/export-csv", tags=["Quản lý kho"],
             summary="Xuất kế hoạch nhập hàng ra CSV UTF-8 (mở bằng Excel)")
    def export_replenishment(store_id: str | None = None, cat_id: str | None = None, demand_regime: str | None = None,
                             status: str | None = None, q: str | None = None, horizon: int = Query(28),
                             delimiter: Literal["comma", "semicolon"] = "comma") -> Response:
        plan = adapter.replenishment_plan(check_horizon(horizon), store_id=store_id, cat_id=cat_id,
                                          demand_regime=demand_regime, status=status, q=q)
        content = adapter.rows_to_csv(plan["items"], delimiter=";" if delimiter == "semicolon" else ",")
        filename = f"ke_hoach_nhap_hang_{horizon}_ngay.csv"
        return Response(content=content, media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{filename}"'})

    # ------------------------------------- Vai trò 2: Chuyên viên Phân tích Dữ liệu
    @app.get("/api/analytics/backtest", tags=["Phân tích dữ liệu"],
             summary="Đối sánh mô hình qua 4 cửa sổ thời gian, theo nhóm nhu cầu, ca lỗi")
    def analytics_backtest() -> Any:
        return adapter.backtest()

    @app.get("/api/analytics/global-shap", tags=["Phân tích dữ liệu"],
             summary="SHAP toàn cục, mẫu Beeswarm, độ ổn định giải thích")
    def analytics_global_shap() -> Any:
        return adapter.global_shap()

    @app.post("/api/upload-csv-forecast", tags=["Phân tích dữ liệu"],
              summary="Tải CSV bán hàng mới lên để kiểm tra chất lượng, dự báo và giải thích")
    def upload_csv_forecast(file: UploadFile = File(...), horizon: int = Form(14)) -> Any:
        check_horizon(horizon)
        content = file.file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Tệp lớn hơn 10 MB. Hãy tách nhỏ tệp rồi tải lại.")
        return adapter.upload_forecast(content, horizon)

    @app.get("/api/sample-csv", tags=["Phân tích dữ liệu"], summary="Tải tệp CSV mẫu")
    def sample_csv() -> FileResponse:
        if not adapter.sample_csv_path.exists():
            raise HTTPException(status_code=404, detail="Chưa có tệp data/sample_enterprise_upload.csv.")
        return FileResponse(adapter.sample_csv_path, media_type="text/csv", filename="sample_enterprise_upload.csv")

    @app.post("/api/admin/retrain", tags=["Phân tích dữ liệu"], status_code=202,
              summary="Huấn luyện lại ở nền (thư mục riêng, không ghi đè kết quả chính thức)")
    def start_retrain() -> Any:
        state, started = adapter.retrain.start()
        if not started:
            raise HTTPException(status_code=409, detail="Đang có một lần huấn luyện chạy rồi, hãy chờ nó xong.")
        return state

    @app.get("/api/admin/retrain", tags=["Phân tích dữ liệu"], summary="Trạng thái lần huấn luyện lại gần nhất")
    def retrain_status() -> Any:
        return adapter.retrain.status()

    # -------------------------------------------- Giao diện Web (đặt CUỐI CÙNG)
    # Mọi đường dẫn /api/... phải được khai báo phía trên, vì "/" sẽ nhận tất cả phần còn lại.
    if (dist_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=dist_dir, html=True), name="dashboard")
    else:
        @app.get("/", response_class=HTMLResponse, include_in_schema=False)
        def not_built() -> str:
            return ("<h2>API đã chạy, nhưng giao diện Web chưa được build.</h2>"
                    "<p>Chạy: <code>cd frontend && npm install && npm run build</code> rồi khởi động lại server.</p>"
                    "<p>Tài liệu API: <a href='/docs'>/docs</a></p>")

    return app


app = create_app()
