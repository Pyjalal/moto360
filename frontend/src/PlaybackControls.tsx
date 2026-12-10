import { useState } from 'react'

export interface PlaybackStatus {
  kind?: 'file' | 'live'
  playback?: string
  position_s?: number | null
  duration_s?: number | null
  source_fps?: number | null
  effective_speed?: number | null
  speed?: number
  loop?: boolean
  demonstration?: boolean
}

export type PlaybackCommand = {
  action: 'pause' | 'resume' | 'seek' | 'restart' | 'configure'
  position_s?: number
  speed?: number
  loop?: boolean
}

function timestamp(seconds: number | null | undefined) {
  if (seconds == null) return '—'
  return `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`
}

export function PlaybackControls({ status, command, stop, busy, overlay, setOverlay, fullscreen }: {
  status: PlaybackStatus
  command: (request: PlaybackCommand) => void
  stop: () => void
  busy: boolean
  overlay: boolean
  setOverlay: (enabled: boolean) => void
  fullscreen: () => void
}) {
  const [drag, setDrag] = useState<number | null>(null)
  const position = status.position_s ?? 0
  const duration = status.duration_s ?? 0
  const mp4 = status.kind === 'file' && duration > 0
  const actionable = mp4 && ['playing', 'paused', 'buffering', 'ended'].includes(status.playback ?? '')
  const paused = status.playback === 'paused'
  const ended = status.playback === 'ended'
  const seek = (target: number) => command({ action: 'seek', position_s: Math.max(0, Math.min(duration, target)) })
  return (
    <div className="playback-controls" aria-label="Video playback controls">
      {mp4 && <div className="playback-timeline">
        <span>{timestamp(drag ?? position)}</span>
        <input type="range" aria-label="Video timeline" aria-valuetext={timestamp(drag ?? position)}
          disabled={!actionable || busy} min={0} max={duration} step={0.05} value={drag ?? position}
          onChange={(event) => setDrag(Number(event.target.value))}
          onPointerUp={() => { if (drag !== null) { seek(drag); setDrag(null) } }}
          onKeyUp={(event) => { if (drag !== null && ['ArrowLeft', 'ArrowRight', 'ArrowDown', 'ArrowUp', 'Home', 'End', 'PageUp', 'PageDown'].includes(event.key)) { seek(drag); setDrag(null) } }}
          onBlur={() => { if (drag !== null) { seek(drag); setDrag(null) } }}
        />
        <span>{timestamp(duration)}</span>
      </div>}
      <div className="playback-actions">
        {mp4 && <>
          <button className="btn btn-small" disabled={!actionable || busy}
            onClick={() => command({ action: paused || ended ? 'resume' : 'pause' })}>
            {paused ? 'Resume' : ended ? 'Play' : 'Pause'}
          </button>
          <button className="btn btn-small" disabled={!actionable || busy} onClick={() => seek(position - 5)}>−5 s</button>
          <button className="btn btn-small" disabled={!actionable || busy} onClick={() => seek(position + 5)}>+5 s</button>
          <button className="btn btn-small" disabled={!actionable || busy} onClick={() => command({ action: 'restart' })}>Restart</button>
        </>}
        <button id="stop-vision" onClick={stop} disabled={busy} className="btn btn-stop btn-small">Stop</button>
        {mp4 && <>
          <label>Speed <select aria-label="Playback speed" disabled={!actionable || busy} value={status.speed ?? 1}
            onChange={(event) => command({ action: 'configure', speed: Number(event.target.value) })}>
            {[0.25, 0.5, 1, 1.5, 2].map((rate) => <option key={rate} value={rate}>{rate}×</option>)}
          </select></label>
          <label><input type="checkbox" checked={!!status.loop} disabled={!actionable || busy} onChange={(event) => command({ action: 'configure', loop: event.target.checked })} /> Loop</label>
        </>}
        {status.kind === 'live' && <span className="calib-hint">Live RTSP</span>}
        <label><input type="checkbox" checked={overlay} onChange={(event) => setOverlay(event.target.checked)} /> Detections</label>
        <button className="btn btn-small" onClick={fullscreen}>Fullscreen</button>
      </div>
    </div>
  )
}
