<script setup>
import { computed, ref } from 'vue'
import AuthenticatedImage from './AuthenticatedImage.vue'
import { formatValue } from '../utils/format.js'

const props = defineProps({
  event: { type: Object, default: null },
  isLoading: { type: Boolean, default: false },
})

const emit = defineEmits(['open'])

const hasImage = computed(() => Boolean(props.event?.full_image_url))

// Zoom and Pan state
const scale = ref(1)
const translateX = ref(0)
const translateY = ref(0)
const isDragging = ref(false)
const hasMoved = ref(false)
const startX = ref(0)
const startY = ref(0)

const imageTransformStyle = computed(() => ({
  transform: `scale(${scale.value}) translate(${translateX.value}px, ${translateY.value}px)`,
  cursor: scale.value > 1 ? (isDragging.value ? 'grabbing' : 'grab') : 'zoom-in',
}))

function handleWheel(e) {
  if (!hasImage.value) return
  e.preventDefault()

  const zoomFactor = 0.15
  let newScale = e.deltaY < 0 ? scale.value + zoomFactor : scale.value - zoomFactor
  newScale = Math.max(1, Math.min(newScale, 5))

  if (newScale === 1) {
    translateX.value = 0
    translateY.value = 0
  }

  scale.value = newScale
}

function startDrag(e) {
  if (scale.value <= 1) return
  isDragging.value = true
  hasMoved.value = false
  startX.value = e.clientX - translateX.value
  startY.value = e.clientY - translateY.value
}

function onDrag(e) {
  if (!isDragging.value) return
  hasMoved.value = true
  translateX.value = e.clientX - startX.value
  translateY.value = e.clientY - startY.value
}

function stopDrag() {
  isDragging.value = false
}

function resetZoom(e) {
  e.stopPropagation()
  scale.value = 1
  translateX.value = 0
  translateY.value = 0
}

function openSnapshot() {
  // Only open modal if we didn't drag around and are at 1x zoom
  if (props.event && scale.value === 1 && !hasMoved.value) {
    emit('open', props.event)
  }
  hasMoved.value = false
}
</script>

<template>
  <div class="snapshot-card">
    <div
      class="snapshot-card__frame"
      :class="{ 'snapshot-card__frame--clickable': hasImage }"
      @click="openSnapshot"
      @wheel="handleWheel"
      @mousedown="startDrag"
      @mousemove="onDrag"
      @mouseup="stopDrag"
      @mouseleave="stopDrag"
    >
      <div v-if="hasImage" class="snapshot-card__image-container" :style="imageTransformStyle">
        <AuthenticatedImage
          :src="event.full_image_url"
          :alt="`Latest vehicle snapshot ${formatValue(event.plate)}`"
          image-class="snapshot-card__image"
          loading="eager"
        />
      </div>

      <div v-else class="snapshot-card__empty">
        <i :class="isLoading ? 'bi-arrow-repeat snapshot-card__spin' : 'bi-camera'" aria-hidden="true" />
        <strong>{{ isLoading ? 'Loading snapshot' : 'No snapshot yet' }}</strong>
        <span>
          {{ isLoading ? 'Waiting for vehicle data' : 'The latest vehicle image will appear here.' }}
        </span>
      </div>

      <!-- Reset Zoom Button -->
      <button
        v-if="hasImage && scale > 1"
        type="button"
        class="snapshot-card__reset"
        title="Reset zoom"
        @click="resetZoom"
      >
        <i class="bi-arrow-counterclockwise" aria-hidden="true" />
        Reset ({{ Math.round(scale * 100) }}%)
      </button>

      <span v-if="hasImage && scale === 1" class="snapshot-card__zoom">
        <i class="bi-arrows-fullscreen" aria-hidden="true" />
        Scroll to zoom / Click to enlarge
      </span>
    </div>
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
  user-select: none;
}

.snapshot-card__frame--clickable {
  cursor: zoom-in;
}

.snapshot-card__frame--clickable:hover {
  border-color: var(--accent);
}

.snapshot-card__image-container {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.05s ease-out;
}

.snapshot-card__frame :deep(.snapshot-card__image) {
  width: 100%;
  height: 100%;
  object-fit: contain;
  background-color: #101012;
  pointer-events: none;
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
  pointer-events: none;
}

.snapshot-card__reset {
  position: absolute;
  right: 10px;
  bottom: 10px;
/************************************************************/
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  background-color: var(--accent-bg);
  border: 1px solid var(--accent);
  border-radius: 6px;
  color: var(--accent-text-hover);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  z-index: 5;
}

.snapshot-card__reset:hover {
  background-color: var(--accent);
}

.snapshot-card__frame--clickable:hover .snapshot-card__zoom,
.snapshot-card__frame--clickable:focus-visible .snapshot-card__zoom {
  opacity: 1;
}

@keyframes snapshot-card-spin {
  to { transform: rotate(360deg); }
}

@media (min-width: 1201px) {
  .snapshot-card {
    gap: 0;
  }

  .snapshot-card__frame {
    min-height: 72px;
  }

  .snapshot-card__zoom,
  .snapshot-card__reset {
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
