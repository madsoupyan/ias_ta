<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { formatDateTime } from '../utils/format.js'

const props = defineProps({
  summary: { type: Object, default: null },
  error: { type: String, default: '' },
})

const router = useRouter()

const unresolvedCount = computed(() => props.summary?.unresolved_count || 0)
const alarm = computed(() => unresolvedCount.value > 0)
const latest = computed(() => props.summary?.latest || null)

const latestLabel = computed(() => {
  if (!latest.value) {
    return ''
  }

  const parts = [latest.value.plate, latest.value.violation_type || latest.value.event_type]
  return parts.filter(Boolean).join(' · ') || 'Road violation'
})

// The audible alarm is global (see utils/alertAlarm.js); this card only
// renders the summary and blinks while alerts are unresolved.

function openHistory() {
  router.push('/alerts')
}
</script>

<template>
  <section
    class="alert-card"
    :class="{ 'alert-card--alarm': alarm }"
    aria-label="Road violation alerts"
  >
    <header class="alert-card__header">
      <p class="alert-card__eyebrow">Monitoring</p>
      <h2 class="alert-card__title">Road Violation Alert</h2>
    </header>

    <div class="alert-card__body">
      <i class="bi-exclamation-triangle-fill alert-card__icon" aria-hidden="true" />
      <strong class="alert-card__status">
        {{ alarm ? `${unresolvedCount} unresolved alert${unresolvedCount === 1 ? '' : 's'}` : 'No active alerts' }}
      </strong>
      <span v-if="alarm && latest" class="alert-card__latest">{{ latestLabel }}</span>
      <span v-else-if="alarm" class="alert-card__latest">Awaiting alert details</span>
      <span v-else class="alert-card__latest">All road violations resolved</span>
      <time v-if="alarm && latest" class="alert-card__time">{{ formatDateTime(latest.received_at) }}</time>
    </div>

    <p v-if="error" class="alert-card__error" role="alert">
      <i class="bi-exclamation-triangle" aria-hidden="true" />
      {{ error }}
    </p>

    <button class="alert-card__button" type="button" @click="openHistory">
      <i class="bi-bell" aria-hidden="true" />
      View Alert History
    </button>
  </section>
</template>

<style scoped>
.alert-card {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  min-height: 0;
  padding: 16px;
  box-sizing: border-box;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.alert-card__header {
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
}

.alert-card__eyebrow {
  margin: 0 0 5px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.11em;
  text-transform: uppercase;
}

.alert-card__title {
  margin: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 18px;
  line-height: 1.15;
}

.alert-card__body {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 9px;
  min-height: 0;
  text-align: center;
}

.alert-card__icon {
  color: var(--text-subtle);
  font-size: 40px;
  line-height: 1;
}

.alert-card__status {
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.25;
}

.alert-card__latest {
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.alert-card__time {
  color: var(--text-subtle);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
}

.alert-card__error {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 0;
  color: var(--danger-text-soft);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11.5px;
}

.alert-card__button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 38px;
  padding: 0 14px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  color: var(--text);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12.5px;
  font-weight: 700;
}

.alert-card__button:hover {
  background-color: var(--surface-hover);
  border-color: var(--accent);
}

.alert-card__button:focus-visible {
  outline: 2px solid var(--focus-ring);
  outline-offset: 2px;
}

/* Alarm state: the card blinks until every alert is resolved. */
.alert-card--alarm {
  border-color: var(--danger-border-indicator);
  animation: alert-card-blink 1.2s ease-in-out infinite;
}

.alert-card--alarm .alert-card__icon {
  color: var(--danger-indicator);
}

.alert-card--alarm .alert-card__status {
  color: var(--danger-text-strong);
}

@keyframes alert-card-blink {
  0%,
  100% {
    border-color: var(--danger-border-indicator);
    background-color: var(--surface);
  }

  50% {
    border-color: var(--danger-indicator);
    background-color: var(--danger-bg-subtle);
  }
}

@media (prefers-reduced-motion: reduce) {
  .alert-card--alarm {
    animation: none;
  }
}
</style>
