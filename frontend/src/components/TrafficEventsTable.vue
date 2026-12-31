<script setup>
import AuthenticatedImage from './AuthenticatedImage.vue'
import { formatDateTime, formatDateTimeShort, formatValue } from '../utils/format.js'

defineProps({
  rows: { type: Array, default: () => [] },
  isLoading: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['retry', 'open-snapshot'])

function openSnapshot(row) {
  if (row.full_image_url || row.plate_image_url) {
    emit('open-snapshot', row)
  }
}
</script>

<template>
  <div class="traffic-table__wrapper">
    <table class="traffic-table">
      <thead>
        <tr>
          <th scope="col" class="traffic-table__col-plate">License plate</th>
          <th scope="col" class="traffic-table__col-snapshot">Snapshot</th>
          <th scope="col" class="traffic-table__col-vehicle">Vehicle type</th>
          <th scope="col" class="traffic-table__col-lane">Lane</th>
          <th scope="col" class="traffic-table__col-time">Date &amp; time</th>
        </tr>
      </thead>
      <tbody>
        <tr v-if="isLoading && !rows.length">
          <td class="traffic-table__empty" colspan="5">
            <i class="bi-arrow-repeat traffic-table__spin" aria-hidden="true" />
            Loading detection history...
          </td>
        </tr>
        <tr v-else-if="error && !rows.length">
          <td class="traffic-table__empty traffic-table__empty--error" colspan="5">
            <i class="bi-exclamation-triangle" aria-hidden="true" />
            {{ error }}
          </td>
        </tr>
        <tr v-else-if="!rows.length">
          <td class="traffic-table__empty" colspan="5">
            <i class="bi-inbox" aria-hidden="true" />
            No vehicle detections recorded yet.
          </td>
        </tr>
        <tr v-for="row in rows" v-else :key="row.id">
          <td class="traffic-table__plate">{{ formatValue(row.plate) }}</td>
          <td>
            <button
              v-if="row.plate_image_url || row.full_image_url"
              class="traffic-table__thumb"
              type="button"
              :aria-label="`Enlarge snapshot for ${formatValue(row.plate)}`"
              title="Click to enlarge"
              @click="openSnapshot(row)"
            >
              <AuthenticatedImage
                :src="row.plate_image_url || row.full_image_url"
                :alt="`Snapshot for ${formatValue(row.plate)}`"
                image-class="traffic-table__thumb-image"
              />
            </button>
            <span v-else class="traffic-table__muted">--</span>
          </td>
          <td>{{ formatValue(row.vehicle_type) }}</td>
          <td class="traffic-table__lane">
            <span
              v-if="row.lane_label"
              :title="row.lane_name && row.lane_name !== row.lane_label ? `Camera lane: ${row.lane_name}` : undefined"
            >
              {{ row.lane_label }}
            </span>
            <span v-else class="traffic-table__muted">--</span>
          </td>
          <td class="traffic-table__time">
            <time
              v-if="row.event_time"
              :datetime="row.event_time"
              :title="formatDateTime(row.event_time)"
            >
              {{ formatDateTimeShort(row.event_time) }}
            </time>
            <span v-else>--</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.traffic-table__wrapper {
  flex: 0 1 auto;
  width: 100%;
  min-height: 0;
  overflow: hidden;
  border: 1px solid var(--border);
  border-radius: 8px;
}

.traffic-table {
  width: 100%;
  border-collapse: collapse;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13.34px;
}

.traffic-table th {
  position: sticky;
  top: 0;
  z-index: 1;
  padding: 5.4px 4.6px;
  background-color: var(--surface-raised);
  border-bottom: 1px solid var(--border-strong);
  color: var(--text-muted);
  font-size: 12.1px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-align: left;
  text-transform: uppercase;
  white-space: nowrap;
}

.traffic-table td {
  padding: 4.5px 4.6px;
  border-bottom: 1px solid var(--border);
  line-height: 1.3;
  vertical-align: middle;
}

.traffic-table tbody tr:last-child td {
  border-bottom: 0;
}

.traffic-table tbody tr:hover td {
  background-color: var(--surface-hover-strong);
}

.traffic-table__col-plate { width: 20%; }
.traffic-table__col-snapshot { width: 19%; }
.traffic-table__col-vehicle { width: 16%; }
.traffic-table__col-lane { width: 15%; }
.traffic-table__col-time { width: 30%; }

.traffic-table__plate {
  color: var(--accent-text-hover);
  font-weight: 700;
  letter-spacing: 0.04em;
  overflow-wrap: anywhere;
}

.traffic-table__thumb {
  display: inline-flex;
  padding: 0;
  overflow: hidden;
  background: transparent;
  border: 1px solid var(--border-strong);
  border-radius: 5px;
  cursor: zoom-in;
}

.traffic-table__thumb:hover {
  border-color: var(--accent);
}

.traffic-table__thumb:focus-visible {
  outline: 2px solid var(--focus-ring);
  outline-offset: 2px;
}

.traffic-table__thumb :deep(.traffic-table__thumb-image) {
  display: block;
  width: 54px;
  height: 30px;
  object-fit: cover;
}

.traffic-table__thumb :deep(.authenticated-image__state) {
  width: 54px;
  height: 30px;
  min-width: 0;
  min-height: 0;
  gap: 0;
  padding: 0;
  overflow: hidden;
  font-size: 9px;
}

.traffic-table__thumb :deep(.authenticated-image__state span) {
  display: none;
}

.traffic-table__thumb :deep(.authenticated-image__state i) {
  font-size: 14px;
}

.traffic-table__time {
  color: var(--text-soft);
  font-size: 12.71px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.traffic-table__lane {
  color: var(--text-soft);
  font-size: 13.34px;
  white-space: nowrap;
}

.traffic-table__muted {
  color: var(--text-subtle);
}

.traffic-table__empty {
  padding: 26px 12px;
  color: var(--text-muted);
  font-size: 14.55px;
  text-align: center;
}

.traffic-table__empty i {
  margin-right: 7px;
  color: var(--accent-text);
}

.traffic-table__empty--error {
  color: var(--danger-text-soft);
}

.traffic-table__empty--error i {
  color: var(--danger-indicator);
}

.traffic-table__spin {
  display: inline-block;
  animation: traffic-table-spin 900ms linear infinite;
}

@keyframes traffic-table-spin {
  to { transform: rotate(360deg); }
}

@media (prefers-reduced-motion: reduce) {
  .traffic-table__spin {
    animation: none;
  }
}
</style>
