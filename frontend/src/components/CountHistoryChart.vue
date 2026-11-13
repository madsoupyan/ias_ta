<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  BarController,
  BarElement,
  CategoryScale,
  Chart,
  Filler,
  Legend,
  LineController,
  LineElement,
  LinearScale,
  PointElement,
  Tooltip,
} from 'chart.js'
import { LANE_COLORS } from '../utils/countColors.js'
import { theme } from '../utils/theme.js'

Chart.register(
  BarController,
  BarElement,
  LineController,
  LineElement,
  PointElement,
  LinearScale,
  CategoryScale,
  Tooltip,
  Legend,
  Filler,
)

const props = defineProps({
  buckets: { type: Array, default: () => [] },
  lanes: { type: Array, default: () => [] },
  totalData: { type: Array, default: () => [] },
  bucketKey: { type: String, default: '1h' },
  selectedVehicleTypes: { type: Array, default: () => ['all'] },
  selectedLanes: { type: Array, default: () => ['all'] },
})

const canvas = ref(null)
const tooltipElRef = ref(null)
let chart

function cssVar(name, fallback) {
  if (typeof document === 'undefined') {
    return fallback
  }
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value || fallback
}

function labelFor(iso) {
  const date = new Date(iso)

  if (Number.isNaN(date.getTime())) {
    return iso
  }

  const pad = (number) => String(number).padStart(2, '0')
  const month = date.toLocaleString('en', { month: 'short' })
  const clock = `${pad(date.getHours())}:${pad(date.getMinutes())}`

  if (['1m', '5m', '15m', '30m'].includes(props.bucketKey)) {
    return clock
  }

  if (['1h', '3h', '6h'].includes(props.bucketKey)) {
    return date.getHours() === 0 ? `${pad(date.getDate())} ${month}` : clock
  }

  return `${pad(date.getDate())} ${month}`
}

// External HTML Tooltip Handler rendered as a structured table layout
const externalTooltipHandler = (context) => {
  const { chart, tooltip } = context
  let tooltipEl = tooltipElRef.value

  if (!tooltipEl) return

  if (tooltip.opacity === 0) {
    tooltipEl.style.opacity = 0
    return
  }

  if (tooltip.body) {
    const dataIndex = tooltip.dataPoints[0].dataIndex
    const timestampLabel = tooltip.title[0] || ''

    let innerHtml = `<div class="chart-tooltip__title">${timestampLabel}</div><div class="chart-tooltip-table-wrapper"><table class="chart-tooltip__table">`

    tooltip.dataPoints.forEach((point) => {
      const dataset = chart.data.datasets[point.datasetIndex]
      
      if (dataset.label === 'Total') {
        return
      }

      const lane = dataset.rawLane
      if (!lane || !lane.vehicle_types) return

      innerHtml += `
        <thead>
          <tr>
            <th colspan="2" class="chart-tooltip__lane-header">
              <span class="chart-tooltip__dot" style="background-color: ${dataset.backgroundColor}"></span>
              <span>${dataset.label}</span>
              <span class="chart-tooltip__lane-total">Total: ${point.parsed.y}</span>
            </th>
          </tr>
        </thead>
        <tbody>
      `

      const entries = Object.entries(lane.vehicle_types)
      for (let i = 0; i < entries.length; i += 2) {
        const [k1, s1] = entries[i]
        const name1 = k1.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())
        const val1 = s1[dataIndex] || 0

        innerHtml += `<tr>`
        innerHtml += `
          <td class="chart-tooltip__cell">
            <span class="chart-tooltip__key">${name1}:</span>
            <span class="chart-tooltip__val">${val1}</span>
          </td>
        `

        if (i + 1 < entries.length) {
          const [k2, s2] = entries[i + 1]
          const name2 = k2.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())
          const val2 = s2[dataIndex] || 0
          innerHtml += `
            <td class="chart-tooltip__cell">
              <span class="chart-tooltip__key">${name2}:</span>
              <span class="chart-tooltip__val">${val2}</span>
            </td>
          `
        } else {
          innerHtml += `<td class="chart-tooltip__cell"></td>`
        }
        innerHtml += `</tr>`
      }

      innerHtml += `</tbody>`
    })

    innerHtml += `</table></div>`
    tooltipEl.innerHTML = innerHtml
  }

  const { offsetLeft: positionX, offsetTop: positionY } = chart.canvas

  tooltipEl.style.opacity = 1
  tooltipEl.style.left = positionX + tooltip.caretX + 'px'
  tooltipEl.style.top = positionY + tooltip.caretY + 'px'
  tooltipEl.style.transform = 'translate(-50%, -105%)'
}

