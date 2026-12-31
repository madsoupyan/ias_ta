<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import SidebarLayout from './components/SidebarLayout.vue'
import Sidebar from './components/Sidebar.vue'
import SidebarHeader from './components/SidebarHeader.vue'
import ContentLayout from './components/ContentLayout.vue'
import { isAuthenticated } from './utils/authStore.js'
import { startAlertAlarmPolling, stopAlertAlarmPolling } from './utils/alertAlarm.js'

const route = useRoute()
const isAuthLayout = computed(() => route.meta.layout === 'auth')

// The road-violation alarm (polling + sound) runs on every page except the
// login screen.
const alarmShouldRun = computed(() => !isAuthLayout.value && isAuthenticated.value)

watch(
  alarmShouldRun,
  (active) => {
    if (active) {
      startAlertAlarmPolling()
    } else {
      stopAlertAlarmPolling()
    }
  },
  { immediate: true },
)

const mobileMediaQuery = '(max-width: 767px)'
const sidebarCollapsed = ref(
  typeof window !== 'undefined' && window.matchMedia(mobileMediaQuery).matches,
)

let sidebarMediaQuery

function syncSidebarToViewport(event) {
  sidebarCollapsed.value = event.matches
}

function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
}

onMounted(() => {
  sidebarMediaQuery = window.matchMedia(mobileMediaQuery)
  sidebarMediaQuery.addEventListener('change', syncSidebarToViewport)
})

onBeforeUnmount(() => {
  sidebarMediaQuery?.removeEventListener('change', syncSidebarToViewport)
})
</script>

<template>
  <div class="base-screen" :class="{ 'base-screen--auth': isAuthLayout }">
    <router-view v-if="isAuthLayout" />
    <template v-else>
      <SidebarLayout :collapsed="sidebarCollapsed">
        <Sidebar :collapsed="sidebarCollapsed" @toggle-collapse="toggleSidebar">
          <SidebarHeader :collapsed="sidebarCollapsed" />
        </Sidebar>
      </SidebarLayout>
      <ContentLayout />
    </template>
  </div>
</template>

<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;700&display=swap');
@import url('https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css');

:root {
  color-scheme: dark;

  --app-bg: #0e0e10;
  --app-bg-dot: rgba(255, 255, 255, 0.10);
  --app-bg-grid: rgba(255, 255, 255, 0.025);

  --surface: #2a2a2c;
  --surface-raised: #1d1d1f;
  --surface-sunken: #242426;
  --surface-hover: #3a3a3c;
  --surface-hover-strong: #303033;
  --surface-overlay: rgba(42, 42, 44, 0.98);
  --surface-overlay-alt: rgba(27, 27, 29, 0.98);
  --surface-veil: rgba(14, 14, 16, 0.78);
  --surface-translucent: rgba(58, 58, 60, 0.35);

  --text: #ffffff;
  --text-muted: #a3a3a6;
  --text-subtle: #77777a;
  --text-soft: #d8d8da;
  --text-dim: #696969;
  --text-on-accent: #ffffff;

  --border: #3a3a3c;
  --border-strong: #4a4a4d;
  --border-hover: #626266;

  --accent: #48897b;
  --accent-hover: #3c766a;
  --accent-text: #86c9ba;
  --accent-text-hover: #b3e2d7;
  --focus-ring: #74b5a6;
  --accent-bg: rgba(72, 137, 123, 0.2);
  --accent-bg-soft: rgba(72, 137, 123, 0.16);
  --accent-bg-faint: rgba(72, 137, 123, 0.15);
  --accent-glow: rgba(72, 137, 123, 0.22);
  --accent-glow-soft: rgba(116, 181, 166, 0.18);
  --accent-border: rgba(116, 181, 166, 0.55);

  --positive: #7ed6c4;
  --positive-bg: rgba(126, 214, 196, 0.16);
  --positive-bg-soft: rgba(126, 214, 196, 0.12);
  --positive-bg-faint: rgba(126, 214, 196, 0.1);
  --positive-border: rgba(126, 214, 196, 0.5);
  --positive-glow: rgba(126, 214, 196, 0.12);

  --warning: #e4b56f;
  --warning-bg: rgba(228, 181, 111, 0.16);
  --warning-bg-soft: rgba(228, 181, 111, 0.14);
  --warning-border: rgba(255, 212, 94, 0.68);

  --danger: #d37575;
  --danger-text: #f0baba;
  --danger-text-soft: #e7aaaa;
  --danger-text-strong: #f0aaaa;
  --danger-deep: #a65353;
  --danger-deep-hover: #8f4545;
  --danger-indicator: #e47676;
  --danger-bg: rgba(181, 82, 82, 0.14);
  --danger-bg-strong: rgba(174, 69, 69, 0.16);
  --danger-bg-hover: rgba(211, 117, 117, 0.18);
  --danger-bg-chip: rgba(174, 69, 69, 0.2);
  --danger-bg-subtle: rgba(174, 69, 69, 0.15);
  --danger-bg-indicator: rgba(228, 118, 118, 0.16);
  --danger-bg-indicator-soft: rgba(228, 118, 118, 0.14);
  --danger-border: rgba(211, 117, 117, 0.4);
  --danger-border-strong: rgba(218, 112, 112, 0.55);
  --danger-border-indicator: rgba(228, 118, 118, 0.45);
  --danger-border-subtle: rgba(174, 69, 69, 0.15);

  --info: #6ea8fe;
  --info-hover: #9ec5fe;
  --info-bg: rgba(148, 185, 232, 0.14);
  --info-indicator: #94b9e8;

  --chip-neutral-bg: rgba(163, 163, 166, 0.16);

  --overlay: rgba(0, 0, 0, 0.72);
  --overlay-soft: rgba(0, 0, 0, 0.45);
  --shadow: rgba(0, 0, 0, 0.35);
  --shadow-medium: rgba(0, 0, 0, 0.42);
  --shadow-strong: rgba(0, 0, 0, 0.45);
}

