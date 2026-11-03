<script setup>
defineProps({
  icon: { type: String, required: true },
  label: { type: String, required: true },
  to: { type: String, default: null },
  action: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
  active: { type: Boolean, default: false },
  collapsed: { type: Boolean, default: false },
})

const emit = defineEmits(['click'])
</script>

<template>
  <button
    v-if="action"
    class="nav-item nav-item--button"
    :class="{ 'nav-item--collapsed': collapsed }"
    type="button"
    :aria-label="collapsed ? label : undefined"
    :title="collapsed ? label : undefined"
    :disabled="disabled"
    @click="emit('click')"
  >
    <i class="nav-item__icon" :class="icon" aria-hidden="true" />
    <span class="nav-item__label">{{ label }}</span>
  </button>
  <router-link
    v-else-if="to"
    class="nav-item"
    :class="{ 'nav-item--active': active, 'nav-item--collapsed': collapsed }"
    :to="to"
    :aria-label="collapsed ? label : undefined"
    :title="collapsed ? label : undefined"
  >
    <i class="nav-item__icon" :class="icon" aria-hidden="true" />
    <span class="nav-item__label">{{ label }}</span>
  </router-link>
  <div
    v-else
    class="nav-item"
    :class="{ 'nav-item--active': active, 'nav-item--collapsed': collapsed }"
    :aria-label="collapsed ? label : undefined"
    :title="collapsed ? label : undefined"
  >
    <i class="nav-item__icon" :class="icon" aria-hidden="true" />
    <span class="nav-item__label">{{ label }}</span>
  </div>
</template>

<style scoped>
.nav-item {
  width: 100%;
  min-height: 44px;
  display: flex;
  flex-direction: row;
  justify-content: flex-start;
  align-items: center;
  gap: 10px;
  padding: 0 24px;
  border-radius: 8px;
  box-sizing: border-box;
  color: var(--text);
  cursor: pointer;
  text-decoration: none;
}

.nav-item--button {
  background: transparent;
  border: 0;
  color: inherit;
  font: inherit;
  text-align: left;
}

.nav-item--button:disabled {
  cursor: wait;
  opacity: 0.65;
}

.nav-item:hover {
  background-color: var(--surface-hover);
}

.nav-item--active {
  border: 1px solid var(--accent);
}

.nav-item--collapsed {
  justify-content: center;
  gap: 0;
  padding: 0;
}

.nav-item__icon {
  font-size: 20px;
  width: 20px;
  height: 20px;
  color: var(--text);
}

.nav-item__label {
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  text-align: left;
  color: var(--text);
}

.nav-item--collapsed .nav-item__label {
  display: none;
}
</style>
