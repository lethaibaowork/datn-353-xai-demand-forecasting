import { useRef, useState } from 'react'
import { api } from '../../api.js'
import ForecastChart from '../../components/ForecastChart.jsx'
import ShapWaterfall from '../../components/ShapWaterfall.jsx'
import { HORIZONS } from '../../components/FilterBar.jsx'
import { dateVi, num } from '../../format.js'

function Quality({ report }) {
  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h3>Kiểm tra chất lượng tệp</h3>
          {report.date_min && <p className="muted">{num(report.rows_in)} dòng · dữ liệu từ {dateVi(report.date_min)} đến {dateVi(report.date_max)} · {num(report.sku_forecasted)} mã được dự báo</p>}
        </div>
      </div>
      <ul className="checks">
        {(report.checks ?? []).map((c) => (
          <li key={c.label} className={c.status}>
            <i aria-hidden="true">{c.status === 'ok' ? '✓' : '!'}</i>
            <b>{c.label}</b>
            <span>{c.detail}</span>
          </li>
        ))}
      </ul>
      {report.skipped?.length > 0 && (
        <div className="alert warn">
          <b>Các mã bị bỏ qua:</b>
          <ul>{report.skipped.map((s) => <li key={s.sku_store_id}>{s.sku_store_id}: {s.reason}</li>)}</ul>
        </div>
      )}
    </div>
  )
}

/** Câu hỏi của tab này: nếu doanh nghiệp đưa dữ liệu bán hàng của họ vào thì hệ thống làm gì? */
export default function CsvUpload() {
  const [horizon, setHorizon] = useState(14)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [response, setResponse] = useState(null)
  const [report, setReport] = useState(null)
  const [selected, setSelected] = useState('')
  const [fileName, setFileName] = useState('')
  const input = useRef(null)

  const run = async (getFile) => {
    setBusy(true)
    setError('')
    setResponse(null)
    setReport(null)
    try {
      const file = await getFile()
      setFileName(file.name)
      const data = await api.uploadCsv(file, horizon)
      setResponse(data)
      setReport(data.quality)
      setSelected(data.forecasts[0]?.sku_store_id ?? '')
    } catch (e) {
      setError(e.message)
      if (e.body?.quality?.skipped) setReport(e.body.quality)
    } finally {
      setBusy(false)
    }
  }

  const item = response?.forecasts.find((f) => f.sku_store_id === selected)
  return (
    <>
      <div className="card">
        <div className="card-head">
          <div>
            <h3>Thử dự báo với tệp CSV bán hàng</h3>
            <p className="muted">
              Cần các cột: <code>date</code>, <code>sku_store_id</code>, <code>cat_id</code>, <code>store_id</code>, <code>units_sold</code>, <code>sell_price</code>.
              Mỗi mã cần ít nhất 29 ngày lịch sử. Tệp tối đa 10 MB.
            </p>
          </div>
          <a className="button secondary" href="/api/sample-csv" download>Tải tệp mẫu</a>
        </div>
        <div className="upload-row">
          <div className="field">
            <span>Dự báo trước</span>
            <div className="segmented" role="group" aria-label="Tầm nhìn dự báo">
              {HORIZONS.map((h) => (
                <button key={h} type="button" className={h === horizon ? 'on' : ''} aria-pressed={h === horizon} onClick={() => setHorizon(h)}>{h} ngày</button>
              ))}
            </div>
          </div>
          <input ref={input} type="file" accept=".csv,text/csv" hidden
                 onChange={(e) => { const file = e.target.files[0]; if (file) run(async () => file); e.target.value = '' }} />
          <button type="button" className="button" disabled={busy} onClick={() => input.current.click()}>Chọn tệp CSV của tôi</button>
          <button type="button" className="button secondary" disabled={busy} onClick={() => run(api.sampleCsvFile)}>Chạy thử với tệp mẫu</button>
          {busy && <span className="muted">Đang kiểm tra và dự báo…</span>}
          {!busy && fileName && <span className="muted">Tệp vừa chạy: {fileName}</span>}
        </div>
        {error && <div className="alert error">{error}</div>}
      </div>

      {report && <Quality report={report} />}

      {response && (
        <>
          {response.engine !== 'ml' && <div className="alert warn">Kết quả dưới đây đến từ chế độ dự phòng thống kê, chưa phải từ LightGBM.</div>}
          {item && (
            <>
              <div className="card">
                <div className="card-head">
                  <div>
                    <h3>Dự báo cho {item.sku_store_id}</h3>
                    <p className="muted">{item.demand_regime_vi} · {horizon && item.forecast_summary.horizon} ngày tới dự báo bán khoảng <b>{num(item.forecast_summary.total_p50)} sp</b></p>
                  </div>
                  <label className="field">
                    <span>Chọn mã trong tệp</span>
                    <select value={selected} onChange={(e) => setSelected(e.target.value)}>
                      {response.forecasts.map((f) => <option key={f.sku_store_id} value={f.sku_store_id}>{f.sku_store_id}</option>)}
                    </select>
                  </label>
                </div>
                <ForecastChart history={item.history_90d} daily={item.forecast_daily} />
                <p className="note">{response.note}</p>
              </div>
              <div className="card">
                <div className="card-head"><h3>Vì sao mô hình dự báo con số này?</h3></div>
                <ShapWaterfall explanation={item.local_shap} />
              </div>
            </>
          )}
        </>
      )}
    </>
  )
}