function buildChart() {
  if (!canvas.value) {
    return
  }

  if (chart) {
    chart.destroy()
    chart = undefined
  }

  const tick = cssVar('--text-muted', '#a3a3a6')
  const grid = cssVar('--border', 'rgba(255, 255, 255, 0.12)')
  const strong = cssVar('--text', '#ffffff')
  const panel = cssVar('--surface-raised', '#1d1d1f')

  const datasets = []

  props.lanes.forEach((lane, index) => {
    const showAllLanes = props.selectedLanes.includes('all')
    const isLaneSelected = showAllLanes || props.selectedLanes.includes(lane.lane)
    if (!isLaneSelected) return

    let laneData = []
    const showAllTypes = props.selectedVehicleTypes.includes('all')

    if (showAllTypes) {
      laneData = lane.data
    } else {
      const bucketLength = props.buckets.length
      laneData = new Array(bucketLength).fill(0)
      
      props.selectedVehicleTypes.forEach((vtype) => {
        const vtypeSeries = lane.vehicle_types?.[vtype] || []
        for (let i = 0; i < bucketLength; i++) {
          laneData[i] += (vtypeSeries[i] || 0)
        }
      })
    }

    datasets.push({
      type: 'bar',
      label: lane.name,
      data: laneData,
      backgroundColor: LANE_COLORS[index % LANE_COLORS.length],
      stack: 'lanes',
      borderWidth: 0,
      borderRadius: 2,
      barPercentage: 0.92,
      categoryPercentage: 0.9,
      rawLane: lane,
    })
  })

  const showAllLanes = props.selectedLanes.includes('all')
  const showTotalLine = (showAllLanes || props.selectedLanes.includes('total')) && props.selectedVehicleTypes.includes('all')
  
  if (showTotalLine) {
    datasets.push({
      type: 'line',
      label: 'Total',
      data: props.totalData,
      borderColor: strong,
      backgroundColor: 'transparent',
      borderWidth: 2,
      pointRadius: 0,
      pointHoverRadius: 3,
      tension: 0.25,
      order: 0,
    })
  }

  chart = new Chart(canvas.value.getContext('2d'), {
    type: 'bar',
    data: {
      labels: props.buckets.map(labelFor),
      datasets,
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: 'index', intersect: false },
      scales: {
        x: {
          stacked: true,
          ticks: { color: tick, maxRotation: 0, autoSkip: true, maxTicksLimit: 14 },
          grid: { display: false },
          border: { color: grid },
        },
        y: {
          stacked: true,
          beginAtZero: true,
          ticks: { color: tick, precision: 0 },
          grid: { color: grid },
          border: { display: false },
        },
      },
      plugins: {
        legend: {
          display: false,
        },
        tooltip: {
          enabled: false,
          external: externalTooltipHandler,
        },
      },
    },
  })
}

watch(
  () => [props.buckets, props.lanes, props.totalData, props.bucketKey, props.selectedVehicleTypes, props.selectedLanes],
  () => buildChart(),
  { deep: true },
)

watch(theme, () => buildChart())

onMounted(() => buildChart())

onBeforeUnmount(() => {
  if (chart) {
    chart.destroy()
    chart = undefined
  }
})
</script>

<template>
  <div class="count-chart">
    <canvas ref="canvas" aria-label="Historical vehicle counts per lane" />
    <div ref="tooltipElRef" class="chart-tooltip"></div>
  </div>
</template>

<style scoped>
.count-chart {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 0;
}

.count-chart canvas {
  width: 100% !important;
  height: 100% !important;
}

/* External HTML Tooltip Styling (+30% Font Sizes & Increased Gap) */
.chart-tooltip {
  position: absolute;
  background: var(--surface-raised, #1d1d1f);
  border: 1px solid var(--border, rgba(255, 255, 255, 0.12));
  border-radius: 8px;
  color: var(--text, #ffffff);
  padding: 12px 16px;
  pointer-events: none;
  transition: opacity 0.15s ease;
  opacity: 0;
  z-index: 9999;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px; /* Increased by ~30% from 11px */
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
  max-width: 750px;
}

.chart-tooltip__title {
  font-weight: 700;
  font-size: 15px; /* Increased by ~30% from 12px */
  margin-bottom: 10px;
  border-bottom: 1px solid var(--border, rgba(255, 255, 255, 0.12));
  padding-bottom: 6px;
  color: var(--text, #ffffff);
  text-align: center;
}

.chart-tooltip-table-wrapper {
  display: flex;
  gap: 24px; /* Increased gap between lanes side-by-side */
  overflow-x: auto;
}

.chart-tooltip__table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0 4px;
}

.chart-tooltip__lane-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 700;
  font-size: 13px; /* Scaled up */
  padding: 6px 8px;
  background: rgba(255, 255, 255, 0.05);
  border-radius: 4px;
  color: var(--text, #ffffff);
  text-align: left;
}

.chart-tooltip__dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.chart-tooltip__lane-total {
  margin-left: auto;
  opacity: 0.9;
  font-size: 12px; /* Scaled up */
}

.chart-tooltip__cell {
  padding: 4px 8px;
  width: 50%;
  color: var(--text-muted, #a3a3a6);
  font-size: 13px; /* Increased by ~30% from 10px */
  display: flex;
  justify-content: space-between;
  gap: 16px; /* Increased gap between the two columns inside the table */
}

.chart-tooltip__val {
  font-weight: 600;
  color: var(--text, #ffffff);
}
</style>
