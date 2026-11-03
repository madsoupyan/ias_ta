<script setup>
import { computed } from 'vue'
import { setTheme, theme } from '../utils/theme.js'

defineProps({
  collapsed: { type: Boolean, default: false },
})

const currentTheme = computed(() => (theme.value === 'light' ? 'light' : 'dark'))
const currentLabel = computed(() => (currentTheme.value === 'light' ? 'Light mode' : 'Dark mode'))
const actionLabel = computed(() => `Switch theme (currently ${currentLabel.value.toLowerCase()})`)

function toggleTheme() {
  setTheme(currentTheme.value === 'light' ? 'dark' : 'light')
}
</script>

<template>
  <button
    class="theme-toggle"
    :class="{ 'theme-toggle--collapsed': collapsed }"
    type="button"
    :aria-label="actionLabel"
    :title="actionLabel"
    @click="toggleTheme"
  >
    <i
      class="theme-toggle__icon"
      :class="currentTheme === 'light' ? 'bi-sun' : 'bi-moon-stars'"
      aria-hidden="true"
    />
    <span v-if="!collapsed" class="theme-toggle__label">{{ currentLabel }}</span>
  </button>
</template>

<style scoped>
.theme-toggle {
  width: 100%;
  min-height: 44px;
  display: flex;
  flex-direction: row;
  justify-content: flex-start;
  align-items: center;
  gap: 10px;
  padding: 0 24px;
  border: 0;
  border-radius: 8px;
  box-sizing: border-box;
  background: transparent;
  color: var(--text);
  cursor: pointer;
  font: inherit;
  text-align: left;
}

.theme-toggle:hover {
  background-color: var(--surface-hover);
}

.theme-toggle:focus-visible {
  outline: 2px solid var(--focus-ring);
  outline-offset: 2px;
}

.theme-toggle--collapsed {
  justify-content: center;
  gap: 0;
  padding: 0;
}

.theme-toggle__icon {
  width: 20px;
  height: 20px;
  color: var(--text);
  font-size: 20px;
}

.theme-toggle__label {
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  white-space: nowrap;
}
</style>
