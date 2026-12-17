import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// `npm run dev`   : giao diện chạy ở cổng 5173, các lời gọi /api được chuyển tiếp sang FastAPI cổng 8000.
// `npm run build` : đóng gói ra thư mục dist/, FastAPI tự phục vụ thư mục này tại http://127.0.0.1:8000
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
  build: {
    chunkSizeWarningLimit: 800,
    rollupOptions: {
      output: {
        // Tách thư viện biểu đồ thành tệp riêng: mã của mình nhỏ lại, trình duyệt lưu đệm ECharts tốt hơn.
        manualChunks: { echarts: ['echarts/core', 'echarts/charts', 'echarts/components', 'echarts/renderers'] },
      },
    },
  },
})
