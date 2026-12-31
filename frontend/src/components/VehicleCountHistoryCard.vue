<script setup>
import { computed, reactive, ref } from 'vue'
import CountHistoryChart from './CountHistoryChart.vue'
import { laneColor } from '../utils/countColors.js'

const props = defineProps({
  history: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['change'])

const RANGES = [
  { key: '5m', label: '5m' },
  { key: '1h', label: '1h' },
  { key: '6h', label: '6h' },
  { key: '12h', label: '12h' },
  { key: '1d', label: '1d' },
  { key: '3d', label: '3d' },
  { key: '1w', label: '1w' },
  { key: '1mon', label: '1mo' },
  { key: '6mon', label: '6mo' },
  { key: '1y', label: '1y' },
]

const selectedRange = ref('1d')
// One entry per chart (top and bottom); each graph keeps its own lane and
// vehicle type selections while the time range is shared by the card.
const graphs = reactive([
  { id: 'top', lanes: ['all'], vehicleTypes: ['all'] },
  { id: 'bottom', lanes: ['all'], vehicleTypes: ['all'] },
])
const customFrom = ref('')
const customTo = ref('')
const customError = ref('')

const lanes = computed(() => props.history?.lanes || [])
const totalData = computed(() => props.history?.total_data || [])
const buckets = computed(() => props.history?.buckets || [])
const laneTotals = computed(() => props.history?.lane_totals || [])
const vehicleTypes = computed(() => props.history?.vehicle_types || [])
const grandTotal = computed(() => props.history?.grand_total ?? 0)
const hasData = computed(() => Boolean(props.history?.has_data))
const bucketKey = computed(() => props.history?.bucket || '1h')

function pad(number) {
  return String(number).padStart(2, '0')
}

function toLocalInput(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
    + `T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function selectRange(key) {
  if (key === 'custom') {
    if (!customFrom.value || !customTo.value) {
      const now = new Date()
      customFrom.value = toLocalInput(new Date(now.getTime() - 24 * 60 * 60 * 1000))
      customTo.value = toLocalInput(now)
    }
    selectedRange.value = 'custom'
    return
  }

  selectedRange.value = key
  customError.value = ''
  emit('change', { range: key })
}

function toggleVehicleType(graph, key) {
  if (key === 'all') {
    graph.vehicleTypes = ['all']
    return
  }
  
  // Remove 'all' if present
  let current = graph.vehicleTypes.filter(k => k !== 'all')
  
  if (current.includes(key)) {
    current = current.filter(k => k !== key)
  } else {
    current.push(key)
  }
  
  // If nothing left, fallback to 'all'
  graph.vehicleTypes = current.length === 0 ? ['all'] : current
}

function toggleLane(graph, laneKey) {
  if (laneKey === 'all') {
    graph.lanes = ['all']
    return
  }

  // Remove 'all' if present
  let current = graph.lanes.filter(k => k !== 'all')

  if (current.includes(laneKey)) {
    current = current.filter(k => k !== laneKey)
  } else {
    current.push(laneKey)
  }

  // If nothing left, fallback to 'all'
  graph.lanes = current.length === 0 ? ['all'] : current
}

function applyCustom() {
  customError.value = ''

  if (!customFrom.value || !customTo.value) {
    customError.value = 'Pick a start and end time.'
    return
  }
  if (customFrom.value >= customTo.value) {
    customError.value = 'The start must be before the end.'
    return
  }

  emit('change', { from: customFrom.value, to: customTo.value })
}
</script>

<template>
  <section class="count-history" aria-label="Historical vehicle counting">
    <header class="count-history__header">
      <div class="count-history__heading">
        <p class="count-history__eyebrow">Counting analytics</p>
        <h2 class="count-history__title">Vehicle Counting History</h2>
      </div>
      <div class="count-history__time">
        <div v-if="selectedRange === 'custom'" class="count-history__custom">
          <label>
            From
            <input v-model="customFrom" type="datetime-local" :disabled="loading" />
          </label>
          <label>
            To
            <input v-model="customTo" type="datetime-local" :disabled="loading" />
          </label>
          <button type="button" class="count-history__apply" :disabled="loading" @click="applyCustom">
            Apply
          </button>
          <span v-if="customError" class="count-history__custom-error">{{ customError }}</span>
        </div>

        <div class="count-history__ranges" role="group" aria-label="Time range">
          <button
            v-for="range in RANGES"
            :key="range.key"
            type="button"
            class="count-history__range"
            :class="{ 'count-history__range--active': selectedRange === range.key }"
            @click="selectRange(range.key)"
          >
            {{ range.label }}
          </button>
          <button
            type="button"
            class="count-history__range"
            :class="{ 'count-history__range--active': selectedRange === 'custom' }"
            @click="selectRange('custom')"
          >
            Custom
          </button>
        </div>
      </div>
    </header>

    <!-- One section per graph; each keeps its own lane/type selection. -->
    <div v-for="graph in graphs" :key="graph.id" class="count-history__graph">
      <!-- Inline Filter Groups with Multi-Select Support -->
      <div class="count-history__filters" aria-label="Counting filters">
        <!-- Lane & Total Selectors Group -->
        <div class="count-history__filter-group" aria-label="Lanes filter">
          <span
            class="count-history__chip count-history__vtype-chip"
            :class="{ 'count-history__chip--active': graph.lanes.includes('all') }"
            @click="toggleLane(graph, 'all')"
          >
            All Lanes
          </span>
          <template v-if="lanes.length">
            <span
              v-for="lane in lanes"
              :key="lane.lane"
              class="count-history__chip count-history__vtype-chip"
              :class="{ 'count-history__chip--active': graph.lanes.includes('all') || graph.lanes.includes(lane.lane) }"
              @click="toggleLane(graph, lane.lane)"
            >
              <span class="count-history__dot" :style="{ backgroundColor: laneColor(lane.lane) }" aria-hidden="true" />
              {{ lane.name }}
              <strong>{{ laneTotals.find((item) => item.lane === lane.lane)?.count ?? 0 }}</strong>
            </span>
          </template>
          <span v-else class="count-history__chip count-history__chip--muted">No lanes configured</span>

          <span
            class="count-history__chip count-history__vtype-chip count-history__chip--total"
            :class="{ 'count-history__chip--active': graph.lanes.includes('all') || graph.lanes.includes('total') }"
            @click="toggleLane(graph, 'total')"
          >
            Total
            <strong>{{ grandTotal }}</strong>
          </span>
        </div>

        <!-- Vehicle Type Selectors Group (Anchored Right) -->
        <div class="count-history__filter-group count-history__filter-group--right" aria-label="Vehicle type filters">
          <span
            class="count-history__chip count-history__vtype-chip"
            :class="{ 'count-history__chip--active': graph.vehicleTypes.includes('all') }"
            @click="toggleVehicleType(graph, 'all')"
          >
            All Types
          </span>
          <span
            v-for="vt in vehicleTypes"
            :key="vt.key"
            class="count-history__chip count-history__vtype-chip"
            :class="{ 'count-history__chip--active': graph.vehicleTypes.includes('all') || graph.vehicleTypes.includes(vt.key) }"
            @click="toggleVehicleType(graph, vt.key)"
          >
            {{ vt.name }}
            <strong>{{ vt.total }}</strong>
          </span>
        </div>
      </div>

      <div class="count-history__chart">
        <CountHistoryChart
          v-if="hasData"
          :buckets="buckets"
          :lanes="lanes"
          :total-data="totalData"
          :bucket-key="bucketKey"
          :selected-vehicle-types="graph.vehicleTypes"
          :selected-lanes="graph.lanes"
        />
        <div v-else class="count-history__empty">
          <i class="bi-bar-chart-line" aria-hidden="true" />
          <strong>{{ loading ? 'Loading counting history' : 'No counting reports in this range' }}</strong>
          <span v-if="!loading">
            Reports appear here as soon as the cameras upload their vehicle counting data.
          </span>
        </div>

        <div v-if="loading" class="count-history__loading" role="status">
          <i class="bi-arrow-repeat" aria-hidden="true" />
        </div>
      </div>
    </div>

    <p v-if="error" class="count-history__error" role="alert">
      <i class="bi-exclamation-triangle" aria-hidden="true" />
      {{ error }}
    </p>
  </section>
</template>

<style scoped>
.count-history {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  min-height: 0;
  height: 100%;
  padding: 16px;
  box-sizing: border-box;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.count-history__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px 18px;
  flex-wrap: wrap;
}

/* Custom range controls (hidden until "Custom" is picked) sit to the left of
   the preset buttons, in the header's right side. */
.count-history__time {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 4px 10px;
  margin-left: auto;
  min-width: 0;
}

.count-history__eyebrow {
  margin: 0 0 4px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.11em;
  text-transform: uppercase;
}

.count-history__title {
  margin: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 18px;
  line-height: 1.1;
}

.count-history__ranges {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.count-history__range {
  padding: 5px 9px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--text-muted);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
}

.count-history__range:hover {
  background-color: var(--surface-hover);
  color: var(--text);
}

.count-history__range--active {
  background-color: var(--accent-bg);
  border-color: var(--accent);
  color: var(--accent-text-hover);
}

.count-history__custom {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  width: fit-content;
  padding: 6px 10px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border);
  border-radius: 8px;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  color: var(--text-muted);
}

.count-history__custom label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.count-history__custom input {
  height: 28px;
  padding: 0 6px;
  background-color: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  color-scheme: dark;
}

.count-history__apply {
  height: 28px;
  padding: 0 12px;
  background-color: var(--accent);
  border: 1px solid var(--accent);
  border-radius: 6px;
  color: var(--text-on-accent);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
}

.count-history__apply:disabled {
  cursor: wait;
  opacity: 0.6;
}

.count-history__custom-error {
  color: var(--danger-text);
}

.count-history__graph {
  display: flex;
  flex: 1 1 0;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
}

.count-history__filters {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.count-history__filter-group {
  display: flex;
  flex-wrap: wrap;
  gap: 5.7px;
  align-items: center;
}

.count-history__filter-group--right {
  margin-left: auto;
  justify-content: flex-end;
}

.count-history__chip {
  display: inline-flex;
  align-items: center;
  gap: 6.65px;
  padding: 3.8px 9.5px;
  background-color: var(--chip-neutral-bg);
  border-radius: 999px;
  color: var(--text-soft);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10.45px;
  white-space: nowrap;
}

.count-history__vtype-chip {
  cursor: pointer;
  background-color: var(--surface-raised);
  border: 1px solid var(--border);
}

.count-history__vtype-chip:hover {
  background-color: var(--surface-hover);
  color: var(--text);
}

.count-history__vtype-chip.count-history__chip--active {
  background-color: var(--accent-bg);
  border-color: var(--accent);
  color: var(--accent-text);
}

.count-history__chip strong {
  color: var(--text);
  font-variant-numeric: tabular-nums;
}

.count-history__dot {
  width: 7.6px;
  height: 7.6px;
  border-radius: 50%;
}

.count-history__chip--total {
  background-color: var(--surface-raised);
}

.count-history__chip--total.count-history__chip--active {
  background-color: var(--accent-bg);
  border-color: var(--accent);
  color: var(--accent-text);
}

.count-history__chip--total strong {
  color: var(--accent-text-hover);
}

.count-history__chip--muted {
  color: var(--text-subtle);
}

.count-history__chart {
  position: relative;
  flex: 1 1 auto;
  min-height: 130px;
}

.count-history__empty {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 7px;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  text-align: center;
}

.count-history__empty i {
  color: var(--accent-text);
  font-size: 24px;
}

.count-history__empty strong {
  color: var(--text);
  font-size: 13px;
}

.count-history__empty span {
  max-width: 340px;
  line-height: 1.45;
}

.count-history__loading {
  position: absolute;
  top: 6px;
  right: 8px;
  color: var(--accent-text);
  font-size: 14px;
}

.count-history__loading i {
  display: inline-block;
  animation: count-history-spin 900ms linear infinite;
}

.count-history__error {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  color: var(--danger-text-soft);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
}

@keyframes count-history-spin {
  to { transform: rotate(360deg); }
}

@media (max-width: 1200px) {
  .count-history {
    height: auto;
  }

  .count-history__graph {
    flex: 0 0 auto;
  }

  .count-history__chart {
    flex: 0 0 auto;
    height: 320px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .count-history__loading i {
    animation: none;
  }
}
</style>
