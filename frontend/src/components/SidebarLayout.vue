<script setup>
defineProps({
  collapsed: { type: Boolean, default: false },
})
</script>

<template>
  <aside class="sidebar-layout" :class="{ 'sidebar-layout--collapsed': collapsed }">
    <slot />
  </aside>
</template>

<style scoped>
.sidebar-layout {
  width: 250px;
  flex: 0 0 250px;
  min-width: 0;
  display: flex;
  flex-direction: row;
  justify-content: flex-start;
  align-items: stretch;
  gap: 0;
  padding: 0;
  margin: 0;
  transition: width 200ms ease, flex-basis 200ms ease;
}

.sidebar-layout--collapsed {
  width: 72px;
  flex-basis: 72px;
}

@media (prefers-reduced-motion: reduce) {
  .sidebar-layout {
    transition: none;
  }
}
</style>
