import { useEffect, useMemo, useState } from 'react'
import StatusBadge from './StatusBadge.jsx'
import { api } from '../api.js'
import { num } from '../format.js'

const COLUMNS = [
  { key: 'item_id', label: 'Mã hàng' },
  { key: 'store_id', label: 'Cửa hàng' },
  { key: 'demand_regime_vi', label: 'Nhóm nhu cầu' },
  { key: 'current_stock', label: 'Tồn kho', right: true },
  { key: 'forecast_sum', label: 'Dự báo', right: true },
  { key: 'safety_stock', label: 'Tồn an toàn', right: true },
  { key: 'reorder_point', label: 'Điểm đặt lại', right: true },
  { key: 'recommended_order_qty', label: 'Đề xuất nhập', right: true },
  { key: 'days_of_supply', label: 'Đủ bán (ngày)', right: true, digits: 1 },
  { key: 'status', label: 'Cảnh báo' },
]
const PAGE_SIZE = 12

/** Bảng cảnh báo nhập hàng. Mặc định backend đã xếp việc gấp nhất lên đầu; bấm tiêu đề cột để xếp lại. */
export default function ReplenishmentTable({ plan, horizon, filters, selected, onSelect }) {
  const [sort, setSort] = useState(null)
  const [page, setPage] = useState(0)
  useEffect(() => setPage(0), [plan])

  const rows = useMemo(() => {
    const items = plan?.items ?? []
    if (!sort) return items
    return [...items].sort((a, b) => {
      const x = a[sort.key], y = b[sort.key]
      const order = typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), 'vi')
      return order * sort.direction
    })
  }, [plan, sort])

  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE))
  const visible = rows.slice(page * PAGE_SIZE, page * PAGE_SIZE + PAGE_SIZE)
  const toggle = (key) => setSort(sort?.key === key ? (sort.direction === 1 ? { key, direction: -1 } : null) : { key, direction: 1 })

  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h3>Bảng cảnh báo và kế hoạch nhập hàng ({horizon} ngày)</h3>
          <p className="muted">Tính với tồn kho, thời gian chờ và mức phục vụ mặc định trong danh mục. Bấm một dòng để xem giải thích của mã đó.</p>
        </div>
        <div className="actions">
          <a className="button" href={api.exportUrl(horizon, filters, 'semicolon')} download>Xuất cho Excel</a>
          <a className="button secondary" href={api.exportUrl(horizon, filters, 'comma')} download>Xuất CSV</a>
        </div>
      </div>
      <div className="table-scroll">
        <table className="clickable">
          <thead>
            <tr>
              {COLUMNS.map((c) => (
                <th key={c.key} className={c.right ? 'right' : ''} aria-sort={sort?.key === c.key ? (sort.direction === 1 ? 'ascending' : 'descending') : 'none'}>
                  <button type="button" onClick={() => toggle(c.key)}>
                    {c.label}{sort?.key === c.key ? (sort.direction === 1 ? ' ↑' : ' ↓') : ''}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visible.map((r) => (
              <tr key={r.sku_store_id} className={r.sku_store_id === selected ? 'selected' : ''} onClick={() => onSelect(r.sku_store_id)}>
                {COLUMNS.map((c) => (
                  <td key={c.key} className={c.right ? 'right' : ''}>
                    {c.key === 'status' ? <StatusBadge status={r.status} /> : c.right ? num(r[c.key], c.digits ?? 0) : r[c.key]}
                  </td>
                ))}
              </tr>
            ))}
            {visible.length === 0 && (
              <tr><td colSpan={COLUMNS.length} className="empty">Không có mã nào khớp bộ lọc.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="pager">
          <button type="button" className="ghost" disabled={page === 0} onClick={() => setPage(page - 1)}>← Trước</button>
          <span>Trang {page + 1} / {pages}</span>
          <button type="button" className="ghost" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>Sau →</button>
        </div>
      )}
    </div>
  )
}
