/**
 * Theme handling: dark by default, user preference persisted in localStorage.
 */

import { ref } from 'vue'

const STORAGE_KEY = 'ias-traffic-ui:theme'
const THEME_ATTRIBUTE = 'data-theme'

export const theme = ref('dark')

function normalize(value) {
  return value === 'light' ? 'light' : 'dark'
}

function getSystemTheme() {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return 'dark'
  }

  try {
    return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
  } catch {
    return 'dark'
  }
}

function readStoredTheme() {
  if (typeof window === 'undefined') {
    return null
  }

  try {
    const value = window.localStorage.getItem(STORAGE_KEY)
    return value === 'light' || value === 'dark' ? value : null
  } catch {
    return null
  }
}

export function applyTheme(value) {
  const normalized = normalize(value)

  if (typeof document !== 'undefined') {
    document.documentElement.setAttribute(THEME_ATTRIBUTE, normalized)
    const meta = document.querySelector('meta[name="color-scheme"]')
    if (meta) {
      meta.setAttribute('content', normalized)
    }
  }

  theme.value = normalized
}

export function setTheme(value) {
  const normalized = normalize(value)
  applyTheme(normalized)

  try {
    window.localStorage.setItem(STORAGE_KEY, normalized)
  } catch {
    // Preference persistence is best-effort.
  }
}

const storedTheme = readStoredTheme()
applyTheme(storedTheme || getSystemTheme())

if (typeof window !== 'undefined') {
  window.addEventListener('storage', (event) => {
    if (event.key === STORAGE_KEY) {
      applyTheme(event.newValue)
    }
  })
}
