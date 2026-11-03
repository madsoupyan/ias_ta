/**
 * Display formatting helpers.
 */

export function formatValue(value) {
  return value === null || value === undefined || value === '' ? '--' : String(value)
}

export function formatDateTime(value) {
  if (!value) {
    return '--'
  }

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return String(value)
  }

  // Compact, deterministic layout that mirrors the camera's own timestamp
  // format (YYYY-MM-DD HH:MM:SS) and keeps the history tables readable.
  const pad = (number) => String(number).padStart(2, '0')

  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} `
    + `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

export function formatDateTimeShort(value) {
  const full = formatDateTime(value)

  // Drop the seconds so the "Date & time" column fits the narrow fixed-width
  // dashboard cards; the full timestamp stays available via the title tooltip.
  return full.includes(' ') && full.split(' ')[1]?.includes(':')
    ? full.slice(0, full.lastIndexOf(':'))
    : full
}

export function formatClock(value) {
  const date = value instanceof Date ? value : new Date(value)

  if (Number.isNaN(date.getTime())) {
    return '--'
  }

  return new Intl.DateTimeFormat(undefined, {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date)
}

export function formatRelativeTime(value, now = Date.now()) {
  const timestamp = Date.parse(value)

  if (Number.isNaN(timestamp)) {
    return '--'
  }

  const differenceSeconds = Math.round((timestamp - now) / 1000)
  const absoluteSeconds = Math.abs(differenceSeconds)
  const relativeFormat = new Intl.RelativeTimeFormat(undefined, { numeric: 'auto' })

  if (absoluteSeconds < 60) {
    return relativeFormat.format(differenceSeconds, 'second')
  }
  if (absoluteSeconds < 3600) {
    return relativeFormat.format(Math.round(differenceSeconds / 60), 'minute')
  }
  if (absoluteSeconds < 86400) {
    return relativeFormat.format(Math.round(differenceSeconds / 3600), 'hour')
  }
  return relativeFormat.format(Math.round(differenceSeconds / 86400), 'day')
}
