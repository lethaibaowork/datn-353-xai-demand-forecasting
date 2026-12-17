import { useEffect, useRef } from 'react'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, ScatterChart } from 'echarts/charts'
import { AriaComponent, GridComponent, LegendComponent, MarkLineComponent, TooltipComponent, VisualMapComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

// Chỉ nạp những loại biểu đồ mà Dashboard dùng tới, để tệp build nhẹ.
echarts.use([BarChart, LineChart, ScatterChart, AriaComponent, GridComponent, LegendComponent, MarkLineComponent, TooltipComponent, VisualMapComponent, CanvasRenderer])

/** Bọc ECharts thành một component React: truyền `option` vào là vẽ. */
export default function EChart({ option, height = 360, label }) {
  const element = useRef(null)
  const chart = useRef(null)

  useEffect(() => {
    chart.current = echarts.init(element.current)
    const observer = new ResizeObserver(() => chart.current?.resize())
    observer.observe(element.current)
    return () => {
      observer.disconnect()
      chart.current.dispose()
      chart.current = null
    }
  }, [])

  useEffect(() => {
    chart.current?.setOption({ animationDuration: 350, textStyle: { fontFamily: 'system-ui, "Segoe UI", sans-serif' }, ...option }, true)
  }, [option])

  return <div ref={element} role="img" aria-label={label} style={{ width: '100%', height }} />
}
