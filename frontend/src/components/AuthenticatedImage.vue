<template>
  <img
    v-if="imageUrl"
    :class="imageClass"
    :src="imageUrl"
    :alt="alt || 'Snapshot'"
    :loading="loading"
    @error="handleImageError"
  />
  <span
    v-else
    class="authenticated-image__state"
    role="status"
    :aria-label="alt || 'Snapshot'"
  >
    <i v-if="loadError" class="bi-image-alt" aria-hidden="true" />
    <i v-else class="bi-arrow-repeat authenticated-image__spin" aria-hidden="true" />
    <span>{{ loadError ? 'Image unavailable' : 'Loading image' }}</span>
  </span>
</template>

<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import { loadImage } from '../utils/imageCache.js'

const props = defineProps({
  src: { type: String, default: '' },
  alt: { type: String, default: '' },
  imageClass: { type: String, default: '' },
  loading: { type: String, default: 'lazy' },
})

const imageUrl = ref('')
const loadError = ref(false)

function handleImageError() {
  // Corrupt/undecodable snapshot: fall back to the unavailable state instead
  // of leaving a broken <img> in the layout.
  loadError.value = true
  imageUrl.value = ''
}

watch(() => props.src, (source) => {
  loadError.value = false
  imageUrl.value = ''

  if (!source) {
    return
  }

  loadImage(source)
    .then((url) => {
      imageUrl.value = url
    })
    .catch(() => {
      loadError.value = true
    })
}, { immediate: true })

onBeforeUnmount(() => {
  // Object URLs are owned by the shared image cache; nothing to revoke here.
})
</script>

<style scoped>
.authenticated-image__state {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  height: 100%;
  min-width: 72px;
  min-height: 40px;
  padding: 8px;
  box-sizing: border-box;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  text-align: center;
}

.authenticated-image__spin {
  animation: authenticated-image-spin 900ms linear infinite;
}

@keyframes authenticated-image-spin {
  to { transform: rotate(360deg); }
}

@media (prefers-reduced-motion: reduce) {
  .authenticated-image__spin {
    animation: none;
  }
}
</style>
