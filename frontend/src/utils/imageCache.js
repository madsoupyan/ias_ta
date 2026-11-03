/**
 * Object-URL cache for authenticated snapshots.
 *
 * Snapshot files are immutable per event, so blobs can be cached by path and
 * reused across the 5-second refresh cycle instead of re-downloading images.
 */

import { fetchAuthenticatedBlob } from './apiClient.js'

const MAX_ENTRIES = 400

const cache = new Map() // path -> { promise, url }

function evictOldest() {
  while (cache.size > MAX_ENTRIES) {
    const [oldestKey, entry] = cache.entries().next().value
    cache.delete(oldestKey)
    if (entry.url) {
      URL.revokeObjectURL(entry.url)
    }
  }
}

export function loadImage(path) {
  if (!path) {
    return Promise.reject(new Error('No image path provided.'))
  }

  let entry = cache.get(path)

  if (!entry) {
    entry = {
      url: '',
      promise: fetchAuthenticatedBlob(path).then((blob) => {
        entry.url = URL.createObjectURL(blob)
        return entry.url
      }),
    }

    entry.promise.catch(() => {
      cache.delete(path)
    })

    cache.set(path, entry)
    evictOldest()
  }

  return entry.promise
}

export function clearImageCache() {
  for (const entry of cache.values()) {
    if (entry.url) {
      URL.revokeObjectURL(entry.url)
    }
  }

  cache.clear()
}
