<script setup>
import { computed } from 'vue'

const props = defineProps({
  page: { type: Number, default: 1 },
  pages: { type: Number, default: 1 },
  total: { type: Number, default: 0 },
  perPage: { type: Number, default: 1 },
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['update:page'])

const safePages = computed(() => Math.max(props.pages || 1, 1))
const rangeLabel = computed(() => {
  if (!props.total) {
    return 'No records'
  }

  const first = (props.page - 1) * props.perPage + 1
  const last = Math.min(props.page * props.perPage, props.total)

  return `${first}-${last} of ${props.total}`
})

function goTo(page) {
  if (props.disabled) {
    return
  }

  const next = Math.min(Math.max(page, 1), safePages.value)

  if (next !== props.page) {
    emit('update:page', next)
  }
}
</script>

<template>
  <div class="pagination">
    <span class="pagination__range">{{ rangeLabel }}</span>
    <div class="pagination__pager">
      <button
        type="button"
        :disabled="disabled || page <= 1"
        aria-label="Previous page"
        title="Previous page"
        @click="goTo(page - 1)"
      >
        <i class="bi-chevron-left" aria-hidden="true" />
      </button>
      <span class="pagination__page">{{ page }} / {{ safePages }}</span>
      <button
        type="button"
        :disabled="disabled || page >= safePages"
        aria-label="Next page"
        title="Next page"
        @click="goTo(page + 1)"
      >
        <i class="bi-chevron-right" aria-hidden="true" />
      </button>
    </div>
  </div>
</template>

<style scoped>
.pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-top: 7.2px;
  border-top: 1px solid var(--border);
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
}

.pagination__pager {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.pagination__pager button {
  width: 24px;
  height: 24px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--text);
  cursor: pointer;
  font-size: 11px;
}

.pagination__pager button:hover:not(:disabled) {
  background-color: var(--surface-hover);
  border-color: var(--accent);
}

.pagination__pager button:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.pagination__page {
  min-width: 48px;
  text-align: center;
  font-variant-numeric: tabular-nums;
}
</style>
