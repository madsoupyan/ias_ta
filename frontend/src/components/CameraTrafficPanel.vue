<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import VehicleSnapshotCard from './VehicleSnapshotCard.vue'
import TrafficEventsTable from './TrafficEventsTable.vue'
import PaginationControls from './PaginationControls.vue'
import { formatRelativeTime } from '../utils/format.js'

const props = defineProps({
  camera: { type: Object, required: true },
  events: { type: Array, default: () => [] },
  pagination: {
    type: Object,
    default: () => ({ page: 1, perPage: 10, pages: 1, total: 0 }),
  },
  isLoading: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['open-snapshot', 'update:page', 'retry'])

const now = ref(Date.now())
let clockTimer

onMounted(() => {
  clockTimer = window.setInterval(() => {
    now.value = Date.now()
  }, 30000)
})

onBeforeUnmount(() => {
  if (clockTimer) {
    window.clearInterval(clockTimer)
  }
})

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

      <TrafficEventsTable
        :rows="events"
        :is-loading="isLoading"
        :error="error"
        @retry="emit('retry')"
        @open-snapshot="openSnapshot"
      />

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
  flex: 0 0 auto;
  flex-direction: column;
  gap: 10px;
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
    gap: 10px;
  }

  .camera-panel__header {
    padding-bottom: 10px;
  }

  .camera-panel__title {
    font-size: 18px;
  }

  .camera-panel__history {
    gap: 8px;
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
