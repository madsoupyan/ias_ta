<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import NavItem from './NavItem.vue'
import ThemeToggle from './ThemeToggle.vue'
import { authState, logout } from '../utils/authStore.js'
import { clearImageCache } from '../utils/imageCache.js'

defineProps({
  collapsed: { type: Boolean, default: false },
})

const emit = defineEmits(['toggle-collapse'])

const route = useRoute()
const isLoggingOut = ref(false)

const navItems = [
  { icon: 'bi-bar-chart-line', label: 'Traffic Dashboard', to: '/', roles: ['admin', 'viewer'] },
  { icon: 'bi-exclamation-triangle', label: 'Alert History', to: '/alerts', roles: ['admin', 'viewer'] },
  { icon: 'bi-people', label: 'Users', to: '/users', roles: ['admin'] },
]

const visibleNavItems = computed(() => navItems.filter((item) => (
  !item.roles || item.roles.includes(authState.user?.role)
)))

async function handleLogout() {
  if (isLoggingOut.value) {
    return
  }

  isLoggingOut.value = true

  try {
    clearImageCache()
    await logout()
  } finally {
    isLoggingOut.value = false
  }
}
</script>

<template>
  <div class="sidebar" :class="{ 'sidebar--collapsed': collapsed }">
    <slot />
    <div class="sidebar-spacer"></div>
    <NavItem
      v-for="item in visibleNavItems"
      :key="item.to"
      :icon="item.icon"
      :label="item.label"
      :to="item.to"
      :active="route.path === item.to"
      :collapsed="collapsed"
    />
    <div class="sidebar-spacer-2"></div>
    <div class="sidebar-spacer">
      <button
        class="sidebar-toggle"
        type="button"
        :aria-expanded="!collapsed"
        :aria-label="collapsed ? 'Expand sidebar' : 'Collapse sidebar'"
        :title="collapsed ? 'Expand sidebar' : 'Collapse sidebar'"
        @click="emit('toggle-collapse')"
      >
        <i
          class="sidebar-toggle__icon"
          :class="collapsed ? 'bi-chevron-right' : 'bi-chevron-left'"
          aria-hidden="true"
        />
        <span v-if="!collapsed" class="sidebar-toggle__label">Collapse</span>
      </button>
    </div>
    <ThemeToggle :collapsed="collapsed" />
    <NavItem
      icon="bi-box-arrow-right"
      label="Logout"
      :collapsed="collapsed"
      :action="true"
      :disabled="isLoggingOut"
      @click="handleLogout"
    />
  </div>
</template>

<style scoped>
.sidebar {
  width: 100%;
  height: 100%;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  align-items: flex-start;
  gap: 8px;
  padding: 16px 8px;
  box-sizing: border-box;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 0 10px 10px 0;
  overflow: hidden;
}

.sidebar-spacer {
  min-height: 44px;
  width: 100%;
  box-sizing: border-box;
}

.sidebar-toggle {
  width: 100%;
  min-height: 44px;
  display: flex;
  justify-content: flex-start;
  align-items: center;
  gap: 10px;
  padding: 0 24px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--text);
  cursor: pointer;
}

.sidebar--collapsed .sidebar-toggle {
  justify-content: center;
  gap: 0;
  padding: 0;
}

.sidebar-toggle:hover {
  background-color: var(--surface-hover);
}

.sidebar-toggle:focus-visible {
  outline: 2px solid var(--focus-ring);
  outline-offset: 2px;
}

.sidebar-toggle__icon {
  font-size: 18px;
  line-height: 1;
}

.sidebar-toggle__label {
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  color: var(--text);
  white-space: nowrap;
}

.sidebar-spacer-2 {
  flex: 1;
  width: 100%;
}
</style>
