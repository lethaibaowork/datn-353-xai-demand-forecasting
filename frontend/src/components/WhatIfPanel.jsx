import StatusBadge from './StatusBadge.jsx'
import { num } from '../format.js'

const SERVICE_LEVELS = [0.9, 0.95, 0.99]
const PROMO = [
  { value: null, label: 'Mặc định' },
  { value: false, label: 'Tắt' },
  { value: true, label: 'Bật' },
]

function Result({ label, value, before, digits = 0, unit }) {
  const changed = before !== undefined && before !== null && Math.abs(before - value) >= 0.05
  return (
    <div className="result">
      <span>{label}</span>
      <b>{num(value, digits)} {unit}</b>
      {changed && <small>gốc: {num(before, digits)}</small>}
    </div>
  )
}

/**
 * Bảng "Nếu... thì...": người quản lý kéo thử tồn kho, thời gian chờ, mức phục vụ, giá, khuyến mãi
 * và xem cảnh báo nhập hàng thay đổi ngay. `values` chỉ chứa những ô đã chỉnh khác mặc định.
 */
export default function WhatIfPanel({ sku, values, onChange, onReset, result }) {
  const stock = values.current_stock ?? sku.current_stock_units
  const lead = values.lead_time_days ?? sku.default_lead_time_days
  const service = values.service_level ?? sku.default_service_level
  const price = values.price_change_pct ?? 0
  const promo = values.force_promo ?? null
  const set = (patch) => onChange({ ...values, ...patch })

  const plan = result.inventory_plan
  const base = result.baseline?.inventory_plan
  const clamp = (raw, min, max) => Math.min(max, Math.max(min, Math.round(Number(raw) || 0)))

  return (
    <div className="card whatif">
      <div className="card-head">
        <h3>Nếu… thì… (What-If)</h3>
        <button type="button" className="ghost" onClick={onReset}>Đặt lại</button>
      </div>

      <p className="academic-note">
        <b>Lưu ý học thuật:</b> Mô phỏng phản ứng dự báo theo tương quan lịch sử (không phải suy luận nhân quả)
      </p>

      <label className="field">
        <span>Tồn kho hiện tại (sp)</span>
        <input type="number" min="0" max="1000000" value={stock} onChange={(e) => set({ current_stock: clamp(e.target.value, 0, 1000000) })} />
      </label>

      <label className="field">
        <span>Thời gian chờ hàng về: <b>{lead} ngày</b></span>
        <input type="range" min="1" max="30" value={lead} onChange={(e) => set({ lead_time_days: clamp(e.target.value, 1, 90) })} />
      </label>

      <div className="field">
        <span>Mức phục vụ (xác suất không cháy hàng)</span>
        <div className="segmented" role="group" aria-label="Mức phục vụ">
          {SERVICE_LEVELS.map((s) => (
            <button key={s} type="button" className={s === service ? 'on' : ''} aria-pressed={s === service} onClick={() => set({ service_level: s })}>
              {Math.round(s * 100)}%
            </button>
          ))}
        </div>
      </div>

      <label className="field">
        <span>Thay đổi giá bán: <b>{price === 0 ? 'giữ nguyên' : price < 0 ? `giảm ${-price}%` : `tăng ${price}%`}</b></span>
        <input type="range" min="-50" max="30" step="5" value={price} onChange={(e) => set({ price_change_pct: Number(e.target.value) })} />
      </label>

      <div className="field">
        <span>Khuyến mãi (cờ SNAP trong dữ liệu M5)</span>
        <div className="segmented" role="group" aria-label="Khuyến mãi">
          {PROMO.map((p) => (
            <button key={String(p.value)} type="button" className={p.value === promo ? 'on' : ''} aria-pressed={p.value === promo} onClick={() => set({ force_promo: p.value })}>
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <div className="policy">
        <StatusBadge status={plan.status} large />
        <div className="results">
          <Result label="Đề xuất nhập" value={plan.recommended_order_qty} before={base?.recommended_order_qty} unit="sp" />
          <Result label="Tồn kho an toàn" value={plan.safety_stock} before={base?.safety_stock} unit="sp" />
          <Result label="Điểm đặt hàng lại" value={plan.reorder_point} before={base?.reorder_point} unit="sp" />
          <Result label="Hàng hiện có đủ bán" value={plan.days_of_supply} before={base?.days_of_supply} digits={1} unit="ngày" />
        </div>
      </div>

      {result.what_if_notes.map((note) => (
        <p key={note} className="note">{note}</p>
      ))}
    </div>
  )
}
