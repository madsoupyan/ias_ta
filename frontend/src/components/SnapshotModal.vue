<script setup>
import { onBeforeUnmount, watch } from 'vue'
import AuthenticatedImage from './AuthenticatedImage.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  imagePath: { type: String, default: '' },
  title: { type: String, default: 'Vehicle snapshot' },
  subtitle: { type: String, default: '' },
})

const emit = defineEmits(['close'])

function close() {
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

        <div class="snapshot-modal__body">
          <AuthenticatedImage
            v-if="imagePath"
            :src="imagePath"
            :alt="title"
            image-class="snapshot-modal__image"
            loading="eager"
          />
          <div v-else class="snapshot-modal__empty">
            <i class="bi-image-alt" aria-hidden="true" />
            <span>No image available for this vehicle.</span>
          </div>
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
  min-height: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 18px;
  box-sizing: border-box;
  background-color: var(--surface-raised);
}

.snapshot-modal__body :deep(.snapshot-modal__image) {
  display: block;
  max-width: 100%;
  max-height: calc(100vh - 220px);
  border: 1px solid var(--border);
  border-radius: 8px;
  object-fit: contain;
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
