/**
 * Global road-violation alarm.
 *
 * Polls the alert summary while the user is signed in (every page except the
 * login screen) and drives the audible alarm: a continuous two-tone "ni-no"
 * siren while at least one alert is unresolved. Browsers block audio until
 * the first user interaction, so playback arms the next pointer press to
 * unlock the audio (clicks themselves never play a sound).
 * Started/stopped by App.vue.
 */

import { computed, ref, watch } from 'vue'
import { get } from './apiClient.js'

const POLL_INTERVAL_MS = 5000

export const alertSummary = ref(null)
export const alertError = ref('')

export const unresolvedCount = computed(() => alertSummary.value?.unresolved_count || 0)
export const alarmActive = computed(() => unresolvedCount.value > 0)

let pollTimer
let listeningForVisibility = false

export async function refreshAlertSummary() {
  try {
    alertSummary.value = await get('/api/alerts/summary')
    alertError.value = ''
  } catch (error) {
    alertError.value = error?.message || 'Unable to load alert status.'
  }
}

function tick() {
  if (!document.hidden) {
    void refreshAlertSummary()
  }
}

function handleVisibility() {
  if (document.hidden) {
    // Mute immediately when the tab goes to the background.
    stopSiren()
    return
  }

  void refreshAlertSummary()
  if (alarmActive.value) {
    startSiren()
  }
}

export function startAlertAlarmPolling() {
  if (pollTimer) {
    return
  }

  void refreshAlertSummary()
  pollTimer = window.setInterval(tick, POLL_INTERVAL_MS)

  if (!listeningForVisibility) {
    document.addEventListener('visibilitychange', handleVisibility)
    listeningForVisibility = true
  }
}

export function stopAlertAlarmPolling() {
  if (pollTimer) {
    window.clearInterval(pollTimer)
    pollTimer = undefined
  }

  if (listeningForVisibility) {
    document.removeEventListener('visibilitychange', handleVisibility)
    listeningForVisibility = false
  }

  alertSummary.value = null
  alertError.value = ''
}

// --- Audible alarm ---------------------------------------------------------
// Continuous two-tone "ni-no" siren (klaxon style) while alerts are
// unresolved; the tone alternates back-to-back with no silence in between.
// A single oscillator runs for the whole alarm and its frequency is scheduled
// ahead in small steps. Clicks never play sound; they only unlock the audio
// context after the browser's autoplay block.

const SIREN_HIGH_HZ = 880
const SIREN_LOW_HZ = 660
const SIREN_TONE_SECONDS = 0.45
const SIREN_PEAK_GAIN = 0.16
const SIREN_SCHEDULE_INTERVAL_MS = 1500
const SIREN_SCHEDULE_AHEAD_SECONDS = 2

let audioContext
let sirenNodes
let sirenSchedulerTimer
let nextToneAt = 0
let nextToneIsHigh = true
let unlockArmed = false

function ensureAudioContext() {
  if (typeof window === 'undefined') {
    return null
  }

  const AudioContextClass = window.AudioContext || window.webkitAudioContext
  if (!AudioContextClass) {
    return null
  }

  if (!audioContext) {
    audioContext = new AudioContextClass()
  }
  return audioContext
}

function armAudioUnlock() {
  if (unlockArmed) {
    return
  }

  unlockArmed = true
  window.addEventListener('pointerdown', handleAudioUnlock)
}

function disarmAudioUnlock() {
  if (!unlockArmed) {
    return
  }

  unlockArmed = false
  window.removeEventListener('pointerdown', handleAudioUnlock)
}

function handleAudioUnlock() {
  const ctx = ensureAudioContext()
  if (!ctx) {
    disarmAudioUnlock()
    return
  }
  if (ctx.state === 'running') {
    disarmAudioUnlock()
    return
  }

  ctx.resume()
    .then(() => {
      if (ctx.state === 'running') {
        disarmAudioUnlock()
      }
    })
    .catch(() => {})
}

function ensureSirenNodes(ctx) {
  if (sirenNodes) {
    return sirenNodes
  }

  const oscillator = ctx.createOscillator()
  const gain = ctx.createGain()
  oscillator.type = 'square'
  oscillator.frequency.setValueAtTime(SIREN_HIGH_HZ, ctx.currentTime)
  gain.gain.setValueAtTime(0.0001, ctx.currentTime)
  gain.gain.exponentialRampToValueAtTime(SIREN_PEAK_GAIN, ctx.currentTime + 0.08)
  oscillator.connect(gain)
  gain.connect(ctx.destination)
  oscillator.onended = () => {
    oscillator.disconnect()
    gain.disconnect()
  }
  oscillator.start()

  sirenNodes = { oscillator, gain }
  nextToneAt = ctx.currentTime + SIREN_TONE_SECONDS
  nextToneIsHigh = false

  return sirenNodes
}

function scheduleSirenTones() {
  if (typeof document !== 'undefined' && document.hidden) {
    return
  }

  const ctx = ensureAudioContext()
  if (!ctx) {
    return
  }
  if (ctx.state !== 'running') {
    // Still blocked by the autoplay policy: arm the next click to unlock.
    armAudioUnlock()
    return
  }

  const nodes = ensureSirenNodes(ctx)
  const horizon = ctx.currentTime + SIREN_SCHEDULE_AHEAD_SECONDS
  while (nextToneAt < horizon) {
    nodes.oscillator.frequency.setValueAtTime(
      nextToneIsHigh ? SIREN_HIGH_HZ : SIREN_LOW_HZ,
      nextToneAt,
    )
    nextToneIsHigh = !nextToneIsHigh
    nextToneAt += SIREN_TONE_SECONDS
  }
}

function startSiren() {
  stopSiren()
  scheduleSirenTones()
  sirenSchedulerTimer = window.setInterval(scheduleSirenTones, SIREN_SCHEDULE_INTERVAL_MS)
}

function stopSiren() {
  if (sirenSchedulerTimer) {
    window.clearInterval(sirenSchedulerTimer)
    sirenSchedulerTimer = undefined
  }

  if (sirenNodes) {
    const { oscillator, gain } = sirenNodes
    const ctx = ensureAudioContext()

    if (ctx) {
      const now = ctx.currentTime
      gain.gain.cancelScheduledValues(now)
      gain.gain.setValueAtTime(SIREN_PEAK_GAIN, now)
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.15)
      oscillator.frequency.cancelScheduledValues(now)
      try {
        oscillator.stop(now + 0.2)
      } catch {
        // The oscillator was already stopped.
      }
    } else {
      try {
        oscillator.stop()
      } catch {
        // The oscillator was already stopped.
      }
    }

    sirenNodes = undefined
  }
}

watch(
  alarmActive,
  (active) => {
    if (active) {
      startSiren()
    } else {
      disarmAudioUnlock()
      stopSiren()
    }
  },
  { immediate: true },
)
