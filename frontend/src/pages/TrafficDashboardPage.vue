<script setup>
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import CameraTrafficPanel from '../components/CameraTrafficPanel.vue'
import RoadViolationAlertCard from '../components/RoadViolationAlertCard.vue'
import SnapshotModal from '../components/SnapshotModal.vue'
import VehicleCountCard from '../components/VehicleCountCard.vue'
import VehicleCountHistoryCard from '../components/VehicleCountHistoryCard.vue'
import { alertError, alertSummary } from '../utils/alertAlarm.js'
import { get } from '../utils/apiClient.js'
import { formatClock, formatDateTime } from '../utils/format.js'
import { clearImageCache } from '../utils/imageCache.js'

const POLL_INTERVAL_MS = 5000
const HISTORY_INTERVAL_MS = 30000
// Starting point until each camera card reports how many rows it can display.
// The camera cards cap the history at two rows (see CameraTrafficPanel).
const DEFAULT_PER_PAGE = 2

const cameras = ref([])
const camerasLoading = ref(true)
const overviewError = ref('')
const lastSyncedAt = ref(null)
const cameraPages = reactive({})

const countsCurrent = ref(null)
const countsLoading = ref(false)
const countsError = ref('')

const historyQuery = ref({ range: '1d' })
const history = ref(null)
const historyLoading = ref(false)
const historyError = ref('')

const snapshotModal = reactive({
  open: false,
  imagePath: '',
  title: '',
  subtitle: '',
})

let pollTimer
let historyTimer
let isPolling = false

function ensureCameraState(key) {
  if (!cameraPages[key]) {
    cameraPages[key] = {
      page: 1,
      perPage: DEFAULT_PER_PAGE,
      items: [],
      pagination: { page: 1, pages: 1, total: 0, perPage: DEFAULT_PER_PAGE },
      isLoading: false,
      error: '',
    }
  }

  return cameraPages[key]
}

async function loadOverview() {
  const data = await get('/api/cameras')
  cameras.value = Array.isArray(data?.cameras) ? data.cameras : []

  for (const camera of cameras.value) {
    ensureCameraState(camera.key)
  }
}

async function loadCameraEvents(key, { silent = false } = {}) {
  const state = ensureCameraState(key)

  if (state.isLoading) {
    return
  }

  state.isLoading = true
  if (!silent) {
    state.error = ''
  }

  try {
    const data = await get(`/api/cameras/${encodeURIComponent(key)}/events`, {
      page: state.page,
      per_page: state.perPage,
    })

    state.items = Array.isArray(data?.items) ? data.items : []
    state.pagination = {
      page: data?.page || 1,
      pages: data?.pages || 1,
      total: data?.total || 0,
      perPage: data?.per_page || state.perPage,
    }
    state.error = ''
  } catch (error) {
    state.error = error?.message || 'Unable to load detection history.'
  } finally {
    state.isLoading = false
  }
}

async function loadCurrentCounts() {
  countsLoading.value = true

  try {
    countsCurrent.value = await get('/api/counts/current')
    countsError.value = ''
  } catch (error) {
    countsError.value = error?.message || 'Unable to load vehicle counts.'
  } finally {
    countsLoading.value = false
  }
}

async function loadHistory() {
  historyLoading.value = true

  try {
    history.value = await get('/api/counts/history', historyQuery.value)
    historyError.value = ''
  } catch (error) {
    historyError.value = error?.message || 'Unable to load counting history.'
  } finally {
    historyLoading.value = false
  }
}

function handleHistoryChange(query) {
  historyQuery.value = query
  void loadHistory()
}

async function refreshLive() {
  if (isPolling) {
    return
  }

  isPolling = true

  try {
    await loadOverview()
    await Promise.all([
      ...cameras.value.map((camera) => loadCameraEvents(camera.key, { silent: true })),
      loadCurrentCounts(),
    ])
    overviewError.value = ''
    lastSyncedAt.value = new Date()
  } catch (error) {
    overviewError.value = error?.message || 'Unable to refresh dashboard data.'
  } finally {
    isPolling = false
  }
}

async function initialLoad() {
  camerasLoading.value = true
  overviewError.value = ''

  try {
    await loadOverview()
    await Promise.all(cameras.value.map((camera) => loadCameraEvents(camera.key)))
  } catch (error) {
    overviewError.value = error?.message || 'Unable to load dashboard data.'
  } finally {
    camerasLoading.value = false
    lastSyncedAt.value = new Date()
  }

  await Promise.all([loadCurrentCounts(), loadHistory()])
}

