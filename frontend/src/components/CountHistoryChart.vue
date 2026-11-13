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
  selectedVehicleType: { type: String, default: 'all' },
})

const canvas = ref(null)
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

  const datasets = props.lanes.map((lane, index) => {
    const laneData = props.selectedVehicleType === 'all'
      ? lane.data
      : (lane.vehicle_types?.[props.selectedVehicleType] || [])

    return {
      type: 'bar',
      label: lane.name,
      data: laneData,
      backgroundColor: LANE_COLORS[index % LANE_COLORS.length],
      stack: 'lanes',
      borderWidth: 0,
      borderRadius: 2,
      barPercentage: 0.92,
      categoryPercentage: 0.9,
    }
  })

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
          labels: {
            color: strong,
            boxWidth: 10,
            boxHeight: 10,
            usePointStyle: true,
            font: { family: "'Space Grotesk', sans-serif", size: 11 },
          },
        },
        tooltip: {
          backgroundColor: panel,
          titleColor: strong,
          bodyColor: tick,
          borderColor: grid,
          borderWidth: 1,
          padding: 10,
          titleFont: { family: "'Space Grotesk', sans-serif" },
          bodyFont: { family: "'Space Grotesk', sans-serif" },
        },
      },
    },
  })
}

watch(
  () => [props.buckets, props.lanes, props.totalData, props.bucketKey, props.selectedVehicleType],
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
</style>
