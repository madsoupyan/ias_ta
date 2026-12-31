<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import VehicleSnapshotCard from './VehicleSnapshotCard.vue'
import TrafficEventsTable from './TrafficEventsTable.vue'
import PaginationControls from './PaginationControls.vue'
import { formatRelativeTime } from '../utils/format.js'

// The latest-snapshot panel is intentionally hidden on the dashboard so the
// detection history can use the whole card. Flip this flag to bring it back:
// the component, the camera image endpoints and the lightbox pipeline all
// remain in place.
const SHOW_LATEST_SNAPSHOT = false

// The dashboard shows two detection records at a time per camera card; the
// space-based measurement below still wins when a card gets shorter.
const MAX_DETECTION_ROWS = 2

const props = defineProps({
  camera: { type: Object, required: true },
  events: { type: Array, default: () => [] },
  pagination: {
    type: Object,
    default: () => ({ page: 1, perPage: 6, pages: 1, total: 0 }),
  },
  isLoading: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['open-snapshot', 'update:page', 'update:per-page', 'retry'])

const now = ref(Date.now())
let clockTimer

// --- Auto-sized detection history: request exactly as many rows as the card
// can display so the dashboard never scrolls. --------------------------------
const tableArea = ref(null)
const rowsFit = ref(0)
let resizeObserver
let measureTimer

function measureRows() {
  const area = tableArea.value

  if (!area) {
    return
  }

  const header = area.querySelector('thead')
  const dataRows = Array.from(area.querySelectorAll('tbody tr')).filter(
    (row) => !row.querySelector('.traffic-table__empty'),
  )

  const headerHeight = header ? header.getBoundingClientRect().height : 28
  // Tallest rendered row: guarantees the requested row count never overflows
  // the card (rows are uniform in normal operation, so this is exact).
  const rowHeight = dataRows.length
    ? Math.max(...dataRows.map((row) => row.getBoundingClientRect().height))
    : 41

  if (!rowHeight) {
    return
  }

  // Small buffer keeps the last row comfortably inside the card; the result
  // is capped so each card shows at most two records.
  const fit = Math.min(
    MAX_DETECTION_ROWS,
    Math.max(1, Math.floor((area.clientHeight - headerHeight - 2) / rowHeight)),
  )

  if (fit !== rowsFit.value) {
    rowsFit.value = fit
    emit('update:per-page', fit)
  }
}

function scheduleMeasure() {
  window.clearTimeout(measureTimer)
  measureTimer = window.setTimeout(measureRows, 120)
}

onMounted(() => {
  clockTimer = window.setInterval(() => {
    now.value = Date.now()
  }, 30000)

  // Synchronous first pass so the initial fetch already requests the right
  // number of rows.
  measureRows()

  if (typeof ResizeObserver !== 'undefined' && tableArea.value) {
    resizeObserver = new ResizeObserver(scheduleMeasure)
    resizeObserver.observe(tableArea.value)
  }
})

onBeforeUnmount(() => {
  if (clockTimer) {
    window.clearInterval(clockTimer)
  }
  if (measureTimer) {
    window.clearTimeout(measureTimer)
  }
  if (resizeObserver) {
    resizeObserver.disconnect()
  }
})

// Re-measure once real rows have rendered (their height may differ from the
// placeholder estimate).
watch(
  () => props.events,
  () => {
    void nextTick(measureRows)
  },
)

const latestEvent = computed(() => props.camera?.latest_event || null)

const isLive = computed(() => {
  const receivedAt = latestEvent.value?.received_at

  if (!receivedAt) {
    return false
  }

  const timestamp = Date.parse(receivedAt)

  return !Number.isNaN(timestamp) && now.value - timestamp < 10 * 60 * 1000
})

const lastSeenLabel = computed(() => {
  const receivedAt = latestEvent.value?.received_at

  if (!receivedAt) {
    return 'Awaiting data'
  }

  return `Last seen ${formatRelativeTime(receivedAt, now.value)}`
})

function openSnapshot(event) {
  emit('open-snapshot', { event, camera: props.camera })
}
</script>

<template>
  <section class="camera-panel" :aria-label="`${camera.name} traffic data`">
    <header class="camera-panel__header">
      <div class="camera-panel__heading">
        <p class="camera-panel__eyebrow">Camera</p>
        <h2 class="camera-panel__title">{{ camera.name }}</h2>
      </div>
      <div class="camera-panel__status">
        <span class="camera-panel__state" :class="isLive ? 'camera-panel__state--live' : 'camera-panel__state--idle'">
          <span class="camera-panel__dot" aria-hidden="true" />
          {{ isLive ? 'Live' : lastSeenLabel }}
        </span>
        <button
          class="camera-panel__refresh"
          type="button"
          aria-label="Refresh this camera"
          title="Refresh"
          :disabled="isLoading"
          @click="emit('retry')"
        >
          <i class="bi-arrow-clockwise" :class="{ 'camera-panel__refresh--spin': isLoading }" aria-hidden="true" />
        </button>
      </div>
    </header>

    <VehicleSnapshotCard
      v-if="SHOW_LATEST_SNAPSHOT"
      :event="latestEvent"
      :is-loading="isLoading && !latestEvent"
      @open="openSnapshot"
    />

    <div class="camera-panel__history">
      <header class="camera-panel__history-header">
        <h3>Detection history</h3>
        <span class="camera-panel__history-count">
          {{ pagination.total }} {{ pagination.total === 1 ? 'record' : 'records' }}
        </span>
      </header>

      <div ref="tableArea" class="camera-panel__table-area">
        <TrafficEventsTable
          :rows="events"
          :is-loading="isLoading"
          :error="error"
          @retry="emit('retry')"
          @open-snapshot="openSnapshot"
        />
      </div>

      <PaginationControls
        :page="pagination.page"
        :pages="pagination.pages"
        :total="pagination.total"
        :per-page="pagination.perPage"
        :disabled="isLoading"
        @update:page="emit('update:page', $event)"
      />
    </div>
  </section>
</template>

<style scoped>
.camera-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  min-height: 0;
  padding: 16px;
  box-sizing: border-box;
  overflow: hidden;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.camera-panel__header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
}

