import { useEffect, useState } from 'react'
import { api } from './api.js'
import AnalystView from './views/AnalystView.jsx'
import ManagerView from './views/ManagerView.jsx'

// Vai trò và tab nằm trong địa chỉ trang (#quan-ly, #phan-tich/shap) để mở lại hay chia sẻ đúng màn hình.
function useHashRoute() {
  const read = () => window.location.hash.replace(/^#\/?/, '').split('/')
  const [parts, setParts] = useState(read)
  useEffect(() => {
    const onChange = () => setParts(read())
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return parts
}

const ROLES = [
  { id: 'quan-ly', label: 'Quản lý Kho & Kinh doanh' },
  { id: 'phan-tich', label: 'Chuyên viên Phân tích dữ liệu' },
]

export default function App() {
  const [role, tab] = useHashRoute()
  const [health, setHealth] = useState(null)
  useEffect(() => { api.health().then(setHealth).catch(() => setHealth({ status: 'offline' })) }, [])

  const active = role === 'phan-tich' ? 'phan-tich' : 'quan-ly'
  let badge = { className: '', text: 'Đang kết nối…' }
  if (health?.status === 'offline') badge = { className: 'bad', text: 'Mất kết nối máy chủ' }
  else if (health?.ml?.mode === 'ml') badge = { className: 'good', text: `Mô hình: ${health.ml.model_name.replace(/_/g, ' ')}` }
  else if (health) badge = { className: 'warn', text: 'Chế độ dự phòng thống kê' }

  return (
    <div className="page">
      <header className="topbar">
        <div>
          <h1>Dự báo nhu cầu tiêu thụ &amp; AI giải thích được</h1>
          <p>Đồ án tốt nghiệp #353 · Hà Quang Dự · MSSV 1771020159 · Dữ liệu M5 (Walmart)</p>
        </div>
        <div className="topbar-right">
          <span className="offline-badge" title="Mô hình, dữ liệu và giao diện đều nằm trong thư mục dự án. Khi dự báo không gọi dịch vụ nào trên Internet, không cần GPU.">
            Offline 100% · Chạy trực tiếp trên CPU máy cá nhân
          </span>
          <span className={`health ${badge.className}`}>{badge.text}</span>
          <div className="role-switch" role="group" aria-label="Chọn vai trò">
            {ROLES.map((r) => (
              <button key={r.id} type="button" className={r.id === active ? 'on' : ''} aria-pressed={r.id === active}
                      onClick={() => { window.location.hash = r.id }}>
                {r.label}
              </button>
            ))}
          </div>
        </div>
      </header>
      <main>
        {active === 'quan-ly'
          ? <ManagerView />
          : <AnalystView tab={tab} onTab={(id) => { window.location.hash = `phan-tich/${id}` }} />}
      </main>
    </div>
  )
}
