function Select({ label, value, options, onChange, all }) {
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">{all}</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    </label>
  )
}

export const HORIZONS = [7, 14, 28]

/** Một hàng bộ lọc duy nhất, tác dụng lên mọi thứ bên dưới nó (thẻ KPI, biểu đồ, bảng cảnh báo). */
export default function FilterBar({ options, filters, onFilters, horizon, onHorizon, rows, sku, onSku }) {
  const set = (key) => (value) => onFilters({ ...filters, [key]: value })
  return (
    <div className="filter-bar">
      <Select label="Cửa hàng" all="Tất cả cửa hàng" value={filters.store_id} options={options.stores} onChange={set('store_id')} />
      <Select label="Ngành hàng" all="Tất cả ngành hàng" value={filters.cat_id} options={options.categories} onChange={set('cat_id')} />
      <Select label="Nhóm nhu cầu" all="Tất cả nhóm" value={filters.demand_regime} options={options.regimes} onChange={set('demand_regime')} />
      <Select label="Mức cảnh báo" all="Tất cả mức" value={filters.status} options={options.statuses} onChange={set('status')} />
      <label className="field">
        <span>Tìm mã</span>
        <input type="search" placeholder="VD: FOODS_3" value={filters.q} onChange={(e) => set('q')(e.target.value)} />
      </label>
      <label className="field wide">
        <span>Mã hàng – cửa hàng đang xem ({rows.length})</span>
        <select value={sku ?? ''} onChange={(e) => onSku(e.target.value)} disabled={rows.length === 0}>
          {rows.map((r) => (
            <option key={r.sku_store_id} value={r.sku_store_id}>{r.item_id} · {r.store_id}</option>
          ))}
        </select>
      </label>
      <div className="field fixed">
        <span>Dự báo trước</span>
        <div className="segmented" role="group" aria-label="Tầm nhìn dự báo">
          {HORIZONS.map((h) => (
            <button key={h} type="button" className={h === horizon ? 'on' : ''} aria-pressed={h === horizon} onClick={() => onHorizon(h)}>
              {h} ngày
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
