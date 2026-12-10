// In development the API runs on port 8000 of whichever host served this page, so an
// iPad or phone that opens the app over the LAN reaches the laptop's backend, not itself.
const API_BASE = import.meta.env.DEV ? `${window.location.protocol}//${window.location.hostname}:8000` : ''

/** Plain-language message for a failed request: a network failure must read as "unreachable", never as a silent no-op. */
function describeError(error: unknown, fallback: string): string {
  if (error instanceof TypeError) return 'Backend unreachable'
  if (error instanceof Error && error.message) return error.message
  return fallback
}

export { API_BASE, describeError }
