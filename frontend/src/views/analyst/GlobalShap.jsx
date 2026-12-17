import { useEffect, useMemo, useState } from 'react'
import EChart from '../../components/EChart.jsx'
import { api } from '../../api.js'
import { COLORS, escapeHtml, num, signed } from '../../format.js'

const GROUP_COLORS = [COLORS.blue, COLORS.orange, COLORS.aqua, COLORS.yellow, COLORS.magenta, COLORS.green]

/** Câu hỏi của tab này: nhìn chung mô hình dựa vào điều gì, và lời giải thích có ổn định theo thời gian không? */
export default function GlobalShap() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { api.globalShap().then(setData).catch((e) => setError(e.message)) }, [])

  const top = useMemo(() => (data?.available ? data.importance.slice(0, 15) : []), [data])

  const barOption = useMemo(() => ({
    grid: { left: 8, right: 64, top: 8, bottom: 42, containLabel: true },
    tooltip: {
      trigger: 'axis', axisPointer: { type: 'shadow' },
      formatter: (p) => `<b>${escapeHtml(p[0].name)}</b><br/>Trung bình |SHAP|: <b>${num(p[0].value, 3)}</b><br/>Nhóm: ${escapeHtml(top[p[0].dataIndex]?.group)}`,
    },
    xAxis: { type: 'value', name: 'trung bình |SHAP|', nameLocation: 'middle', nameGap: 28, nameTextStyle: { color: COLORS.muted, fontSize: 13 }, axisLabel: { fontSize: 13, color: COLORS.muted }, splitLine: { lineStyle: { color: COLORS.grid } } },
    yAxis: { type: 'category', inverse: true, data: top.map((f) => f.label_vi), axisTick: { show: false }, axisLine: { lineStyle: { color: COLORS.dim } }, axisLabel: { fontSize: 13, color: COLORS.ink, width: 270, overflow: 'break' } },
    series: [{
      type: 'bar', barMaxWidth: 18,
      itemStyle: { color: COLORS.blue, borderRadius: [0, 4, 4, 0] },
      label: { show: true, position: 'right', fontSize: 12, color: COLORS.ink, formatter: (p) => num(p.value, 3) },
      data: top.map((f) => f.mean_abs_shap),
    }],
  }), [top])

  const swarmOption = useMemo(() => {
    if (!data?.available) return {}
    const features = data.importance.slice(0, 10).map((f) => f.feature)
    const points = []
    features.forEach((feature, row) => {
      const samples = data.beeswarm_samples.filter((s) => s.feature === feature)
      const values = samples.map((s) => s.feature_value).filter(Number.isFinite)
      const min = Math.min(...values), max = Math.max(...values)
      samples.forEach((s, i) => {
        // Chuẩn hoá giá trị đặc trưng về 0..1 trong từng hàng để tô màu "thấp -> cao".
        const level = max > min ? (s.feature_value - min) / (max - min) : 0.5
        const jitter = ((i % 5) - 2) * 0.09
        points.push([s.shap_value, row + jitter, level, s.feature_value, feature])
      })
    })
    return {
      grid: { left: 270, right: 32, top: 48, bottom: 44 },
      tooltip: {
        formatter: (p) => `<b>${escapeHtml(data.feature_labels[p.value[4]])}</b><br/>Giá trị đặc trưng: ${num(p.value[3], 2)}<br/>SHAP: <b>${signed(p.value[0], 3)}</b>`,
      },
      visualMap: {
        min: 0, max: 1, dimension: 2, orient: 'horizontal', right: 24, top: 0,
        text: ['giá trị cao', 'giá trị thấp'], itemWidth: 12, itemHeight: 110, calculable: false,
        inRange: { color: ['#9dc8f7', '#0e3d7e'] }, textStyle: { color: COLORS.muted },
      },
      // onZero: false vì trục tung là số thứ tự hàng; nếu không, trục hoành sẽ vẽ đè lên hàng đầu tiên (y = 0).
      xAxis: { type: 'value', name: '← kéo dự báo xuống      SHAP      đẩy dự báo lên →', nameLocation: 'middle', nameGap: 28, nameTextStyle: { color: COLORS.muted, fontSize: 13 }, axisLine: { onZero: false, lineStyle: { color: COLORS.dim } }, axisTick: { show: false }, axisLabel: { fontSize: 13, color: COLORS.muted }, splitLine: { lineStyle: { color: COLORS.grid } } },
      yAxis: {
        type: 'value', inverse: true, min: -0.6, max: features.length - 0.4, interval: 1,
        splitLine: { show: false }, axisTick: { show: false }, axisLine: { show: false },
        axisLabel: {
          fontSize: 13, color: COLORS.ink, width: 250, overflow: 'break',
          customValues: features.map((_, i) => i),
          formatter: (v) => (Number.isInteger(v) && features[v] ? data.feature_labels[features[v]] : ''),
        },
      },
      series: [{ type: 'scatter', symbolSize: 10, data: points, itemStyle: { borderColor: '#fff', borderWidth: 1 } }],
    }
  }, [data])

  const driftOption = useMemo(() => {
    if (!data?.available) return {}
    const folds = data.group_importance_by_fold
    const groups = folds.length ? Object.keys(folds[0].groups) : []
    return {
      grid: { left: 48, right: 24, top: 64, bottom: 32 },
      legend: { top: 0, textStyle: { fontSize: 13, color: COLORS.ink } },
      tooltip: { trigger: 'axis', valueFormatter: (v) => num(v, 3) },
      xAxis: { type: 'category', data: folds.map((_, i) => `Cửa sổ ${i + 1}`), axisLabel: { fontSize: 13, color: COLORS.muted }, axisLine: { lineStyle: { color: COLORS.dim } } },
      yAxis: { type: 'value', name: 'tổng |SHAP| của nhóm', nameTextStyle: { color: COLORS.muted, fontSize: 13, align: 'left' }, axisLabel: { fontSize: 13, color: COLORS.muted }, splitLine: { lineStyle: { color: COLORS.grid } } },
      series: groups.map((group, i) => ({
        name: group, type: 'line', symbolSize: 8,
        lineStyle: { width: 2, color: GROUP_COLORS[i] }, itemStyle: { color: GROUP_COLORS[i] },
        data: folds.map((f) => f.groups[group]),
      })),
    }
  }, [data])

  if (error) return <div className="alert error">{error}</div>
  if (!data) return <div className="card placeholder">Đang tải SHAP toàn cục…</div>
  if (!data.available) return <div className="alert warn">{data.message}</div>

  const s = data.stability
  const highVif = Object.entries(data.vif).filter(([, v]) => v >= 10)
  return (
    <>
      <div className="card">
        <div className="card-head">
          <div>
            <h3>Mô hình dựa vào yếu tố nào nhiều nhất?</h3>
            <p className="muted">15 yếu tố đầu, xếp theo trung bình trị tuyệt đối của SHAP. {data.scale_note}</p>
          </div>
        </div>
        <EChart option={barOption} height={top.length * 34 + 60} label="Độ quan trọng toàn cục của các yếu tố theo SHAP" />
      </div>

      <div className="card">
        <div className="card-head">
          <div>
            <h3>Yếu tố cao thì đẩy lên hay kéo xuống? (Beeswarm)</h3>
            <p className="muted">Mỗi chấm là một dự báo mẫu. Chấm đậm = yếu tố đang có giá trị cao. Chấm đậm nằm bên phải nghĩa là “yếu tố này càng cao, mô hình càng dự báo bán nhiều”.</p>
          </div>
        </div>
        <EChart option={swarmOption} height={520} label="Biểu đồ beeswarm của 10 yếu tố quan trọng nhất" />
      </div>

      <div className="card">
        <div className="card-head">
          <div>
            <h3>Lời giải thích có ổn định theo thời gian không?</h3>
            <p className="muted">Nếu mỗi lần huấn luyện mô hình lại kể một câu chuyện khác, thì không nên tin lời giải thích.</p>
          </div>
        </div>
        <div className="kpi-row three">
          <div className="kpi"><div className="kpi-label">Tương quan thứ hạng Spearman</div><div className="kpi-value">{num(s.spearman_rank_corr_mean, 3)}</div><div className="kpi-sub">1,000 = thứ tự các yếu tố giống hệt nhau giữa các cửa sổ</div></div>
          <div className="kpi"><div className="kpi-label">Độ trùng của top 5 (Jaccard)</div><div className="kpi-value">{num(s.top5_jaccard_mean, 3)}</div><div className="kpi-sub">1,000 = luôn cùng 5 yếu tố dẫn đầu</div></div>
          <div className="kpi"><div className="kpi-label">Spearman theo nhóm yếu tố</div><div className="kpi-value">{num(s.group_spearman_rank_corr_mean, 3)}</div><div className="kpi-sub">So sánh ở mức nhóm: lịch sử, lịch, giá, danh mục…</div></div>
        </div>
        <EChart option={driftOption} height={320} label="Độ quan trọng của từng nhóm yếu tố qua các cửa sổ thời gian" />
        <details className="table-view">
          <summary>Xem bảng số liệu</summary>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Nhóm</th>{data.group_importance_by_fold.map((f, i) => <th key={f.fold_id} className="right">Cửa sổ {i + 1}</th>)}</tr></thead>
              <tbody>
                {Object.keys(data.group_importance_by_fold[0]?.groups ?? {}).map((group) => (
                  <tr key={group}><td>{group}</td>{data.group_importance_by_fold.map((f) => <td key={f.fold_id} className="right">{num(f.groups[group], 3)}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
        {highVif.length > 0 && (
          <div className="explain-box soft">
            <p>
              <b>Lưu ý đa cộng tuyến:</b> {highVif.map(([f, v]) => `${data.feature_labels[f] ?? f} (VIF ${num(v, 1)})`).join(', ')} có VIF từ 10 trở lên,
              tức là chúng chứa thông tin rất giống nhau. SHAP có thể chia công cho các yếu tố này theo cách này hay cách khác,
              nên hãy đọc chúng như một nhóm “doanh số gần đây” thay vì tranh luận yếu tố nào hơn.
            </p>
          </div>
        )}
      </div>
    </>
  )
}
