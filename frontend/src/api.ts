const API_BASE = import.meta.env.DEV ? '/api' : ''

function apiWebSocket(path: string) {
  const url = new URL(`${API_BASE}${path}`, window.location.origin)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  return url.toString()
}

async function apiError(response: Response, operation: string) {
  const body = await response.json().catch(() => null)
  if (response.status === 404 && (!body?.detail || body.detail === 'Not Found')) {
    return new Error(`${operation} API is missing (HTTP 404). Restart the backend from this checkout.`)
  }
  return new Error(typeof body?.detail === 'string' ? body.detail : `${operation} failed (HTTP ${response.status})`)
}

/** Plain-language message for a failed request: a network failure must read as "unreachable", never as a silent no-op. */
function describeError(error: unknown, fallback: string): string {
  if (error instanceof TypeError) return 'Backend unreachable'
  if (error instanceof Error && error.message) return error.message
  return fallback
}

function downloadJson(filename: string, value: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export { API_BASE, apiError, apiWebSocket, describeError, downloadJson }