:root[data-theme='light'] {
  color-scheme: light;

  --app-bg: #f4f4f2;
  --app-bg-dot: rgba(14, 14, 16, 0.08);
  --app-bg-grid: rgba(14, 14, 16, 0.035);

  --surface: #ffffff;
  --surface-raised: #f8f8f6;
  --surface-sunken: #eeeeec;
  --surface-hover: #e7e7e4;
  --surface-hover-strong: #dededb;
  --surface-overlay: rgba(255, 255, 255, 0.98);
  --surface-overlay-alt: rgba(248, 248, 246, 0.98);
  --surface-veil: rgba(255, 255, 255, 0.85);
  --surface-translucent: rgba(14, 14, 16, 0.08);

  --text: #1b1b1d;
  --text-muted: #656568;
  --text-subtle: #7d7d81;
  --text-soft: #3b3b3f;
  --text-dim: #6a6a6e;
  --text-on-accent: #ffffff;

  --border: #d8d8d5;
  --border-strong: #bdbdb9;
  --border-hover: #a5a5a1;

  --accent: #48897b;
  --accent-hover: #3c766a;
  --accent-text: #2f6f62;
  --accent-text-hover: #24584d;
  --focus-ring: #4d9b8a;
  --accent-bg: rgba(72, 137, 123, 0.14);
  --accent-bg-soft: rgba(72, 137, 123, 0.11);
  --accent-bg-faint: rgba(72, 137, 123, 0.08);
  --accent-glow: rgba(72, 137, 123, 0.22);
  --accent-glow-soft: rgba(77, 155, 138, 0.16);
  --accent-border: rgba(77, 155, 138, 0.45);

  --positive: #2f8f78;
  --positive-bg: rgba(47, 143, 120, 0.14);
  --positive-bg-soft: rgba(47, 143, 120, 0.1);
  --positive-bg-faint: rgba(47, 143, 120, 0.08);
  --positive-border: rgba(47, 143, 120, 0.4);
  --positive-glow: rgba(47, 143, 120, 0.16);

  --warning: #a76b1e;
  --warning-bg: rgba(167, 107, 30, 0.13);
  --warning-bg-soft: rgba(167, 107, 30, 0.1);
  --warning-border: rgba(167, 107, 30, 0.5);

  --danger: #b64242;
  --danger-text: #963737;
  --danger-text-soft: #963737;
  --danger-text-strong: #7d2e2e;
  --danger-deep: #963737;
  --danger-deep-hover: #7d2e2e;
  --danger-indicator: #c04f4f;
  --danger-bg: rgba(182, 66, 66, 0.1);
  --danger-bg-strong: rgba(182, 66, 66, 0.13);
  --danger-bg-hover: rgba(182, 66, 66, 0.16);
  --danger-bg-chip: rgba(182, 66, 66, 0.14);
  --danger-bg-subtle: rgba(182, 66, 66, 0.1);
  --danger-bg-indicator: rgba(192, 79, 79, 0.14);
  --danger-bg-indicator-soft: rgba(192, 79, 79, 0.1);
  --danger-border: rgba(182, 66, 66, 0.35);
  --danger-border-strong: rgba(182, 66, 66, 0.5);
  --danger-border-indicator: rgba(192, 79, 79, 0.42);
  --danger-border-subtle: rgba(182, 66, 66, 0.16);

  --info: #2c6bc4;
  --info-hover: #2459a5;
  --info-bg: rgba(44, 107, 196, 0.1);
  --info-indicator: #4b83d1;

  --chip-neutral-bg: #eeeeec;

  --overlay: rgba(27, 27, 29, 0.45);
  --overlay-soft: rgba(27, 27, 29, 0.3);
  --shadow: rgba(60, 60, 62, 0.15);
  --shadow-medium: rgba(60, 60, 62, 0.18);
  --shadow-strong: rgba(27, 27, 29, 0.22);
}

html,
body {
  margin: 0;
  padding: 0;
  height: 100%;
}

#app {
  height: 100%;
}

button,
input,
select,
textarea {
  font-family: inherit;
}

.base-screen {
  height: 100vh;
  display: flex;
  flex-direction: row;
  background-color: var(--app-bg);
  background-image: radial-gradient(circle, var(--app-bg-dot) 1px, transparent 1px);
  background-size: 20px 20px;
  color: var(--text);
}

.base-screen--auth {
  min-height: 100vh;
}
</style>