async function handlePageChange(key, page) {
  const state = ensureCameraState(key)
  state.page = page
  await loadCameraEvents(key)
}

async function handlePerPageChange(key, perPage) {
  const state = ensureCameraState(key)

  if (!Number.isInteger(perPage) || perPage < 1 || perPage === state.perPage) {
    return
  }

  // The card size dictates how many rows fit; restart from page 1 so the
  // pagination stays valid.
  state.perPage = perPage
  state.page = 1
  await loadCameraEvents(key, { silent: true })
}

function openSnapshot({ event, camera }) {
  snapshotModal.imagePath = event.full_image_url || event.plate_image_url || ''
  snapshotModal.title = event.plate ? `Vehicle ${event.plate}` : 'Vehicle snapshot'
  snapshotModal.subtitle = [camera?.name, formatDateTime(event.event_time)].filter(Boolean).join(' · ')
  snapshotModal.open = true
}

function closeSnapshot() {
  snapshotModal.open = false
}

function handleVisibilityChange() {
  if (!document.hidden) {
    void refreshLive()
    void loadHistory()
  }
}

onMounted(async () => {
  await initialLoad()

  pollTimer = window.setInterval(() => {
    if (!document.hidden) {
      void refreshLive()
    }
  }, POLL_INTERVAL_MS)

  historyTimer = window.setInterval(() => {
    if (!document.hidden) {
      void loadHistory()
    }
  }, HISTORY_INTERVAL_MS)

  document.addEventListener('visibilitychange', handleVisibilityChange)
})

onBeforeUnmount(() => {
  if (pollTimer) {
    window.clearInterval(pollTimer)
  }
  if (historyTimer) {
    window.clearInterval(historyTimer)
  }

  document.removeEventListener('visibilitychange', handleVisibilityChange)
  clearImageCache()
})
</script>

<template>
  <div class="dashboard-page">
    <header class="dashboard-hero">
      <div class="dashboard-hero__copy">
        <p class="dashboard-hero__eyebrow">Traffic analytics</p>
        <h1>Traffic Analysis Dashboard</h1>
      </div>
      <div class="dashboard-hero__meta">
        <span class="dashboard-live-indicator">
          <span class="dashboard-live-indicator__dot" aria-hidden="true" />
          Live workspace
        </span>
        <span class="dashboard-hero__sync">Updated {{ formatClock(lastSyncedAt) }}</span>
        <button
          class="dashboard-icon-button"
          type="button"
          aria-label="Refresh dashboard"
          title="Refresh dashboard"
          :disabled="camerasLoading"
          @click="refreshLive"
        >
          <i class="bi-arrow-clockwise" :class="{ 'dashboard-icon-button__spin': camerasLoading }" aria-hidden="true" />
        </button>
      </div>
    </header>

    <div v-if="overviewError" class="dashboard-alert" role="alert">
      <i class="bi-exclamation-triangle" aria-hidden="true" />
      <span>{{ overviewError }}</span>
      <button type="button" @click="initialLoad">Retry</button>
    </div>

    <div class="dashboard-top">
      <div class="dashboard-top__alert-slot">
        <RoadViolationAlertCard :summary="alertSummary" :error="alertError" />
      </div>

      <template v-if="cameras.length">
        <CameraTrafficPanel
          v-for="camera in cameras"
          :key="camera.key"
          :camera="camera"
          :events="cameraPages[camera.key]?.items || []"
          :pagination="cameraPages[camera.key]?.pagination"
          :is-loading="cameraPages[camera.key]?.isLoading || false"
          :error="cameraPages[camera.key]?.error || ''"
          @open-snapshot="openSnapshot"
          @update:page="handlePageChange(camera.key, $event)"
          @update:per-page="handlePerPageChange(camera.key, $event)"
          @retry="loadCameraEvents(camera.key)"
        />
      </template>

      <section v-else class="dashboard-empty">
        <i
          class="bi-arrow-repeat"
          :class="{ 'dashboard-empty__spin': camerasLoading }"
          aria-hidden="true"
        />
        <strong>{{ camerasLoading ? 'Loading cameras' : 'No cameras configured' }}</strong>
        <span v-if="camerasLoading">Connecting to the traffic analysis service...</span>
        <span v-else>
          Add cameras through the CAMERA_x_KEY, CAMERA_x_NAME and CAMERA_x_SECRET
          environment variables, then restart the backend.
        </span>
      </section>

      <VehicleCountCard
        :counts="countsCurrent"
        :is-loading="countsLoading"
        :error="countsError"
      />
    </div>

    <VehicleCountHistoryCard
      class="dashboard-history"
      :history="history"
      :loading="historyLoading"
      :error="historyError"
      @change="handleHistoryChange"
    />

    <SnapshotModal
      :open="snapshotModal.open"
      :image-path="snapshotModal.imagePath"
      :title="snapshotModal.title"
      :subtitle="snapshotModal.subtitle"
      @close="closeSnapshot"
    />
  </div>
