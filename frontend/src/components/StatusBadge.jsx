// Cảnh báo luôn có biểu tượng + chữ, không chỉ dựa vào màu (máy chiếu nhạt màu, người mù màu vẫn đọc được).
const STATUS = {
  CRITICAL_REORDER: { icon: '!', label: 'Cần nhập gấp', className: 'critical' },
  REORDER_SOON: { icon: '◔', label: 'Sắp phải nhập', className: 'soon' },
  HEALTHY: { icon: '✓', label: 'Đủ hàng', className: 'healthy' },
  OVERSTOCK: { icon: '▲', label: 'Dư hàng', className: 'overstock' },
}

export default function StatusBadge({ status, large = false }) {
  const info = STATUS[status] ?? { icon: '?', label: status, className: '' }
  return (
    <span className={`status ${info.className}${large ? ' large' : ''}`}>
      <i aria-hidden="true">{info.icon}</i>
      {info.label}
    </span>
  )
}
