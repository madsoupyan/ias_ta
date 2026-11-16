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

const externalTooltipHandler = (context) => {
  const { chart, tooltip } = context
  const tooltipEl = tooltipElRef.value

  if (!tooltipEl) return

  if (tooltip.opacity === 0) {
    tooltipEl.style.opacity = '0'
    return
  }

  if (tooltip.body && tooltip.dataPoints?.length) {
    const dataIndex = tooltip.dataPoints[0].dataIndex
    const timestampLabel = tooltip.title?.[0] || ''

    // Filter out the 'Total' line dataset and keep valid lane datasets
    const lanePoints = tooltip.dataPoints.filter((point) => {
      const dataset = chart.data.datasets[point.datasetIndex]
      return dataset && dataset.label !== 'Total' && dataset.rawLane?.vehicle_types
    })

    // Calculate total across active lanes at this timestamp
    const bucketTotal = lanePoints.reduce((sum, pt) => sum + (pt.parsed.y || 0), 0)

    // Use 3 columns when 3+ lanes are shown, or 2 columns when 2 lanes are shown
    const colCount = lanePoints.length >= 3 ? 3 : Math.max(1, lanePoints.length)

    let innerHtml = `
      <div class="chart-tooltip__header">
        <span class="chart-tooltip__title">${timestampLabel}</span>
        <span class="chart-tooltip__grand-total">Total: <strong>${bucketTotal}</strong></span>
      </div>
      <div class="chart-tooltip__lanes-grid" style="grid-template-columns: repeat(${colCount}, minmax(210px, 1fr));">
    `

    lanePoints.forEach((point) => {
      const dataset = chart.data.datasets[point.datasetIndex]
      const lane = dataset.rawLane
      const entries = Object.entries(lane.vehicle_types)

      innerHtml += `
        <table class="chart-tooltip__table">
          <thead>
            <tr>
              <th colspan="2" class="chart-tooltip__lane-header">
                <span class="chart-tooltip__dot" style="background-color: ${dataset.backgroundColor}"></span>
                <span class="chart-tooltip__lane-name">${dataset.label}</span>
                <span class="chart-tooltip__lane-total">${point.parsed.y}</span>
              </th>
            </tr>
          </thead>
          <tbody>
      `

      for (let i = 0; i < entries.length; i += 2) {
        const [k1, s1] = entries[i]
        const name1 = k1.replace(/_/g, ' ').replace(/\b\w/g, (l) => l.toUpperCase())
        const val1 = s1[dataIndex] || 0

        innerHtml += `<tr>`
        innerHtml += `
          <td class="chart-tooltip__cell">
            <span class="chart-tooltip__key">${name1}</span>
            <span class="chart-tooltip__val">${val1}</span>
          </td>
        `

        if (i + 1 < entries.length) {
          const [k2, s2] = entries[i + 1]
          const name2 = k2.replace(/_/g, ' ').replace(/\b\w/g, (l) => l.toUpperCase())
          const val2 = s2[dataIndex] || 0
          innerHtml += `
            <td class="chart-tooltip__cell">
              <span class="chart-tooltip__key">${name2}</span>
              <span class="chart-tooltip__val">${val2}</span>
            </td>
          `
        } else {
          innerHtml += `<td class="chart-tooltip__cell chart-tooltip__cell--empty"></td>`
        }

        innerHtml += `</tr>`
      }

      innerHtml += `
          </tbody>
        </table>
      `
    })

    innerHtml += `</div>`
    tooltipEl.innerHTML = innerHtml
  }

  // Smart positioning so the wide landscape tooltip never clips off left/right/top edges
  const canvasRect = chart.canvas.getBoundingClientRect()
  const tooltipWidth = tooltipEl.offsetWidth || 680
  const tooltipHeight = tooltipEl.offsetHeight || 220

  let left = tooltip.caretX - tooltipWidth / 2
  const maxLeft = canvasRect.width - tooltipWidth - 8
  left = Math.max(8, Math.min(left, maxLeft))

  // Show above cursor if there's room, otherwise below cursor
  let top = tooltip.caretY - tooltipHeight - 14
  if (top < 8) {
    top = tooltip.caretY + 14
  }

  tooltipEl.style.opacity = '1'
  tooltipEl.style.left = `${left}px`
  tooltipEl.style.top = `${top}px`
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
          laneData[i] += vtypeSeries[i] || 0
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
  const showTotalLine =
    (showAllLanes || props.selectedLanes.includes('total')) && props.selectedVehicleTypes.includes('all')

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

.chart-tooltip {
  position: absolute;
  background: var(--surface-overlay, #18181b);
  border: 1px solid var(--border-strong, rgba(255, 255, 255, 0.16));
  border-radius: 10px;
  color: var(--text, #ffffff);
  padding: 12px 14px;
  pointer-events: none;
  transition: opacity 0.12s ease;
  opacity: 0;
  z-index: 9999;
  font-family: 'Space Grotesk', sans-serif;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.55);
  width: max-content;
  max-width: calc(100% - 16px);
  box-sizing: border-box;
}

.chart-tooltip :deep(.chart-tooltip__header) {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 8px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--border, rgba(255, 255, 255, 0.12));
}

.chart-tooltip :deep(.chart-tooltip__title) {
  font-weight: 700;
  font-size: 13px;
  color: var(--text, #ffffff);
}

.chart-tooltip :deep(.chart-tooltip__grand-total) {
  font-size: 12px;
  color: var(--text-muted, #a3a3a6);
}

.chart-tooltip :deep(.chart-tooltip__grand-total strong) {
  color: var(--accent-text, #4ade80);
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}

/* Landscape grid: places lane tables side-by-side (up to 3 columns per row) */
.chart-tooltip :deep(.chart-tooltip__lanes-grid) {
  display: grid;
  gap: 10px;
  align-items: start;
}

.chart-tooltip :deep(.chart-tooltip__table) {
  width: 100%;
  border-collapse: collapse;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid var(--border, rgba(255, 255, 255, 0.1));
  border-radius: 7px;
  overflow: hidden;
  table-layout: fixed;
}

.chart-tooltip :deep(.chart-tooltip__lane-header) {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 9px;
  background: rgba(255, 255, 255, 0.06);
  border-bottom: 1px solid var(--border, rgba(255, 255, 255, 0.1));
  font-size: 12px;
  font-weight: 700;
  color: var(--text, #ffffff);
  text-align: left;
}

.chart-tooltip :deep(.chart-tooltip__dot) {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.chart-tooltip :deep(.chart-tooltip__lane-name) {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chart-tooltip :deep(.chart-tooltip__lane-total) {
  margin-left: auto;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.08);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.chart-tooltip :deep(.chart-tooltip__table tbody tr:not(:last-child)) {
  border-bottom: 1px solid rgba(255, 255, 255, 0.05);
}

.chart-tooltip :deep(.chart-tooltip__cell) {
  width: 50%;
  padding: 4px 8px;
  font-size: 11px;
  color: var(--text-muted, #a3a3a6);
  vertical-align: middle;
}

.chart-tooltip :deep(.chart-tooltip__cell:first-child) {
  border-right: 1px solid rgba(255, 255, 255, 0.06);
}

.chart-tooltip :deep(.chart-tooltip__key) {
  display: inline-block;
  margin-right: 4px;
}

.chart-tooltip :deep(.chart-tooltip__val) {
  float: right;
  font-weight: 700;
  color: var(--text, #ffffff);
  font-variant-numeric: tabular-nums;
}
</style>