.camera-panel__eyebrow {
  margin: 0 0 5px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.11em;
  text-transform: uppercase;
}

.camera-panel__title {
  margin: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 20px;
  line-height: 1.1;
}

.camera-panel__status {
  display: inline-flex;
  align-items: center;
  gap: 9px;
}

.camera-panel__state {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  white-space: nowrap;
}

.camera-panel__state--live {
  color: var(--positive);
}

.camera-panel__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background-color: currentColor;
}

.camera-panel__state--live .camera-panel__dot {
  box-shadow: 0 0 0 4px var(--positive-bg-soft);
}

.camera-panel__refresh {
  width: 30px;
  height: 30px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--text);
  cursor: pointer;
  font-size: 14px;
}

.camera-panel__refresh:hover:not(:disabled) {
  background-color: var(--surface-hover);
  border-color: var(--accent);
}

.camera-panel__refresh:disabled {
  cursor: wait;
  opacity: 0.6;
}

.camera-panel__refresh--spin {
  animation: camera-panel-spin 900ms linear infinite;
}

.camera-panel__history {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
}

.camera-panel__table-area {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-height: 0;
}

.camera-panel__history .pagination {
  margin-top: auto;
}

.camera-panel__history-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.camera-panel__history-header h3 {
  margin: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  font-weight: 700;
}

.camera-panel__history-count {
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
}

@keyframes camera-panel-spin {
  to { transform: rotate(360deg); }
}

/* Fixed one-screen layout: compact vertical rhythm in the camera cards. */
@media (min-width: 1201px) {
  .camera-panel {
    gap: 9px;
  }

  .camera-panel__header {
    padding-bottom: 9px;
  }

  .camera-panel__title {
    font-size: 18px;
  }

  .camera-panel__history {
    gap: 7.2px;
  }

  .camera-panel__history-header h3 {
    font-size: 12.5px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .camera-panel__refresh--spin {
    animation: none;
  }
}
</style>
