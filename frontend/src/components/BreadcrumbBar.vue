<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { authState } from '../utils/authStore.js'

const route = useRoute()

const routeTitle = computed(() => route.meta.title || 'Traffic Dashboard')
const roleLabel = computed(() => (authState.user?.role === 'admin' ? 'Administrator' : 'Viewer'))
const identity = computed(() => authState.user?.display_name || authState.user?.username || '')
</script>

<template>
  <div class="breadcrumb">
    <span class="breadcrumb__text">{{ routeTitle }}</span>
    <div class="breadcrumb__actions">
      <span v-if="authState.user" class="breadcrumb__role" :title="`Signed in as ${roleLabel}`">
        {{ roleLabel }}
      </span>
      <span v-if="identity" class="breadcrumb__identity" :title="`Signed in as ${identity}`">
        <i class="bi-person-circle" aria-hidden="true" />
        <span class="breadcrumb__identity-text">{{ identity }}</span>
      </span>
    </div>
  </div>
</template>

<style scoped>
.breadcrumb {
  width: 100%;
  height: 50px;
  display: flex;
  flex-direction: row;
  justify-content: flex-start;
  align-items: center;
  padding: 10px 0;
  box-sizing: border-box;
  position: relative;
}

.breadcrumb__text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 16px;
  color: var(--text-dim);
}

.breadcrumb__actions {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
}

.breadcrumb__role {
  flex: 0 0 auto;
  min-width: 64px;
  height: 36px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0 10px;
  box-sizing: border-box;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.06em;
  white-space: nowrap;
}

.breadcrumb__identity {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
  padding: 0 12px;
  height: 36px;
  box-sizing: border-box;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
}

.breadcrumb__identity i {
  color: var(--accent-text);
  font-size: 15px;
}

.breadcrumb__identity-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
