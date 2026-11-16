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

// External HTML Tooltip Handler rendered as a landscape layout with 3 columns (2 lanes/items per row)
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

    let innerHtml = `<div class="chart-tooltip__title">${timestampLabel}</div><div class="chart-tooltip-grid">`

    // Flatten valid lane items into a single list of vehicle type metrics to display 2 per row across 3 columns
    let allEntries = []
    tooltip.dataPoints.forEach((point) => {
      const dataset = chart.data.datasets[point.datasetIndex]
      if (dataset.label === 'Total') return

      const lane = dataset.rawLane
      if (!lane || !lane.vehicle_types) return

      Object.entries(lane.vehicle_types).forEach(([k, s]) => {
        const name = k.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())
        const val = s[dataIndex] || 0
        allEntries.push({ laneName: dataset.label, color: dataset.backgroundColor, name, val })
      })
    })

    // If no vehicle types found, fallback to points summary
    if (allEntries.length === 0) {
      tooltip.dataPoints.forEach((point) => {
        const dataset = chart.data.datasets[point.datasetIndex]
        if (dataset.label === 'Total') return
        allEntries.push({ laneName: dataset.label, color: dataset.backgroundColor, name: 'Count', val: point.parsed.y })
      })
    }

    // Render items in groups of 2 (so each row has 2 items, structured nicely)
    allEntries.forEach((entry) => {
      innerHtml += `
        <div class="chart-tooltip__card">
          <div class="chart-tooltip__card-header">
            <span class="chart-tooltip__dot" style="background-color: ${entry.color}"></span>
            <span class="chart-tooltip__lane-name">${entry.laneName}</span>
          </div>
          <div class="chart-tooltip__card-body">
            <span class="chart-tooltip__key">${entry.name}:</span>
            <span class="chart-tooltip__val">${entry.val}</span>
          </div>
        </div>
      `
    })

    innerHtml += `</div>`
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

/* External HTML Tooltip Landscape 3-Column Styling */
.chart-tooltip {
  position: absolute;
  background: var(--surface-overlay, #1d1d1f);
  border: 1px solid var(--border, rgba(255, 255, 255, 0.12));
  border-radius: 10px;
  color: var(--text, #ffffff);
  padding: 14px 18px;
  pointer-events: none;
  transition: opacity 0.15s ease;
  opacity: 0;
  z-index: 9999;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5);
  width: max-content;
  max-width: 580px;
}

.chart-tooltip__title {
  font-weight: 700;
  font-size: 14px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--border, rgba(255, 255, 255, 0.12));
  padding-bottom: 6px;
  color: var(--text, #ffffff);
  text-align: center;
}

.chart-tooltip-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(140px, 1fr)); /* Exactly 3 columns landscape layout */
  gap: 10px 14px;
}

.chart-tooltip__card {
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid var(--border, rgba(255, 255, 255, 0.08));
  border-radius: 6px;
  padding: 6px 10px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.chart-tooltip__card-header {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 700;
  font-size: 11px;
  color: var(--text-muted, #a3a3a6);
  border-bottom: 1px dashed var(--border, rgba(255, 255, 255, 0.08));
  padding-bottom: 3px;
}

.chart-tooltip__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.chart-tooltip__lane-name {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.chart-tooltip__card-body {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
}

.chart-tooltip__key {
  color: var(--text-muted, #a3a3a6);
}

.chart-tooltip__val {
  font-weight: 700;
  color: var(--text, #ffffff);
  font-variant-numeric: tabular-nums;
}
</style>
