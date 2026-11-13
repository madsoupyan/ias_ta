<script setup>
import { computed, ref, watch } from 'vue'
import AuthenticatedImage from './AuthenticatedImage.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  imagePath: { type: String, default: '' },
  title: { type: String, default: 'Vehicle snapshot' },
  subtitle: { type: String, default: '' },
})

const emit = defineEmits(['close'])

// Zoom and Pan state
const scale = ref(1)
const translateX = ref(0)
const translateY = ref(0)
const isDragging = ref(false)
const startX = ref(0)
const startY = ref(0)

const imageTransformStyle = computed(() => ({
  transform: `scale(${scale.value}) translate(${translateX.value}px, ${translateY.value}px)`,
  cursor: scale.value > 1 ? (isDragging.value ? 'grabbing' : 'grab') : 'zoom-in',
}))

function handleWheel(e) {
  if (!props.imagePath) return
  e.preventDefault()

  const zoomFactor = 0.2
  let newScale = e.deltaY < 0 ? scale.value + zoomFactor : scale.value - zoomFactor
  newScale = Math.max(1, Math.min(newScale, 5)) // Zoom between 1x and 5x

  if (newScale === 1) {
    translateX.value = 0
    translateY.value = 0
  }

  scale.value = newScale
}

function startDrag(e) {
  if (scale.value <= 1) return
  isDragging.value = true
  startX.value = e.clientX - translateX.value
  startY.value = e.clientY - translateY.value
}

function onDrag(e) {
  if (!isDragging.value) return
  translateX.value = (e.clientX - startX.value)
  translateY.value = (e.clientY - startY.value)
}

function stopDrag() {
  isDragging.value = false
}

function resetZoom() {
  scale.value = 1
  translateX.value = 0
  translateY.value = 0
}

function close() {
  resetZoom()
  emit('close')
}

function handleKeydown(event) {
  if (event.key === 'Escape') {
    close()
  }
}

watch(() => props.open, (isOpen) => {
  if (typeof document === 'undefined') {
    return
  }

  if (isOpen) {
    resetZoom()
    document.addEventListener('keydown', handleKeydown)
    document.body.style.overflow = 'hidden'
  } else {
    document.removeEventListener('keydown', handleKeydown)
    document.body.style.overflow = ''
  }
}, { immediate: true })

onBeforeUnmount(() => {
  if (typeof document !== 'undefined') {
    document.removeEventListener('keydown', handleKeydown)
    document.body.style.overflow = ''
  }
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="snapshot-modal"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
      @click.self="close"
    >
      <section class="snapshot-modal__panel">
        <header class="snapshot-modal__header">
          <div class="snapshot-modal__heading">
            <p class="snapshot-modal__eyebrow">Vehicle snapshot</p>
            <h2 class="snapshot-modal__title">{{ title }}</h2>
            <p v-if="subtitle" class="snapshot-modal__subtitle">{{ subtitle }}</p>
          </div>
          <button
            class="snapshot-modal__close"
            type="button"
            aria-label="Close snapshot"
            title="Close (Esc)"
            @click="close"
          >
            <i class="bi-x-lg" aria-hidden="true" />
          </button>
        </header>

        <div
          class="snapshot-modal__body"
          @wheel="handleWheel"
          @mousedown="startDrag"
          @mousemove="onDrag"
          @mouseup="stopDrag"
          @mouseleave="stopDrag"
        >
          <div v-if="imagePath" class="snapshot-modal__image-container" :style="imageTransformStyle">
            <AuthenticatedImage
              :src="imagePath"
              :alt="title"
              image-class="snapshot-modal__image"
              loading="eager"
            />
          </div>
          <div v-else class="snapshot-modal__empty">
            <i class="bi-image-alt" aria-hidden="true" />
            <span>No image available for this vehicle.</span>
          </div>

          <!-- Reset Zoom Button (appears when zoomed in) -->
          <button
            v-if="imagePath && scale > 1"
            type="button"
            class="snapshot-modal__reset"
            title="Reset zoom"
            @click="resetZoom"
          >
            <i class="bi-arrow-counterclockwise" aria-hidden="true" />
            Reset Zoom ({{ Math.round(scale * 100) }}%)
          </button>
        </div>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.snapshot-modal {
  position: fixed;
  inset: 0;
  z-index: 1200;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  box-sizing: border-box;
  background-color: var(--overlay);
  backdrop-filter: blur(3px);
}

.snapshot-modal__panel {
  width: min(100%, 1100px);
  max-height: calc(100vh - 48px);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: linear-gradient(145deg, var(--surface-overlay), var(--surface-overlay-alt));
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: 0 24px 60px var(--shadow-strong);
}

.snapshot-modal__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 20px;
  border-bottom: 1px solid var(--border);
}

.snapshot-modal__heading {
  min-width: 0;
}

.snapshot-modal__eyebrow {
  margin: 0 0 5px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.11em;
  text-transform: uppercase;
}

.snapshot-modal__title {
  margin: 0;
  overflow: hidden;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 22px;
  line-height: 1.15;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.snapshot-modal__subtitle {
  margin: 6px 0 0;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
}

.snapshot-modal__close {
  width: 36px;
  height: 36px;
  flex: 0 0 36px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  color: var(--text);
  cursor: pointer;
  font-size: 15px;
}

.snapshot-modal__close:hover {
  background-color: var(--surface-hover);
  border-color: var(--danger-border);
  color: var(--danger-text);
}

.snapshot-modal__body {
  position: relative;
  min-height: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 18px;
  box-sizing: border-box;
  background-color: var(--surface-raised);
  overflow: hidden;
  user-select: none;
}

.snapshot-modal__image-container {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.05s ease-out;
}

.snapshot-modal__body :deep(.snapshot-modal__image) {
  display: block;
  max-width: 100%;
  max-height: calc(100vh - 220px);
  border: 1px solid var(--border);
  border-radius: 8px;
  object-fit: contain;
  pointer-events: none;
}

.snapshot-modal__reset {
  position: absolute;
  right: 24px;
  bottom: 24px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  background-color: var(--accent-bg);
  border: 1px solid var(--accent);
  border-radius: 6px;
  color: var(--accent-text-hover);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  z-index: 10;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
}

.snapshot-modal__reset:hover {
  background-color: var(--accent);
}

.snapshot-modal__empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 70px 20px;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
}

.snapshot-modal__empty i {
  color: var(--accent-text);
  font-size: 26px;
}
</style>
