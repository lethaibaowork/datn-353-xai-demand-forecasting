// Định dạng số và ngày theo kiểu Việt Nam (dấu chấm ngăn nghìn, dấu phẩy thập phân).

const formatters = new Map()

export function num(value, digits = 0) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return '–'
  if (!formatters.has(digits)) {
    formatters.set(digits, new Intl.NumberFormat('vi-VN', { minimumFractionDigits: digits, maximumFractionDigits: digits }))
  }
  return formatters.get(digits).format(value)
}

export function signed(value, digits = 2) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return '–'
  return (value >= 0 ? '+' : '−') + num(Math.abs(value), digits)
}

export function dateVi(iso, withYear = true) {
  if (!iso) return '–'
  const [y, m, d] = String(iso).slice(0, 10).split('-')
  return withYear ? `${d}/${m}/${y}` : `${d}/${m}`
}

export function escapeHtml(text) {
  return String(text ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
}

// Bảng màu chung cho mọi biểu đồ (đã chọn để phân biệt được với người mù màu).
export const COLORS = {
  blue: '#257de0',
  orange: '#f47230',
  aqua: '#00b894',
  yellow: '#f2a600',
  magenta: '#ee7fac',
  green: '#008a17',
  red: '#ec4647',
  ink: '#191919',
  muted: '#5f6368',
  history: '#52514e',
  base: '#8a8a8a',
  dim: '#c2c2c2',
  grid: '#e7e7e7',
}
