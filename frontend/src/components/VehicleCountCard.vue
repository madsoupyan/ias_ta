<script setup>
import { computed } from 'vue'
import { laneColor } from '../utils/countColors.js'

const props = defineProps({
  counts: { type: Object, default: null },
  isLoading: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const lanes = computed(() => props.counts?.lanes || [])
const total = computed(() => props.counts?.total ?? 0)
const periodLabel = computed(() => props.counts?.period?.label || 'Today')
const hasLanes = computed(() => lanes.value.length > 0)
</script>

<template>
  <section class="count-card" aria-label="Current lane vehicle counts">
    <header class="count-card__header">
      <div>
        <p class="count-card__eyebrow">Lane counting</p>
        <h2 class="count-card__title">Vehicle Count</h2>
      </div>
      <span class="count-card__period">{{ periodLabel }}</span>
    </header>

    <div v-if="error" class="count-card__error" role="alert">
      <i class="bi-exclamation-triangle" aria-hidden="true" />
      {{ error }}
    </div>

    <div v-else-if="!hasLanes" class="count-card__empty">
      <i class="bi-diagram-3" aria-hidden="true" />
      <strong>No counting lanes configured</strong>
      <span>Set CAMERA_x_LANES in the environment to map the cameras' counting regions to lanes.</span>
    </div>

    <div v-else class="count-card__body">
      <div class="count-card__rows">
        <div v-for="lane in lanes" :key="lane.lane" class="count-card__row">
          <span class="count-card__lane">
            <span class="count-card__dot" :style="{ backgroundColor: laneColor(lane.lane) }" aria-hidden="true" />
            {{ lane.name }}
          </span>
          <span class="count-card__value">{{ lane.count }}</span>
        </div>
      </div>

      <div class="count-card__total">
        <span>Total</span>
        <span class="count-card__total-value">{{ total }}</span>
      </div>

      <p v-if="!isLoading && total === 0" class="count-card__hint">
        <i class="bi-hourglass-split" aria-hidden="true" />
        Waiting for the first counting report from the cameras.
      </p>
    </div>
  </section>
</template>

<style scoped>
.count-card {
  display: flex;
  flex-direction: column;
  gap: 10.8px;
  min-width: 0;
  min-height: 0;
  padding: 16px;
  box-sizing: border-box;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.count-card__header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 10.8px;
  border-bottom: 1px solid var(--border);
}

.count-card__eyebrow {
  margin: 0 0 5px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.11em;
  text-transform: uppercase;
}

.count-card__title {
  margin: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 20px;
  line-height: 1.1;
}

.count-card__period {
  padding: 4px 10px;
  background-color: var(--chip-neutral-bg);
  border-radius: 999px;
  color: var(--text-soft);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  white-space: nowrap;
}

.count-card__body {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-height: 0;
}

.count-card__rows {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  justify-content: space-evenly;
  min-height: 0;
}

.count-card__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  /* The value rides the card's right edge so the gap grows to whatever the
     card width allows (35px minimum when space is tight). */
  gap: 35px;
  padding: 6.3px 2px;
  border-bottom: 1px solid var(--border);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
}

.count-card__row:last-child {
  border-bottom: 0;
}

.count-card__lane {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  color: var(--text);
}

.count-card__dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex: 0 0 9px;
}

.count-card__value {
  color: var(--text);
  font-size: 14px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.count-card__total {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 4px;
  padding: 8px 12px;
  background-color: var(--accent-bg-faint);
  border: 1px solid var(--accent-border);
  border-radius: 8px;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  font-weight: 700;
}

.count-card__total-value {
  font-size: 18px;
  line-height: 1;
  font-variant-numeric: tabular-nums;
}

.count-card__hint {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 10px 0 0;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
}

.count-card__hint i {
  color: var(--accent-text);
}

.count-card__empty,
.count-card__error {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  text-align: center;
}

.count-card__empty i {
  color: var(--accent-text);
  font-size: 24px;
}

.count-card__empty strong {
  color: var(--text);
  font-size: 13px;
}

.count-card__empty span {
  max-width: 260px;
  line-height: 1.45;
}

.count-card__error {
  color: var(--danger-text-soft);
  flex-direction: row;
  gap: 8px;
}

.count-card__error i {
  color: var(--danger-indicator);
}
</style>
