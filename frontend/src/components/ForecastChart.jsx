import { useMemo } from 'react'
import EChart from './EChart.jsx'
import { COLORS, dateVi, escapeHtml, num } from '../format.js'

const EVENT_COLOR = '#7b3fc4'
const EVENT_SERIES = 'Ngày lễ / sự kiện'
const eventName = (d) => d.event_name_vi || 'Ngày lễ / sự kiện'

/**
 * Lịch sử bán 90 ngày + dự báo P50 + dải bất định P10-P90, trên cùng một trục.
 * Đọc biểu đồ: đường xám là điều ĐÃ xảy ra, đường xanh là điều mô hình ĐOÁN,
 * dải xanh nhạt là khoảng mà số thật thường rơi vào (dải càng rộng, mô hình càng kém chắc chắn),
 * hình thoi tím là ngày lễ / sự kiện đã có trong lịch M5 (cờ `is_holiday_event` mà mô hình nhận vào).
 */
export default function ForecastChart({ history, daily, baselineP50 }) {
  const events = useMemo(() => daily.filter((d) => d.is_holiday_event), [daily])

  const option = useMemo(() => {
    const dates = [...history.map((h) => h.date), ...daily.map((d) => d.date)]
    const gap = Array(history.length).fill(null)
    const after = Array(daily.length).fill(null)
    const showBaseline = Array.isArray(baselineP50) && baselineP50.length === daily.length
    const lastHistoryDate = history.length ? history[history.length - 1].date : null

    const series = [
      {
        name: 'Thực tế đã bán', type: 'line', showSymbol: false,
        data: [...history.map((h) => h.units_sold), ...after],
        lineStyle: { width: 2, color: COLORS.history }, itemStyle: { color: COLORS.history },
        markLine: lastHistoryDate && {
          silent: true, symbol: 'none',
          lineStyle: { color: COLORS.base, type: 'solid', width: 1 },
          label: { formatter: 'Mốc dự báo', color: COLORS.muted, fontSize: 13 },
          data: [{ xAxis: lastHistoryDate }],
        },
      },
      {
        // Đường P10 trong suốt làm "đáy", phần (P90 - P10) xếp chồng lên trên để tô thành dải.
        name: 'p10', type: 'line', stack: 'band', showSymbol: false, silent: true,
        data: [...gap, ...daily.map((d) => d.p10)],
        lineStyle: { opacity: 0 }, itemStyle: { color: COLORS.blue },
      },
      {
        name: 'Khoảng P10–P90', type: 'line', stack: 'band', showSymbol: false, silent: true,
        data: [...gap, ...daily.map((d) => d.p90 - d.p10)],
        lineStyle: { opacity: 0 }, areaStyle: { color: COLORS.blue, opacity: 0.16 }, itemStyle: { color: '#b6d5f8' },
      },
      {
        name: 'Dự báo (P50)', type: 'line', showSymbol: daily.length <= 14, symbolSize: 8,
        data: [...gap, ...daily.map((d) => d.p50)],
        lineStyle: { width: 2.5, color: COLORS.blue }, itemStyle: { color: COLORS.blue },
      },
    ]
    if (showBaseline) {
      series.push({
        name: 'Dự báo gốc (chưa chỉnh)', type: 'line', showSymbol: false,
        data: [...gap, ...baselineP50],
        lineStyle: { width: 2, type: 'dashed', color: COLORS.orange }, itemStyle: { color: COLORS.orange },
      })
    }
    if (events.length) {
      series.push({
        name: EVENT_SERIES, type: 'scatter', symbol: 'diamond', symbolSize: 17, z: 5,
        data: [...gap, ...daily.map((d) => (d.is_holiday_event ? d.p50 : null))],
        itemStyle: { color: EVENT_COLOR, borderColor: '#fff', borderWidth: 2 },
      })
    }

    return {
      grid: { left: 48, right: 24, top: 56, bottom: 36 },
      legend: {
        top: 4, itemGap: 18, textStyle: { fontSize: 14, color: COLORS.ink },
        data: ['Thực tế đã bán', 'Dự báo (P50)', 'Khoảng P10–P90',
               ...(showBaseline ? ['Dự báo gốc (chưa chỉnh)'] : []), ...(events.length ? [EVENT_SERIES] : [])],
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'line' },
        formatter: (points) => {
          const index = points[0].dataIndex
          if (index < history.length) {
            const h = history[index]
            return `<b>${dateVi(h.date)}</b><br/>Đã bán: <b>${num(h.units_sold)}</b> sp<br/>Giá bán: ${num(h.sell_price, 2)} USD`
          }
          const d = daily[index - history.length]
          let html = `<b>${dateVi(d.date)}</b><br/>Dự báo: <b>${num(d.p50, 1)}</b> sp<br/>Khoảng P10–P90: ${num(d.p10, 1)} – ${num(d.p90, 1)} sp`
          if (showBaseline) html += `<br/>Dự báo gốc: ${num(baselineP50[index - history.length], 1)} sp`
          if (d.is_holiday_event) html += `<br/><span style="color:${EVENT_COLOR}">◆</span> ${escapeHtml(eventName(d))}`
          return html
        },
      },
      xAxis: {
        type: 'category', data: dates, boundaryGap: false,
        axisLabel: { formatter: (value) => dateVi(value, false), fontSize: 13, color: COLORS.muted, hideOverlap: true },
        axisLine: { lineStyle: { color: COLORS.dim } },
      },
      yAxis: {
        type: 'value', name: 'sản phẩm / ngày', min: 0,
        nameTextStyle: { color: COLORS.muted, fontSize: 13, align: 'left' },
        axisLabel: { fontSize: 13, color: COLORS.muted },
        splitLine: { lineStyle: { color: COLORS.grid } },
      },
      series,
    }
  }, [history, daily, baselineP50, events])

  return (
    <>
      <EChart option={option} height={340} label="Biểu đồ doanh số lịch sử và dự báo kèm khoảng P10 đến P90" />
      {events.length > 0 && (
        <p className="events-note">
          <b>Lễ / sự kiện trong kỳ dự báo</b>
          {events.map((d) => (
            <span key={d.date}><i aria-hidden="true">◆</i>{dateVi(d.date, false)} {eventName(d)}</span>
          ))}
        </p>
      )}
      <details className="table-view">
        <summary>Xem bảng số liệu dự báo từng ngày</summary>
        <div className="table-scroll short">
          <table>
            <thead>
              <tr>
                <th>Ngày</th><th className="right">Cận dưới P10</th><th className="right">Dự báo P50</th><th className="right">Cận trên P90</th>
                {events.length > 0 && <th>Lễ / sự kiện</th>}
              </tr>
            </thead>
            <tbody>
              {daily.map((d) => (
                <tr key={d.date}>
                  <td>{dateVi(d.date)}</td>
                  <td className="right">{num(d.p10, 1)}</td>
                  <td className="right"><b>{num(d.p50, 1)}</b></td>
                  <td className="right">{num(d.p90, 1)}</td>
                  {events.length > 0 && <td>{d.is_holiday_event ? eventName(d) : ''}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  )
}
