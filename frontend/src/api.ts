const API_BASE = import.meta.env.DEV ? `${window.location.protocol}//${window.location.hostname}:8000` : ''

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

export { API_BASE, describeError, downloadJson }
