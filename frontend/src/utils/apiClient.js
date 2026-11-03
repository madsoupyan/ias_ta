/**
 * Same-origin API client with Bearer auth and silent access-token refresh.
 */

import { createApiError, readResponseBody } from './apiErrors.js'
import {
  clearAuth,
  getAccessToken,
  redirectToLogin,
  refreshAccessToken,
} from './authStore.js'

function buildUrl(path, method, payload) {
  const url = new URL(path, window.location.origin)

  if (method === 'GET' && payload) {
    Object.entries(payload).forEach(([key, value]) => {
      if (value !== undefined && value !== null) {
        url.searchParams.set(key, value)
      }
    })
  }

  return url
}

async function sendRequest(path, { method = 'GET', payload, headers = {}, token, accept = 'application/json' } = {}) {
  const requestMethod = method.toUpperCase()
  const hasBody = !['GET', 'HEAD'].includes(requestMethod) && payload !== undefined
  const requestUrl = buildUrl(path, requestMethod, payload)
  const requestHeaders = {
    Accept: accept,
    ...(hasBody ? { 'Content-Type': 'application/json' } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...headers,
  }

  const response = await fetch(requestUrl, {
    method: requestMethod,
    headers: requestHeaders,
    body: hasBody ? JSON.stringify(payload) : undefined,
    credentials: 'same-origin',
    redirect: 'error',
  })

  if (!response.ok) {
    throw createApiError(response, await readResponseBody(response))
  }

  return readResponseBody(response)
}

async function retryAfterRefresh(path, options, error) {
  if (error.status !== 401) {
    throw error
  }

  let accessToken

  try {
    accessToken = await refreshAccessToken()
  } catch (refreshError) {
    clearAuth()
    redirectToLogin()
    throw refreshError
  }

  try {
    return await sendRequest(path, { ...options, token: accessToken })
  } catch (retryError) {
    if (retryError.status === 401) {
      clearAuth()
      redirectToLogin()
    }
    throw retryError
  }
}

export async function request(path, options = {}) {
  const requestOptions = { ...options, token: getAccessToken() }

  try {
    return await sendRequest(path, requestOptions)
  } catch (error) {
    return retryAfterRefresh(path, requestOptions, error)
  }
}

export function get(path, payload, options = {}) {
  return request(path, { ...options, method: 'GET', payload })
}

export function post(path, payload, options = {}) {
  return request(path, { ...options, method: 'POST', payload })
}

export function patch(path, payload, options = {}) {
  return request(path, { ...options, method: 'PATCH', payload })
}

export function del(path, options = {}) {
  return request(path, { ...options, method: 'DELETE' })
}

export async function fetchAuthenticatedBlob(path) {
  try {
    return await sendBlob(path, getAccessToken())
  } catch (error) {
    if (error.status !== 401) {
      throw error
    }

    let accessToken

    try {
      accessToken = await refreshAccessToken()
    } catch (refreshError) {
      clearAuth()
      redirectToLogin()
      throw refreshError
    }

    return sendBlob(path, accessToken)
  }
}

async function sendBlob(path, token) {
  const response = await fetch(buildUrl(path, 'GET'), {
    method: 'GET',
    headers: {
      Accept: 'image/*,application/octet-stream',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    credentials: 'same-origin',
    redirect: 'error',
  })

  if (!response.ok) {
    throw createApiError(response, await readResponseBody(response))
  }

  return response.blob()
}
