// Mọi lời gọi tới backend đi qua tệp này. Giao diện không tự tính dự báo hay SHAP,
// chỉ hiển thị những gì FastAPI trả về, nên số trên màn hình luôn khớp với mô hình.

async function request(path, options = {}) {
  let response
  try {
    response = await fetch(path, options)
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('Không kết nối được tới máy chủ. Hãy kiểm tra cửa sổ chạy uvicorn còn mở không.')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    let message = body?.detail
    if (Array.isArray(message)) message = message.map((e) => e.msg).join('; ')
    const failure = new Error(message || `Máy chủ trả về lỗi ${response.status}`)
    failure.body = body
    throw failure
  }
  return body
}

function query(params) {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) search.set(key, value)
  })
  return search.toString()
}

export const api = {
  health: () => request('/api/health'),
  overview: (horizon) => request(`/api/overview?${query({ horizon })}`),
  catalog: (horizon) => request(`/api/catalog?${query({ horizon })}`),
  replenishment: (horizon, filters, signal) => request(`/api/replenishment-plan?${query({ horizon, ...filters })}`, { signal }),
  exportUrl: (horizon, filters, delimiter) => `/api/replenishment-plan/export-csv?${query({ horizon, ...filters, delimiter })}`,
  forecastExplain: (payload, signal) =>
    request('/api/forecast-explain', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal,
    }),
  backtest: () => request('/api/analytics/backtest'),
  globalShap: () => request('/api/analytics/global-shap'),
  uploadCsv: (file, horizon) => {
    const form = new FormData()
    form.append('file', file)
    form.append('horizon', String(horizon))
    return request('/api/upload-csv-forecast', { method: 'POST', body: form })
  },
  sampleCsvFile: async () => {
    const response = await fetch('/api/sample-csv')
    if (!response.ok) throw new Error('Không tải được tệp mẫu từ máy chủ.')
    return new File([await response.blob()], 'sample_enterprise_upload.csv', { type: 'text/csv' })
  },
  retrainStatus: () => request('/api/admin/retrain'),
  retrainStart: () => request('/api/admin/retrain', { method: 'POST' }),
}
