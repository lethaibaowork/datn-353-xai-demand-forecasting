import { useMemo } from 'react'
import EChart from './EChart.jsx'
import { COLORS, dateVi, escapeHtml, num, signed } from '../format.js'

const STEP_COLORS = { base: COLORS.base, up: COLORS.blue, down: COLORS.red, total: COLORS.ink }

function FactorList({ title, items, empty, tone }) {
  return (
    <div className={`factors ${tone}`}>
      <h4>{title}</h4>
      {items.length === 0 && <p className="muted">{empty}</p>}
      <ol>
        {items.map((c) => (
          <li key={c.feature}>
            <span className="factor-name">{c.label_vi}<small>{c.feature_value_text}</small></span>
            <span className="factor-impact">{signed(c.impact_units)} sp</span>
          </li>
        ))}
      </ol>
    </div>
  )
}

/**
 * Biểu đồ thác nước: bắt đầu từ mức nền, mỗi thanh xanh cộng thêm, mỗi thanh đỏ trừ bớt,
 * thanh cuối cùng chính là con số dự báo. Cộng tay các thanh lại sẽ ra đúng thanh cuối.
 */
export default function ShapWaterfall({ explanation, historicalError }) {
  const steps = explanation.waterfall
  const option = useMemo(() => {
    return {
      grid: { left: 8, right: 72, top: 8, bottom: 40, containLabel: true },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: (points) => {
          const step = steps[points[0].dataIndex]
          const name = `<b>${escapeHtml(step.label)}</b><br/>`
          if (step.kind === 'base') return `${name}Điểm xuất phát: ${num(step.impact, 2)} sp`
          if (step.kind === 'total') return `${name}Mô hình dự báo: <b>${num(step.impact, 2)}</b> sp`
          return `${name}${step.kind === 'up' ? 'Cộng thêm' : 'Trừ bớt'}: <b>${step.value_text}</b> sp<br/>Từ ${num(step.start, 2)} đến ${num(step.end, 2)} sp`
        },
      },
      xAxis: {
        type: 'value', name: 'sản phẩm', nameLocation: 'middle', nameGap: 26,
        nameTextStyle: { color: COLORS.muted, fontSize: 13 },
        axisLabel: { fontSize: 13, color: COLORS.muted },
        splitLine: { lineStyle: { color: COLORS.grid } },
      },
      yAxis: {
        type: 'category', inverse: true, data: steps.map((s) => s.label),
        axisTick: { show: false }, axisLine: { lineStyle: { color: COLORS.dim } },
        axisLabel: { fontSize: 13, color: COLORS.ink, width: 230, overflow: 'break', lineHeight: 16 },
      },
      series: [
        {
          // Thanh "kê chân" trong suốt: đẩy thanh màu tới đúng vị trí bắt đầu của bậc thang.
          type: 'bar', stack: 'w', silent: true,
          itemStyle: { color: 'transparent' },
          data: steps.map((s) => Math.min(s.start, s.end)),
        },
        {
          type: 'bar', stack: 'w', barMaxWidth: 22,
          data: steps.map((s) => ({
            value: Math.abs(s.end - s.start),
            itemStyle: { color: STEP_COLORS[s.kind], borderRadius: 3 },
            label: { show: true, position: 'right', formatter: s.value_text, color: COLORS.ink, fontSize: 13 },
          })),
        },
      ],
    }
  }, [steps])

  const isShap = explanation.method === 'treeshap'
  return (
    <div>
      <div className="explain-box">
        <div className="explain-head">
          <span className={`tag ${isShap ? 'tag-blue' : 'tag-amber'}`}>{isShap ? 'TreeSHAP' : 'Thống kê dự phòng'}</span>
          <span className="muted">Giải thích cho ngày dự báo đầu tiên: {dateVi(explanation.target_date)}</span>
        </div>
        <p>{explanation.summary_text_vi}</p>
        {historicalError && (
          <p className="history-error">
            <b>Sai số lịch sử:</b> với nhóm {historicalError.demand_regime_label}, {historicalError.model_label} lệch trung
            bình {num(historicalError.MAE, 2)} sp mỗi ngày (WAPE {num(historicalError.WAPE, 1)}%) trên 28 ngày kiểm thử cuối.
          </p>
        )}
      </div>

      <div className="chart-legend">
        <span><i style={{ background: COLORS.base }} />Mức nền</span>
        <span><i style={{ background: COLORS.blue }} />Đẩy nhu cầu lên</span>
        <span><i style={{ background: COLORS.red }} />Kéo nhu cầu xuống</span>
        <span><i style={{ background: COLORS.ink }} />Dự báo cuối cùng</span>
      </div>
      <EChart option={option} height={Math.max(260, steps.length * 42 + 56)} label="Biểu đồ thác nước giải thích dự báo" />

      <div className="factor-grid">
        <FactorList title="Top 5 yếu tố đẩy nhu cầu lên" items={explanation.top_increase} empty="Không có yếu tố nào đẩy lên." tone="up" />
        <FactorList title="Top 5 yếu tố kéo nhu cầu xuống" items={explanation.top_decrease} empty="Không có yếu tố nào kéo xuống." tone="down" />
      </div>

      <details className="table-view">
        <summary>Xem đủ {explanation.contributions.length} yếu tố</summary>
        <div className="table-scroll short">
          <table>
            <thead>
              <tr>
                <th>Yếu tố</th><th>Nhóm</th><th>Giá trị</th>
                {isShap && <th className="right">SHAP thô</th>}
                {explanation.link === 'log' && <th className="right">Tác động (%)</th>}
                <th className="right">Tác động (sp)</th>
              </tr>
            </thead>
            <tbody>
              {explanation.contributions.map((c) => (
                <tr key={c.feature}>
                  <td>{c.label_vi}</td><td>{c.group}</td><td>{c.feature_value_text}</td>
                  {isShap && <td className="right">{signed(c.shap_value, 3)}</td>}
                  {explanation.link === 'log' && <td className="right">{signed(c.impact_pct, 1)}%</td>}
                  <td className="right"><b>{signed(c.impact_units)}</b></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  )
}
