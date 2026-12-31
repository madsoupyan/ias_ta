<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import PaginationControls from '../components/PaginationControls.vue'
import { refreshAlertSummary } from '../utils/alertAlarm.js'
import { get, post } from '../utils/apiClient.js'
import { formatDateTime, formatValue } from '../utils/format.js'

const STATUS_FILTERS = [
  { key: 'all', label: 'All' },
  { key: 'unresolved', label: 'Unresolved' },
  { key: 'resolved', label: 'Resolved' },
]

const RANGE_FILTERS = [
  { key: 'all', label: 'All time' },
  { key: '24h', label: 'Last 24h' },
  { key: '7d', label: 'Last 7d' },
  { key: '30d', label: 'Last 30d' },
  { key: 'custom', label: 'Custom' },
]

const PER_PAGE = 20

const alerts = ref([])
const pagination = ref({ page: 1, pages: 1, total: 0, perPage: PER_PAGE })
const unresolvedCount = ref(0)
const statusFilter = ref('all')
const isLoading = ref(true)
const loadError = ref('')
const resolvingId = ref(null)

const searchInput = ref('')
const laneFilter = ref('all')
const rangeFilter = ref('all')
const laneOptions = ref([])
const customFrom = ref('')
const customTo = ref('')

let searchDebounce

function pad(number) {
  return String(number).padStart(2, '0')
}

