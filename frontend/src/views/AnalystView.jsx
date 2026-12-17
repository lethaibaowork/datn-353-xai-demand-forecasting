import { useEffect, useState } from 'react'
import { api } from '../api.js'
import CsvUpload from './analyst/CsvUpload.jsx'
import FailureCases from './analyst/FailureCases.jsx'
import FormulaHandbook from './analyst/FormulaHandbook.jsx'
import GlobalShap from './analyst/GlobalShap.jsx'
import ModelComparison from './analyst/ModelComparison.jsx'
import RegimeErrors from './analyst/RegimeErrors.jsx'

export const ANALYST_TABS = [
  { id: 'mo-hinh', label: 'Đối sánh mô hình', needsBacktest: true },
  { id: 'nhom-hang', label: 'Sai số theo nhóm', needsBacktest: true },
  { id: 'ca-loi', label: 'Ca lỗi trung thực', needsBacktest: true },
  { id: 'shap', label: 'SHAP toàn cục & độ ổn định' },
  { id: 'csv', label: 'Thử CSV mới' },
  { id: 'so-tay', label: 'Sổ tay công thức' },
]

/** Vai trò 2: Chuyên viên Phân tích Dữ liệu. Mỗi tab trả lời một câu hỏi. */
export default function AnalystView({ tab, onTab }) {
  const [backtest, setBacktest] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { api.backtest().then(setBacktest).catch((e) => setError(e.message)) }, [])

  const current = ANALYST_TABS.find((t) => t.id === tab) ?? ANALYST_TABS[0]
  let body
  if (current.needsBacktest && error) body = <div className="alert error">{error}</div>
  else if (current.needsBacktest && !backtest) body = <div className="card placeholder">Đang tải kết quả kiểm thử…</div>
  else if (current.needsBacktest && !backtest.available) body = <div className="alert warn">{backtest.message}</div>
  else if (current.id === 'mo-hinh') body = <ModelComparison data={backtest} />
  else if (current.id === 'nhom-hang') body = <RegimeErrors data={backtest} />
  else if (current.id === 'ca-loi') body = <FailureCases data={backtest} />
  else if (current.id === 'shap') body = <GlobalShap />
  else if (current.id === 'csv') body = <CsvUpload />
  else body = <FormulaHandbook />

  return (
    <>
      <nav className="tabs" aria-label="Các mục phân tích">
        {ANALYST_TABS.map((t) => (
          <button key={t.id} type="button" className={t.id === current.id ? 'on' : ''} aria-current={t.id === current.id ? 'page' : undefined} onClick={() => onTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>
      {body}
    </>
  )
}
