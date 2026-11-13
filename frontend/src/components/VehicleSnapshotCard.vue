<script setup>
import { computed } from 'vue'
import AuthenticatedImage from './AuthenticatedImage.vue'
import { formatValue } from '../utils/format.js'

const props = defineProps({
  event: { type: Object, default: null },
  isLoading: { type: Boolean, default: false },
})

const emit = defineEmits(['open'])

const hasImage = computed(() => Boolean(props.event?.full_image_url))

function openSnapshot() {
  if (props.event) {
    emit('open', props.event)
  }
}
</script>

<template>
  <div class="snapshot-card">
    <button
      class="snapshot-card__frame"
      :class="{ 'snapshot-card__frame--clickable': hasImage }"
      type="button"
      :disabled="!event"
      :aria-label="hasImage ? 'Enlarge latest vehicle snapshot' : 'No snapshot available'"
      @click="openSnapshotModal"
    >
      <AuthenticatedImage
        v-if="hasImage"
        :src="event.full_image_url"
        :alt="`Latest vehicle snapshot ${formatValue(event.plate)}`"
        image-class="snapshot-card__image"
        loading="eager"
      />
      <div v-else class="snapshot-card__empty">
        <i :class="isLoading ? 'bi-arrow-repeat snapshot-card__spin' : 'bi-camera'" aria-hidden="true" />
        <strong>{{ isLoading ? 'Loading snapshot' : 'No snapshot yet' }}</strong>
        <span>
          {{ isLoading ? 'Waiting for vehicle data' : 'The latest vehicle image will appear here.' }}
        </span>
      </div>

      <span v-if="hasImage" class="snapshot-card__zoom">
        <i class="bi-arrows-fullscreen" aria-hidden="true" />
        Enlarge
      </span>
    </button>
  </div>
</template>

<style scoped>
.snapshot-card {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
}

.snapshot-card__frame {
  position: relative;
  flex: 1 1 auto;
  width: 100%;
  min-height: 140px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  overflow: hidden;
  background-color: var(--surface-raised);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--text);
  cursor: default;
}

.snapshot-card__frame--clickable {
  cursor: zoom-in;
}

.snapshot-card__frame--clickable:hover {
  border-color: var(--accent);
}

.snapshot-card__frame--clickable:focus-visible {
  outline: 2px solid var(--focus-ring);
  outline-offset: 2px;
}

.snapshot-card__frame :deep(.snapshot-card__image) {
  width: 100%;
  height: 100%;
  object-fit: contain;
  background-color: #101012;
}

.snapshot-card__empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 7px;
  padding: 20px;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  text-align: center;
}

.snapshot-card__empty i {
  color: var(--accent-text);
  font-size: 28px;
}

.snapshot-card__empty strong {
  color: var(--text);
  font-size: 13px;
}

.snapshot-card__empty span {
  max-width: 260px;
  font-size: 11px;
  line-height: 1.45;
}

.snapshot-card__spin {
  animation: snapshot-card-spin 900ms linear infinite;
}

.snapshot-card__zoom {
  position: absolute;
  right: 10px;
  bottom: 10px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 9px;
  background-color: var(--surface-overlay);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  opacity: 0;
  transition: opacity 140ms ease;
}

.snapshot-card__frame--clickable:hover .snapshot-card__zoom,
.snapshot-card__frame--clickable:focus-visible .snapshot-card__zoom {
  opacity: 1;
}

@keyframes snapshot-card-spin {
  to { transform: rotate(360deg); }
}

/* Fixed one-screen layout: the frame is the only child left, so it takes all
   the space freed by the removed meta block. */
@media (min-width: 1201px) {
  .snapshot-card {
    gap: 0;
  }

  .snapshot-card__frame {
    min-height: 72px;
  }

  .snapshot-card__empty {
    gap: 5px;
    padding: 12px;
  }

  .snapshot-card__empty i {
    font-size: 22px;
  }

  .snapshot-card__zoom {
    right: 8px;
    bottom: 8px;
    padding: 4px 8px;
    font-size: 10px;
  }
}

@media (max-width: 1200px) {
  .snapshot-card {
    flex: 0 0 auto;
  }

  .snapshot-card__frame {
    flex: 0 0 auto;
    aspect-ratio: 16 / 9;
    min-height: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .snapshot-card__spin {
    animation: none;
  }
}
</style>