</template>

<style scoped>
.dashboard-page {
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

.dashboard-hero {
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

.dashboard-hero__copy {
  flex: 1 1 320px;
  min-width: 0;
}

.dashboard-hero__eyebrow {
  margin: 0 0 3px;
  color: var(--positive);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.11em;
  line-height: 1.3;
  text-transform: uppercase;
}

.dashboard-hero h1 {
  margin: 0;
  font-family: 'Space Grotesk', sans-serif;
  font-size: clamp(19px, 1.7vw, 24px);
  font-weight: 700;
  line-height: 1.15;
}

.dashboard-hero__summary {
  max-width: 620px;
  margin: 4px 0 0;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  line-height: 1.35;
}

.dashboard-hero__meta {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  white-space: nowrap;
}

.dashboard-live-indicator {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--accent-text);
}

.dashboard-live-indicator__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background-color: var(--positive);
  box-shadow: 0 0 0 4px var(--positive-bg-soft);
}

.dashboard-icon-button {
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

.dashboard-icon-button:hover:not(:disabled) {
  background-color: var(--surface-hover);
  border-color: var(--positive);
}

.dashboard-icon-button:disabled {
  cursor: wait;
  opacity: 0.6;
}

.dashboard-icon-button__spin {
  animation: dashboard-spin 900ms linear infinite;
}

.dashboard-alert {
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

.dashboard-alert button {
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

.dashboard-top {
  /* ~10% shorter than the original share; the freed height goes to the
     counting history card below. */
  flex: 1.49 1 0;
  min-height: 0;
  display: flex;
  gap: 14px;
}

/* Reserved room on the left for the upcoming alert card. */
.dashboard-top__alert-slot {
  flex: 1 1 240px;
  display: flex;
  min-width: 0;
}

/* Fixed-width LPR cards, packed beside the count card. */
.dashboard-top .camera-panel {
  flex: 0 1 539px;
}

.dashboard-top .count-card {
  flex: 0 0 259px;
}

.dashboard-top .dashboard-empty {
  flex: 1 1 auto;
}

.dashboard-history {
  /* Twice the share the two separate history cards used to take together. */
  flex: 2 1 0;
  min-height: 0;
}

.dashboard-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 200px;
  height: 100%;
  padding: 30px 24px;
  box-sizing: border-box;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  text-align: center;
}

.dashboard-empty i {
  color: var(--accent-text);
  font-size: 28px;
}

.dashboard-empty strong {
  color: var(--text);
  font-size: 15px;
}

.dashboard-empty span {
  max-width: 420px;
  line-height: 1.5;
}

.dashboard-empty__spin {
  animation: dashboard-spin 900ms linear infinite;
}

@keyframes dashboard-spin {
  to { transform: rotate(360deg); }
}

/* Below this width the fixed one-screen layout is abandoned: the page
   scrolls naturally and cards stack/wrap. */
@media (max-width: 1200px) {
  .dashboard-page {
    height: auto;
  }

  .dashboard-top {
    flex: 0 0 auto;
    flex-wrap: wrap;
  }

  .dashboard-top__alert-slot {
    display: none;
  }

  .dashboard-top .camera-panel {
    flex: 1 1 310px;
  }

  .dashboard-top .count-card {
    flex: 1 1 310px;
  }

  .dashboard-history {
    flex: 0 0 auto;
  }
}

@media (prefers-reduced-motion: reduce) {
  .dashboard-icon-button__spin,
  .dashboard-empty__spin {
    animation: none;
  }
}
</style>
