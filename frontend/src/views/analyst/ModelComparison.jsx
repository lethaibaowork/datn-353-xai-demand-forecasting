import { useEffect, useMemo, useState } from 'react'
import EChart from '../../components/EChart.jsx'
import { api } from '../../api.js'
import { COLORS, dateVi, num } from '../../format.js'

const METRICS = [
  { key: 'WAPE', unit: '%', digits: 2 },
  { key: 'RMSE', unit: ' sp', digits: 3 },
  { key: 'MAE', unit: ' sp', digits: 3 },
  { key: 'MASE', unit: '', digits: 3 },
  { key: 'sMAPE', unit: '%', digits: 2 },
]

function formatP(p) {
  if (p === null || p === undefined) return '–'
  return p < 0.001 ? '< 0,001' : num(p, 3)
}

function RetrainPanel() {
  const [state, setState] = useState(null)
  const [error, setError] = useState('')
  const running = state?.state === 'running'

  useEffect(() => {
    api.retrainStatus().then(setState).catch((e) => setError(e.message))
  }, [])
  useEffect(() => {
    if (!running) return
    const timer = setInterval(() => api.retrainStatus().then(setState).catch((e) => setError(e.message)), 2000)
    return () => clearInterval(timer)
  }, [running])

  const start = () => {
    setError('')
    api.retrainStart().then(setState).catch((e) => setError(e.message))
  }

  const rows = state?.comparison
  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h3>Huấn luyện lại mô hình</h3>
          <p className="muted">
            Chạy lại toàn bộ quy trình trong một thư mục riêng, rồi so với kết quả chính thức. Số liệu trong báo cáo không bị ghi đè.
          </p>
        </div>
        <button type="button" className="button" onClick={start} disabled={running}>
          {running ? 'Đang huấn luyện…' : 'Kích hoạt huấn luyện lại'}
        </button>
      </div>
      {error && <div className="alert error">{error}</div>}
      {state && (
        <p className={`retrain-state ${state.state}`}>
          {state.message}
          {state.elapsed_sec != null && ` (${num(state.elapsed_sec)} giây)`}
        </p>
      )}
      {rows && (
        <div className="table-scroll">
          <table>
            <thead>
              <tr><th></th><th>Mô hình tốt nhất</th><th className="right">WAPE (%)</th><th className="right">RMSE (sp)</th><th className="right">MAE (sp)</th></tr>
            </thead>
            <tbody>
              {[['Kết quả chính thức', rows.official], ['Lần huấn luyện lại', rows.retrained]].map(([name, r]) => (
                <tr key={name}>
                  <td><b>{name}</b></td><td>{r.model}</td>
                  <td className="right">{num(r.WAPE, 3)}</td><td className="right">{num(r.RMSE, 3)}</td><td className="right">{num(r.MAE, 3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

/** Câu hỏi của tab này: mô hình nào tốt nhất, và nó có giữ được phong độ qua thời gian không? */
export default function ModelComparison({ data }) {
  const [metricKey, setMetricKey] = useState('WAPE')
  const metric = METRICS.find((m) => m.key === metricKey)
  const models = data.point_models
  const ranked = useMemo(() => [...models].sort((a, b) => a[metricKey] - b[metricKey]), [models, metricKey])

  const barOption = useMemo(() => ({
    grid: { left: 8, right: 80, top: 8, bottom: 24, containLabel: true },
    tooltip: {
      trigger: 'axis', axisPointer: { type: 'shadow' },
      formatter: (p) => `<b>${p[0].name}</b><br/>${metricKey}: <b>${num(p[0].value, metric.digits)}${metric.unit}</b>`,
    },
    xAxis: { type: 'value', axisLabel: { fontSize: 13, color: COLORS.muted }, splitLine: { lineStyle: { color: COLORS.grid } } },
    yAxis: { type: 'category', inverse: true, data: ranked.map((m) => m.label), axisTick: { show: false }, axisLine: { lineStyle: { color: COLORS.dim } }, axisLabel: { fontSize: 14, color: COLORS.ink } },
    series: [{
      type: 'bar', barMaxWidth: 24,
      data: ranked.map((m) => ({
        value: m[metricKey],
        itemStyle: { color: m.is_best ? COLORS.blue : m.is_baseline ? COLORS.orange : COLORS.dim, borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: 'right', formatter: `${num(m[metricKey], metric.digits)}${metric.unit}`, color: COLORS.ink, fontSize: 13 },
      })),
    }],
  }), [ranked, metricKey, metric])

  const driftOption = useMemo(() => {
    const folds = data.folds
    const ordered = [...models].sort((a, b) => (a.is_best || a.is_baseline ? 1 : 0) - (b.is_best || b.is_baseline ? 1 : 0))
    return {
      grid: { left: 48, right: 24, top: 64, bottom: 48 },
      legend: { top: 0, textStyle: { fontSize: 13, color: COLORS.ink } },
      tooltip: { trigger: 'axis', valueFormatter: (v) => `${num(v, 2)}%` },
      xAxis: {
        type: 'category',
        data: folds.map((f) => `${f.label}\n${dateVi(f.test_start, false)} – ${dateVi(f.test_end, false)}`),
        axisLabel: { fontSize: 12, color: COLORS.muted, interval: 0, lineHeight: 16 }, axisLine: { lineStyle: { color: COLORS.dim } },
      },
      yAxis: { type: 'value', name: 'WAPE (%), càng thấp càng tốt', scale: true, nameTextStyle: { color: COLORS.muted, fontSize: 13, align: 'left' }, axisLabel: { fontSize: 13, color: COLORS.muted }, splitLine: { lineStyle: { color: COLORS.grid } } },
      series: ordered.map((m) => {
        const color = m.is_best ? COLORS.blue : m.is_baseline ? COLORS.orange : COLORS.dim
        return {
          name: m.label, type: 'line', symbolSize: 8,
          data: folds.map((f) => f.metrics[m.key]?.WAPE ?? null),
          lineStyle: { width: m.is_best ? 3 : 2, color }, itemStyle: { color }, z: m.is_best ? 5 : m.is_baseline ? 4 : 2,
        }
      }),
    }
  }, [data.folds, models])

  return (
    <>
      <div className="card">
        <div className="card-head">
          <div>
            <h3>Đối sánh {models.length} mô hình dự báo điểm</h3>
            <p className="muted">{data.evaluation_scope}. Mọi chỉ số đều càng thấp càng tốt. Xanh: mô hình được chọn. Cam: baseline.</p>
          </div>
          <div className="segmented" role="group" aria-label="Chỉ số">
            {METRICS.map((m) => (
              <button key={m.key} type="button" className={m.key === metricKey ? 'on' : ''} aria-pressed={m.key === metricKey} onClick={() => setMetricKey(m.key)}>{m.key}</button>
            ))}
          </div>
        </div>
        <EChart option={barOption} height={models.length * 46 + 48} label={`So sánh ${metricKey} giữa các mô hình`} />
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Mô hình</th><th>Họ</th>
                {METRICS.map((m) => <th key={m.key} className="right">{m.key}{m.unit === '%' ? ' (%)' : ''}</th>)}
                <th className="right">p-value DM</th>
              </tr>
            </thead>
            <tbody>
              {models.map((m) => (
                <tr key={m.key} className={m.is_best ? 'best' : ''}>
                  <td>{m.label}{m.is_best && <span className="tag tag-blue">được chọn</span>}</td>
                  <td>{m.family}</td>
                  {METRICS.map((col) => <td key={col.key} className="right">{num(m[col.key], col.digits)}</td>)}
                  <td className="right">{formatP(m.dm?.p_value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-head">
          <div>
            <h3>Theo dõi độ trôi sai số qua {data.folds.length} cửa sổ thời gian</h3>
            <p className="muted">Mỗi điểm: huấn luyện trên dữ liệu trước đó, rồi dự báo 28 ngày kế tiếp. Đường dốc lên nghĩa là mô hình đang cũ đi và cần huấn luyện lại.</p>
          </div>
        </div>
        <EChart option={driftOption} height={340} label="WAPE của các mô hình qua từng cửa sổ thời gian" />
      </div>

      <div className="card honest">
        <h3>Những điểm cần nói thẳng với Hội đồng</h3>
        <ul>{data.honest_notes.map((note) => <li key={note}>{note}</li>)}</ul>
      </div>

      <RetrainPanel />
    </>
  )
}
