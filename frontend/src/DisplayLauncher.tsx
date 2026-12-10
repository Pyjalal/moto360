import { useState } from 'react'
import { API_BASE, apiError, describeError } from './api'
import { displayUrl } from './roadside'

export type DemoDisplaySource = 'recorded' | 'synthetic'
const key = (source: DemoDisplaySource) => `moto360-display-${source}`

export function pairedDisplayToken(source: DemoDisplaySource) {
  return sessionStorage.getItem(key(source)) ?? undefined
}

export function DisplayLauncher({ source, onPaired }: { source?: DemoDisplaySource; onPaired?: (token: string) => void }) {
  const [token, setToken] = useState(() => source ? pairedDisplayToken(source) : undefined)
  const [label, setLabel] = useState('')
  const [remoteOrigin, setRemoteOrigin] = useState('')
  const [feedback, setFeedback] = useState('')
  const [busy, setBusy] = useState(false)
  const url = displayUrl(source ? token : undefined)

  async function pair() {
    if (!source) return
    setBusy(true)
    setFeedback('')
    try {
      const response = await fetch(`${API_BASE}/warning/demo/pair`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source, label: label.trim() }),
      })
      if (!response.ok) throw await apiError(response, 'Display pairing')
      const { token: issued } = await response.json()
      sessionStorage.setItem(key(source), issued)
      setToken(issued)
      onPaired?.(issued)
      setFeedback('Display link ready')
    } catch (err) {
      setFeedback(describeError(err, 'Could not pair the display'))
    } finally {
      setBusy(false)
    }
  }

  async function copy() {
    try {
      const link = new URL(url)
      if (remoteOrigin.trim()) {
        const target = new URL(remoteOrigin)
        if (!['http:', 'https:'].includes(target.protocol) || target.username || target.password) throw new Error('Enter the laptop’s HTTP or HTTPS address.')
        link.protocol = target.protocol
        link.host = target.host
      }
      await navigator.clipboard.writeText(link.href)
      setFeedback('Display link copied')
    } catch {
      setFeedback('Could not copy automatically. Select and copy the display URL below.')
    }
  }

  return <div className="display-launcher">
    {source && <div className="playback-actions">
      <label>Device label <input value={label} maxLength={60} onChange={(event) => setLabel(event.target.value)} /></label>
      <button className="btn btn-small" disabled={busy || !label.trim()} onClick={() => void pair()}>Pair demonstration display</button>
    </div>}
    {(!source || token) && <>
      <div className="playback-actions">
        <a className="btn btn-small" href={url} target="_blank" rel="noreferrer">Open roadside display</a>
        <a className="btn btn-small" href={`${url}${url.includes('#') ? '&' : '#'}fullscreen=1`} target="_blank" rel="noreferrer">Open full-screen display</a>
        <button className="btn btn-small" onClick={() => void copy()}>Copy display URL</button>
      </div>
      {source && <label>Laptop address for a tablet <input placeholder="http://192.168.1.23:8000" value={remoteOrigin}
        onChange={(event) => setRemoteOrigin(event.target.value)} /></label>}
      <label className="display-url-row">Display URL <input readOnly value={remoteOrigin ? (() => {
        try { return new URL(url).href.replace(window.location.origin, new URL(remoteOrigin).origin) } catch { return url }
      })() : url} /></label>
    </>}
    {feedback && <p className="calib-hint" role="status">{feedback}</p>}
  </div>
}
