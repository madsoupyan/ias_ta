<script setup>
import iasLogo from '../assets/ias_logo.svg'

defineProps({
  collapsed: { type: Boolean, default: false },
})
</script>

<template>
  <div class="sidebar-header" :class="{ 'sidebar-header--collapsed': collapsed }">
    <img class="sidebar-header__logo" :src="iasLogo" alt="IAS logo" />
    <span v-if="!collapsed" class="sidebar-header__title">Integrated Automation System</span>
  </div>
</template>

<style scoped>
.sidebar-header {
  width: 100%;
  height: 62px;
  display: flex;
  flex-direction: row;
  justify-content: center;
  align-items: center;
  padding: 0 24px;
  gap: 10px;
  box-sizing: border-box;
}

.sidebar-header--collapsed {
  gap: 0;
  padding: 0;
}

.sidebar-header__logo {
  height: 100%;
  width: auto;
}

.sidebar-header--collapsed .sidebar-header__logo {
  width: 44px;
  height: 44px;
}

.sidebar-header__title {
  font-family: 'Space Grotesk', sans-serif;
  font-weight: 700;
  font-size: 0.9rem;
  line-height: 1;
  color: inherit;
}
</style>
