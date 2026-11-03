/**
 * API error helpers shared by the auth store and the API client.
 */

export async function readResponseBody(response) {
  const contentType = response.headers.get('Content-Type') || ''

  try {
    if (contentType.includes('application/json')) {
      return await response.json()
    }

    const text = await response.text()

    return text ? { message: text } : null
  } catch {
    return null
  }
}

export function createApiError(response, body) {
  const message = (body && (body.message || body.error)) || `Request failed with status ${response.status}`
  const error = new Error(message)

  error.status = response.status
  error.code = (body && body.code) || 'REQUEST_FAILED'

  return error
}
