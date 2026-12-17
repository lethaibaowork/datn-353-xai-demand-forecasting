import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import FilterBar from '../components/FilterBar.jsx'
import ForecastChart from '../components/ForecastChart.jsx'
import KpiCards from '../components/KpiCards.jsx'
import ReplenishmentTable from '../components/ReplenishmentTable.jsx'
import ShapWaterfall from '../components/ShapWaterfall.jsx'
import WhatIfPanel from '../components/WhatIfPanel.jsx'
import { num } from '../format.js'

const NO_FILTERS = { store_id: '', cat_id: '', demand_regime: '', status: '', q: '' }
const NO_OPTIONS = { stores: [], categories: [], regimes: [], statuses: [] }

/** Vai trò 1: Quản lý Kho & Kinh doanh. Đọc từ trên xuống: tổng quan -> dự báo -> vì sao -> nhập bao nhiêu. */
export default function ManagerView() {
  const [horizon, setHorizon] = useState(14)
  const [filters, setFilters] = useState(NO_FILTERS)
  const [options, setOptions] = useState(NO_OPTIONS)
  const [model, setModel] = useState(null)
  const [plan, setPlan] = useState(null)
  const [sku, setSku] = useState(null)
  const [whatIf, setWhatIf] = useState({})
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const detail = useRef(null)

  useEffect(() => {
    api.catalog(horizon).then((c) => setOptions(c.options)).catch((e) => setError(e.message))
    api.overview(horizon).then((o) => setModel(o.model)).catch((e) => setError(e.message))
  }, [horizon])

  useEffect(() => {
    const controller = new AbortController()
    api.replenishment(horizon, filters, controller.signal)
      .then((data) => {
        setPlan(data)
        setError('')
        // Nếu mã đang xem bị bộ lọc loại ra thì chuyển sang mã gấp nhất còn lại.
        setSku((current) => (data.items.some((r) => r.sku_store_id === current) ? current : data.items[0]?.sku_store_id ?? null))
      })
      .catch((e) => e.name !== 'AbortError' && setError(e.message))
    return () => controller.abort()
  }, [horizon, filters])

  useEffect(() => { setWhatIf({}) }, [sku])

  useEffect(() => {
    if (!sku) { setResult(null); return }
    const controller = new AbortController()
    // Chờ 250 ms để khi kéo thanh trượt, ta không gửi hàng chục yêu cầu liên tiếp.
    const timer = setTimeout(() => {
      api.forecastExplain({ sku_store_id: sku, horizon, ...whatIf }, controller.signal)
        .then((data) => { setResult(data); setError('') })
        .catch((e) => e.name !== 'AbortError' && setError(e.message))
    }, 250)
    return () => { clearTimeout(timer); controller.abort() }
  }, [sku, horizon, whatIf])

  const openSku = (id) => {
    setSku(id)
    detail.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const info = result?.sku_info
  const summary = result?.forecast_summary
  return (
    <>
      <FilterBar options={options} filters={filters} onFilters={setFilters} horizon={horizon} onHorizon={setHorizon}
                 rows={plan?.items ?? []} sku={sku} onSku={setSku} />
      {error && <div className="alert error">{error}</div>}
      <KpiCards plan={plan} horizon={horizon} model={model} latencyMs={result?.latency_ms} />

      <div ref={detail} className="anchor" />
      {result && info ? (
        <>
          {result.engine !== 'ml' && (
            <div className="alert warn">Đang chạy chế độ dự phòng thống kê vì chưa nạp được mô hình. Các con số dưới đây không phải kết quả của LightGBM.</div>
          )}
          <div className="detail-grid">
            <div className="card">
              <div className="card-head">
                <div>
                  <h3>{info.item_id} tại cửa hàng {info.store_id}</h3>
                  <p className="muted">
                    {info.cat_name_vi} · {info.demand_regime_vi} · {summary.horizon} ngày tới dự báo bán khoảng <b>{num(summary.total_p50)} sp</b>
                  </p>
                </div>
              </div>
              <ForecastChart history={result.history_90d} daily={result.forecast_daily} baselineP50={result.baseline?.p50_daily} />
            </div>
            <WhatIfPanel sku={info} values={whatIf} onChange={setWhatIf} onReset={() => setWhatIf({})} result={result} />
          </div>
          <div className="card">
            <div className="card-head"><h3>Vì sao mô hình dự báo con số này?</h3></div>
            <ShapWaterfall explanation={result.local_shap} historicalError={result.historical_error} />
          </div>
        </>
      ) : (
        <div className="card placeholder">{sku ? 'Đang tính dự báo…' : 'Không có mã hàng nào khớp bộ lọc. Hãy nới bộ lọc ở trên.'}</div>
      )}

      <ReplenishmentTable plan={plan} horizon={horizon} filters={filters} selected={sku} onSelect={openSku} />
    </>
  )
}
