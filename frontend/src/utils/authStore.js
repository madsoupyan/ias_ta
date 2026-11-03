/**
 * Authentication state.
 *
 * The access token lives in JavaScript memory only; the refresh token is an
 * httpOnly cookie managed entirely by the backend. A page reload silently
 * restores the session through POST /api/auth/refresh.
 */

import { computed, reactive } from 'vue'
import { createApiError, readResponseBody } from './apiErrors.js'

export const authState = reactive({
  accessToken: '',
  user: null,
  expiresAt: '',
  isInitialized: false,
  isRestoring: false,
  isLoading: false,
})

export const isAuthenticated = computed(() => Boolean(authState.accessToken && authState.user))

export const CSRF_HEADER = { 'X-Requested-With': 'XMLHttpRequest' }

// Non-sensitive flag remembering that this browser had a session recently.
// It lets a first-time visitor skip the silent refresh probe (and its expected
// 401 console noise) while still restoring sessions on reload.
const SESSION_HINT_KEY = 'ias-traffic-ui:session'

function hasSessionHint() {
  try {
    return window.localStorage.getItem(SESSION_HINT_KEY) === '1'
  } catch {
    return false
  }
}

function setSessionHint() {
  try {
    window.localStorage.setItem(SESSION_HINT_KEY, '1')
  } catch {
    // Best-effort only.
  }
}

function clearSessionHint() {
  try {
    window.localStorage.removeItem(SESSION_HINT_KEY)
  } catch {
    // Best-effort only.
  }
}

let refreshPromise = null
let navigateToLogin = null

function authRequest(path, { method = 'GET', body, token } = {}) {
  const headers = {
    Accept: 'application/json',
    ...CSRF_HEADER,
  }

  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  return fetch(path, {
    method,
    headers,
    body,
    credentials: 'same-origin',
    redirect: 'error',
  }).then(async (response) => {
    const responseBody = await readResponseBody(response)

    if (!response.ok) {
      throw createApiError(response, responseBody)
    }

    return responseBody
  })
}

function applySession(response) {
  if (!response || typeof response !== 'object' || !response.access_token || !response.user) {
    const error = new Error('The server returned an invalid session response.')
    error.status = 500
    error.code = 'INVALID_SESSION_RESPONSE'
    throw error
  }

  authState.accessToken = response.access_token
  authState.user = response.user
  authState.expiresAt = response.expires_at || ''
  setSessionHint()
}

export function configureAuthNavigation(handler) {
  navigateToLogin = typeof handler === 'function' ? handler : null
}

export function redirectToLogin() {
  if (navigateToLogin) {
    navigateToLogin()
    return
  }

  if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
    window.location.assign('/login')
  }
}

export function getAccessToken() {
  return authState.accessToken
}

export function hasRole(roles) {
  return Boolean(authState.user && roles.includes(authState.user.role))
}

export function clearAuth() {
  authState.accessToken = ''
  authState.user = null
  authState.expiresAt = ''
  clearSessionHint()
}

export async function login(username, password) {
  authState.isLoading = true

  try {
    const response = await authRequest('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    })

    applySession(response)
    return authState.user
  } catch (error) {
    clearAuth()
    throw error
  } finally {
    authState.isLoading = false
  }
}

async function performRefresh() {
  const response = await authRequest('/api/auth/refresh', { method: 'POST' })
  applySession(response)
  return authState.accessToken
}

export function refreshAccessToken() {
  if (!refreshPromise) {
    refreshPromise = performRefresh().finally(() => {
      refreshPromise = null
    })
  }

  return refreshPromise
}

export async function restoreSession() {
  if (authState.isInitialized) {
    return isAuthenticated.value
  }

  authState.isRestoring = true

  try {
    if (!hasSessionHint()) {
      clearAuth()
      return false
    }

    await refreshAccessToken()
    return true
  } catch {
    clearAuth()
    return false
  } finally {
    authState.isInitialized = true
    authState.isRestoring = false
  }
}

export async function logout() {
  try {
    if (authState.accessToken) {
      await authRequest('/api/auth/logout', {
        method: 'POST',
        token: authState.accessToken,
      })
    }
  } catch {
    // Local sign-out proceeds even when the server is unreachable.
  } finally {
    clearAuth()
    redirectToLogin()
  }
}
