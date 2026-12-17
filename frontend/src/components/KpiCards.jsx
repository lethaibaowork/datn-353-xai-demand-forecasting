import { num } from '../format.js'

function Card({ label, value, unit, children }) {
  return (
    <div className="kpi">
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}{unit && <span className="kpi-unit">{unit}</span>}</div>
      <div className="kpi-sub">{children}</div>
    </div>
  )
}

/** Hàng thẻ số liệu trên cùng: trả lời nhanh "sắp bán bao nhiêu, phải nhập gì, tin được tới đâu". */
export default function KpiCards({ plan, horizon, model, latencyMs }) {
  const rows = plan?.items ?? []
  const counts = plan?.status_counts ?? {}
  const demand = rows.reduce((sum, r) => sum + r.forecast_sum, 0)
  const order = rows.reduce((sum, r) => sum + r.recommended_order_qty, 0)
  const critical = counts.CRITICAL_REORDER ?? 0
  const soon = counts.REORDER_SOON ?? 0
  return (
    <div className="kpi-row">
      <Card label={`Dự báo nhu cầu ${horizon} ngày tới`} value={plan ? num(demand) : '…'} unit=" sp">
        Cộng {num(rows.length)} mã hàng – cửa hàng đang lọc
      </Card>
      <Card label="Mã cần lên đơn nhập" value={plan ? num(critical + soon) : '…'} unit={plan ? ` / ${num(rows.length)}` : ''}>
        {num(critical)} cần nhập gấp · {num(soon)} sắp phải nhập
      </Card>
      <Card label="Tổng lượng đề xuất nhập" value={plan ? num(order) : '…'} unit=" sp">
        Đủ bán {horizon} ngày + thời gian chờ hàng + tồn an toàn
      </Card>
      <Card label="Sai số mô hình (WAPE)" value={model?.available ? num(model.wape, 2) : '–'} unit={model?.available ? '%' : ''}>
        {model?.available ? (
          <>
            Giảm <b>{num(model.wape_improvement_pct, 1)}%</b> so với Seasonal Naive ({num(model.baseline_wape, 2)}%)
            <br />100% − WAPE = {num(model.accuracy_100_minus_wape, 1)}%
          </>
        ) : 'Chưa có kết quả kiểm thử mô hình'}
      </Card>
      <Card label="Tốc độ dự báo + giải thích" value={latencyMs != null ? num(latencyMs) : '…'} unit=" ms">
        Lượt gần nhất. Đề cương yêu cầu p95 ≤ 2.000 ms
      </Card>
    </div>
  )
}
