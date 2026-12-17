import { useState } from 'react'
import { num } from '../../format.js'

const DIMENSIONS = [
  { key: 'by_demand_regime', label: 'Theo nhóm nhu cầu', head: 'Nhóm nhu cầu', labels: (d) => d.regime_labels },
  { key: 'by_category', label: 'Theo ngành hàng', head: 'Ngành hàng', labels: (d) => d.category_labels },
  { key: 'by_horizon', label: 'Theo tầm nhìn', head: 'Tầm nhìn', labels: () => ({ 7: '7 ngày đầu', 14: '14 ngày đầu', 28: '28 ngày' }) },
]
const METRICS = ['WAPE', 'RMSE', 'MAE', 'MASE']

// Tô nền nhạt -> đậm theo độ lớn của sai số trong cùng một hàng (một màu duy nhất, đậm hơn = sai nhiều hơn).
function shade(value, min, max) {
  if (max - min < 1e-9) return 'transparent'
  return `rgba(37, 125, 224, ${0.06 + 0.3 * ((value - min) / (max - min))})`
}

/** Câu hỏi của tab này: mô hình giỏi ở loại hàng nào, kém ở loại hàng nào? */
export default function RegimeErrors({ data }) {
  const [dimensionKey, setDimension] = useState('by_demand_regime')
  const [metric, setMetric] = useState('WAPE')
  const dimension = DIMENSIONS.find((d) => d.key === dimensionKey)
  const section = data[dimensionKey]
  const labels = dimension.labels(data)
  const models = data.point_models
  const digits = metric === 'WAPE' ? 2 : 3

  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h3>Sai số {metric}{metric === 'WAPE' ? ' (%)' : ''} {dimension.label.toLowerCase()}</h3>
          <p className="muted">★ là mô hình tốt nhất trong hàng đó. Ô càng đậm, sai số càng lớn so với các ô cùng hàng.</p>
        </div>
        <div className="controls">
          <div className="segmented" role="group" aria-label="Cách chia nhóm">
            {DIMENSIONS.map((d) => (
              <button key={d.key} type="button" className={d.key === dimensionKey ? 'on' : ''} aria-pressed={d.key === dimensionKey} onClick={() => setDimension(d.key)}>{d.label}</button>
            ))}
          </div>
          <div className="segmented" role="group" aria-label="Chỉ số">
            {METRICS.map((m) => (
              <button key={m} type="button" className={m === metric ? 'on' : ''} aria-pressed={m === metric} onClick={() => setMetric(m)}>{m}</button>
            ))}
          </div>
        </div>
      </div>
      <div className="table-scroll">
        <table className="heat">
          <thead>
            <tr>
              <th>{dimension.head}</th>
              {models.map((m) => <th key={m.key} className="right">{m.label}</th>)}
            </tr>
          </thead>
          <tbody>
            {Object.entries(section).map(([group, byModel]) => {
              const values = models.map((m) => byModel[m.key]?.[metric]).filter((v) => Number.isFinite(v))
              const min = Math.min(...values), max = Math.max(...values)
              return (
                <tr key={group}>
                  <th scope="row">{labels[group] ?? group}</th>
                  {models.map((m) => {
                    const value = byModel[m.key]?.[metric]
                    if (!Number.isFinite(value)) return <td key={m.key} className="right">–</td>
                    const best = value === min
                    return (
                      <td key={m.key} className="right" style={{ background: shade(value, min, max), fontWeight: best ? 700 : 400 }}>
                        {best && '★ '}{num(value, digits)}
                      </td>
                    )
                  })}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {dimensionKey === 'by_demand_regime' && (
        <div className="explain-box soft">
          <p><b>Đọc bảng này thế nào?</b> Bộ dữ liệu chia 120 mã thành 4 nhóm theo Syntetos–Boylan:</p>
          <ul>
            <li><b>Bán đều (Smooth):</b> gần như ngày nào cũng có bán, lượng bán ổn định.</li>
            <li><b>Bán thất thường (Erratic):</b> hay có bán, nhưng lúc ít lúc rất nhiều.</li>
            <li><b>Bán ngắt quãng (Intermittent):</b> nhiều ngày không bán gì, ngày có bán thì lượng khá đều.</li>
            <li><b>Ngắt quãng, biến động cao (Lumpy):</b> nhiều ngày không bán, rồi bất chợt bán rất nhiều.</li>
          </ul>
        </div>
      )}
    </div>
  )
}