function toLocalInput(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
    + `T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function toIsoUtc(localValue) {
  if (!localValue) {
    return undefined
  }

  const parsed = new Date(localValue)
  return Number.isNaN(parsed.getTime()) ? undefined : parsed.toISOString()
}

function rangeWindow() {
  if (rangeFilter.value === 'all') {
    return {}
  }
  if (rangeFilter.value === 'custom') {
    return { from: toIsoUtc(customFrom.value), to: toIsoUtc(customTo.value) }
  }

  const hours = { '24h': 24, '7d': 24 * 7, '30d': 24 * 30 }[rangeFilter.value]
  if (!hours) {
    return {}
  }
  return { from: new Date(Date.now() - hours * 3600 * 1000).toISOString() }
}

async function loadAlerts(page = 1) {
  isLoading.value = true
  loadError.value = ''

  try {
    const { from, to } = rangeWindow()
    const params = {
      status: statusFilter.value,
      page,
      per_page: PER_PAGE,
    }

    const query = searchInput.value.trim()
    if (query) {
      params.q = query
    }
    if (laneFilter.value !== 'all') {
      params.lane = laneFilter.value
    }
    if (from) {
      params.from = from
    }
    if (to) {
      params.to = to
    }

    const data = await get('/api/alerts', params)

    alerts.value = Array.isArray(data?.items) ? data.items : []
    pagination.value = {
      page: data?.page || 1,
      pages: data?.pages || 1,
      total: data?.total || 0,
      perPage: data?.per_page || PER_PAGE,
    }
    unresolvedCount.value = data?.unresolved_count || 0
    if (Array.isArray(data?.lanes)) {
      laneOptions.value = data.lanes
    }
  } catch (error) {
    loadError.value = error?.message || 'Unable to load alerts.'
  } finally {
    isLoading.value = false
  }
}

function selectStatus(key) {
  if (statusFilter.value === key) {
    return
  }

  statusFilter.value = key
  void loadAlerts(1)
}

function onRangeChange() {
  if (rangeFilter.value === 'custom') {
    if (!customFrom.value || !customTo.value) {
      const now = new Date()
      customFrom.value = toLocalInput(new Date(now.getTime() - 24 * 3600 * 1000))
      customTo.value = toLocalInput(now)
    }
    return
  }

  void loadAlerts(1)
}

watch(searchInput, () => {
  window.clearTimeout(searchDebounce)
  searchDebounce = window.setTimeout(() => {
    void loadAlerts(1)
  }, 300)
})

onBeforeUnmount(() => {
  window.clearTimeout(searchDebounce)
})

async function resolveAlert(alert) {
  if (resolvingId.value) {
    return
  }

  resolvingId.value = alert.id

  try {
    const data = await post(`/api/alerts/${alert.id}/resolve`)
    const updated = data?.alert

    if (updated) {
      const index = alerts.value.findIndex((item) => item.id === updated.id)
      if (index !== -1) {
        alerts.value.splice(index, 1, updated)
      }
    }

    if (data?.changed) {
      unresolvedCount.value = Math.max(0, unresolvedCount.value - 1)
      // Keep the global alarm in sync so it stops as soon as everything is resolved.
      void refreshAlertSummary()
    }
  } catch (error) {
    loadError.value = error?.message || 'Unable to resolve the alert.'
  } finally {
    resolvingId.value = null
  }
}

onMounted(() => {
  void loadAlerts(1)
})
</script>

<template>
  <div class="alerts-page">
    <header class="alerts-hero">
      <div>
        <p class="alerts-hero__eyebrow">Monitoring</p>
        <h1>Alert History</h1>
        <p class="alerts-hero__summary">
          Road violation alerts ingested by the system. Resolving an alert stops
          the dashboard alarm and records who resolved it.
        </p>
      </div>
      <div class="alerts-hero__meta">
        <span
          class="alerts-hero__badge"
          :class="{ 'alerts-hero__badge--active': unresolvedCount > 0 }"
        >
          {{ unresolvedCount }} unresolved
        </span>
        <button
          class="alerts-hero__action"
          type="button"
          aria-label="Refresh alerts"
          title="Refresh alerts"
          :disabled="isLoading"
          @click="loadAlerts(pagination.page)"
        >
          <i class="bi-arrow-clockwise" :class="{ 'alerts-hero__spin': isLoading }" aria-hidden="true" />
        </button>
      </div>
    </header>

    <div class="alerts-toolbar">
      <div class="alerts-filters" role="group" aria-label="Alert status filter">
        <button
          v-for="filter in STATUS_FILTERS"
          :key="filter.key"
          type="button"
          class="alerts-filters__button"
          :class="{ 'alerts-filters__button--active': statusFilter === filter.key }"
          @click="selectStatus(filter.key)"
        >
          {{ filter.label }}
        </button>
      </div>

      <div class="alerts-controls">
        <label class="alerts-controls__search">
          <i class="bi-search" aria-hidden="true" />
          <input
            v-model="searchInput"
            type="search"
            placeholder="Search plate..."
            aria-label="Search by plate number"
          />
        </label>

        <label class="alerts-controls__field">
          Lane
          <select v-model="laneFilter" @change="loadAlerts(1)">
            <option value="all">All Lanes</option>
            <option v-for="lane in laneOptions" :key="lane.lane" :value="lane.lane">
              {{ lane.name }}
            </option>
          </select>
        </label>

        <label class="alerts-controls__field">
          Range
          <select v-model="rangeFilter" @change="onRangeChange">
            <option v-for="range in RANGE_FILTERS" :key="range.key" :value="range.key">
              {{ range.label }}
            </option>
          </select>
        </label>

        <template v-if="rangeFilter === 'custom'">
          <label class="alerts-controls__field">
            From
            <input v-model="customFrom" type="datetime-local" />
          </label>
          <label class="alerts-controls__field">
            To
            <input v-model="customTo" type="datetime-local" />
          </label>
          <button type="button" class="alerts-controls__apply" @click="loadAlerts(1)">
            Apply
          </button>
        </template>
      </div>
    </div>

    <div v-if="loadError" class="alerts-alert" role="alert">
      <i class="bi-exclamation-triangle" aria-hidden="true" />
      <span>{{ loadError }}</span>
      <button type="button" @click="loadAlerts(pagination.page)">Retry</button>
    </div>

    <section class="alerts-panel" aria-label="Road violation alerts">
      <div class="alerts-table__wrapper">
        <table class="alerts-table">
          <thead>
            <tr>
              <th scope="col">Time</th>
              <th scope="col">Camera</th>
              <th scope="col">Plate</th>
              <th scope="col">Violation</th>
              <th scope="col">Status</th>
              <th scope="col" class="alerts-table__col-actions">Action</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="isLoading && !alerts.length">
              <td class="alerts-table__empty" colspan="6">
                <i class="bi-arrow-repeat alerts-table__spin" aria-hidden="true" />
                Loading alerts...
              </td>
            </tr>
            <tr v-else-if="!alerts.length">
              <td class="alerts-table__empty" colspan="6">
                <i class="bi-bell-slash" aria-hidden="true" />
                No road violation alerts found.
              </td>
            </tr>
            <tr v-for="alert in alerts" v-else :key="alert.id">
              <td class="alerts-table__time">{{ formatDateTime(alert.received_at) }}</td>
              <td>{{ alert.camera?.name || '--' }}</td>
              <td class="alerts-table__plate">{{ formatValue(alert.plate) }}</td>
              <td>{{ alert.violation_type || alert.event_type || 'Road violation' }}</td>
              <td>
                <span v-if="alert.resolved" class="alerts-table__status alerts-table__status--resolved">
                  Resolved
                  <span v-if="alert.resolved_by" class="alerts-table__resolver">
                    by {{ alert.resolved_by }}
                  </span>
                  <time
                    v-if="alert.resolved_at"
                    class="alerts-table__resolved-at"
                    :title="`Resolved ${formatDateTime(alert.resolved_at)}`"
                  >
                    {{ formatDateTime(alert.resolved_at) }}
                  </time>
                </span>
                <span v-else class="alerts-table__status alerts-table__status--unresolved">
                  Unresolved
                </span>
              </td>
              <td>
                <button
                  v-if="!alert.resolved"
                  type="button"
                  class="alerts-table__resolve"
                  :disabled="resolvingId === alert.id"
                  @click="resolveAlert(alert)"
                >
                  {{ resolvingId === alert.id ? 'Resolving...' : 'Resolve Alert' }}
                </button>
                <span v-else class="alerts-table__muted">--</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <PaginationControls
        v-if="pagination.total > 0"
        :page="pagination.page"
        :pages="pagination.pages"
        :total="pagination.total"
        :per-page="pagination.perPage"
        :disabled="isLoading"
        @update:page="loadAlerts"
      />
    </section>
  </div>
</template>

<style scoped>
.alerts-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
  width: 100%;
  height: 100%;
  min-height: 0;
  padding: 14px;
  box-sizing: border-box;
  color: var(--text);
}

.alerts-hero {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 20px;
  padding: 10px 16px;
  box-sizing: border-box;
  background-color: var(--surface);
  background-image: linear-gradient(115deg, var(--accent-bg-faint), transparent 48%),
    repeating-linear-gradient(90deg, transparent 0, transparent 44px, var(--app-bg-grid) 45px, transparent 46px);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.alerts-hero__eyebrow {
  margin: 0 0 3px;
  color: var(--positive);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.11em;
  line-height: 1.3;
  text-transform: uppercase;
}

.alerts-hero h1 {
  margin: 0;
  font-family: 'Space Grotesk', sans-serif;
  font-size: clamp(19px, 1.7vw, 24px);
  font-weight: 700;
  line-height: 1.15;
}

.alerts-hero__summary {
  max-width: 620px;
  margin: 4px 0 0;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  line-height: 1.35;
}

.alerts-hero__meta {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
}

.alerts-hero__badge {
  padding: 4px 10px;
  background-color: var(--chip-neutral-bg);
  border-radius: 999px;
  color: var(--text-soft);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

.alerts-hero__badge--active {
  background-color: var(--danger-bg-subtle);
  color: var(--danger-text-strong);
}

.alerts-hero__action {
  width: 32px;
  height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--text);
  cursor: pointer;
  font-size: 15px;
}

.alerts-hero__action:hover:not(:disabled) {
  background-color: var(--surface-hover);
  border-color: var(--accent);
}

.alerts-hero__action:disabled {
  cursor: wait;
  opacity: 0.6;
}

.alerts-hero__spin {
  animation: alerts-spin 900ms linear infinite;
}

/* One toolbar: status chips on the left, search/lane/range on the right. */
.alerts-toolbar {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px 14px;
}

.alerts-filters {
  flex: 0 0 auto;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.alerts-filters__button {
  padding: 5px 12px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--text-muted);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
}

.alerts-filters__button:hover {
  background-color: var(--surface-hover);
  color: var(--text);
}

.alerts-filters__button--active {
  background-color: var(--accent-bg);
  border-color: var(--accent);
  color: var(--accent-text-hover);
}

.alerts-controls {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-left: auto;
}

.alerts-controls__field {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  white-space: nowrap;
}

.alerts-controls__search {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 30px;
  min-width: 220px;
  padding: 0 10px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--text-muted);
}

.alerts-controls__search input {
  flex: 1 1 auto;
  min-width: 0;
  background: transparent;
  border: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  outline: none;
}

.alerts-controls select,
.alerts-controls input[type='datetime-local'] {
  height: 30px;
  padding: 0 8px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
}

.alerts-controls input[type='datetime-local'] {
  font-size: 11px;
  color-scheme: dark;
}

.alerts-controls__apply {
  height: 30px;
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

.alerts-controls__apply:hover {
  background-color: var(--accent-hover);
  border-color: var(--accent-hover);
}

.alerts-alert {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 13px;
  background-color: var(--danger-bg-subtle);
  border: 1px solid var(--danger-border-indicator);
  border-radius: 7px;
  color: var(--danger-text-strong);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
}

.alerts-alert button {
  margin-left: auto;
  padding: 0;
  background: transparent;
  border: 0;
  color: var(--danger-text);
  cursor: pointer;
  font: inherit;
  font-weight: 700;
  text-decoration: underline;
}

.alerts-panel {
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px;
  box-sizing: border-box;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.alerts-table__wrapper {
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
  border: 1px solid var(--border);
  border-radius: 8px;
}

.alerts-table {
  width: 100%;
  border-collapse: collapse;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 15.6px;
}

.alerts-table th {
  position: sticky;
  top: 0;
  z-index: 1;
  padding: 7px 10px;
  background-color: var(--surface-raised);
  border-bottom: 1px solid var(--border-strong);
  color: var(--text-muted);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-align: left;
  text-transform: uppercase;
  white-space: nowrap;
}

.alerts-table td {
  padding: 8px 10px;
  border-bottom: 1px solid var(--border);
  vertical-align: middle;
}

.alerts-table tbody tr:last-child td {
  border-bottom: 0;
}

.alerts-table tbody tr:hover td {
  background-color: var(--surface-hover-strong);
}

.alerts-table__time {
  color: var(--text-soft);
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.alerts-table__plate {
  color: var(--accent-text-hover);
  font-weight: 700;
  letter-spacing: 0.04em;
}

.alerts-table__status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 13.65px;
  font-weight: 700;
  white-space: nowrap;
}

.alerts-table__status--unresolved {
  background-color: var(--danger-bg-subtle);
  color: var(--danger-text-strong);
}

.alerts-table__status--resolved {
  background-color: var(--positive-bg-soft);
  color: var(--positive);
}

.alerts-table__resolver {
  font-weight: 400;
}

.alerts-table__resolved-at {
  color: var(--text-muted);
  font-weight: 400;
  font-size: 13px;
}

.alerts-table__resolve {
  padding: 5px 11px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--text);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

.alerts-table__resolve:hover:not(:disabled) {
  background-color: var(--accent-bg);
  border-color: var(--accent);
  color: var(--accent-text-hover);
}

.alerts-table__resolve:disabled {
  cursor: wait;
  opacity: 0.6;
}

.alerts-table__empty {
  padding: 34px 12px;
  color: var(--text-muted);
  font-size: 12px;
  text-align: center;
}

.alerts-table__empty i {
  margin-right: 7px;
  color: var(--accent-text);
}

.alerts-table__muted {
  color: var(--text-subtle);
}

.alerts-table__spin {
  display: inline-block;
  animation: alerts-spin 900ms linear infinite;
}

@keyframes alerts-spin {
  to { transform: rotate(360deg); }
}

@media (prefers-reduced-motion: reduce) {
  .alerts-hero__spin,
  .alerts-table__spin {
    animation: none;
  }
}
</style>
