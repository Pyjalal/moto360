import { useEffect, useState } from 'react'

interface ConnectivityStatus {
  mode: string
  online: boolean
  recent_count: number
  delivery_success_rate: number
  avg_rtt_ms: number | null
  last_rtt_ms: number | null
  expired_count: number
  failed_count: number
  clock_sync: string
}

interface Measurement {
  id: number
  event_id: string
  mode: string
  trigger_at: string
  delivery_at: string | null
  render_ack_at: string | null
  expires_at: string | null
  rtt_ms: number | null
  failed: boolean
  failure_reason: string | null
}

const API_BASE = import.meta.env.DEV ? 'http://localhost:8000' : ''

const IDLE_STATUS: ConnectivityStatus = {
  mode: 'local',
  online: false,
  recent_count: 0,
  delivery_success_rate: 0,
  avg_rtt_ms: null,
  last_rtt_ms: null,
  expired_count: 0,
  failed_count: 0,
  clock_sync: 'single-clock (local mode)',
}

export function ConnectivityDashboard() {
  const [status, setStatus] = useState<ConnectivityStatus>(IDLE_STATUS)
  const [measurements, setMeasurements] = useState<Measurement[]>([])
  const [error, setError] = useState<string | null>(null)

  const fetchAll = async () => {
    setError(null)
    try {
      const [statusResp, measResp] = await Promise.all([
        fetch(`${API_BASE}/connectivity/status`),
        fetch(`${API_BASE}/connectivity/measurements`),
      ])
      if (!statusResp.ok || !measResp.ok) throw new Error('Failed to fetch')
      setStatus(await statusResp.json())
      setMeasurements(await measResp.json())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Connection failed')
    }
  }

  useEffect(() => {
    fetchAll()
    const interval = setInterval(fetchAll, 2000)
    return () => clearInterval(interval)
  }, [])

  const online = status.online
  const statusClass = online ? 'notice-monitor' : 'notice-unavailable'

  return (
    <>
      <p className="eyebrow">Workspace</p>
      <h1>Connectivity</h1>
      <p>Inspect warning delivery, latency and roadside display connectivity.</p>

      <section className={`notice ${statusClass}`} aria-label="Connectivity status">
        <strong>{online ? 'ONLINE' : 'OFFLINE'}</strong>
        <ul className="reasons">
          <li>Mode: {status.mode}</li>
          <li>Clock sync: {status.clock_sync}</li>
          <li>Recent measurements: {status.recent_count}</li>
          <li>Delivery success rate: {(status.delivery_success_rate * 100).toFixed(0)}%</li>
          <li>Avg RTT: {status.avg_rtt_ms !== null ? `${status.avg_rtt_ms} ms` : '—'}</li>
          <li>Last RTT: {status.last_rtt_ms !== null ? `${status.last_rtt_ms} ms` : '—'}</li>
          <li>Expired (delivered late): {status.expired_count}</li>
          <li>Failed deliveries: {status.failed_count}</li>
        </ul>
      </section>

      {error && <p className="vision-error">{error}</p>}

      <section className="connectivity-timeline" aria-label="Delivery measurements">
        <h2>Delivery Timeline</h2>
        {measurements.length === 0 ? (
          <p className="calib-hint">No measurements yet. Deliver a warning to see timing.</p>
        ) : (
          <table className="measurement-table">
            <thead>
              <tr>
                <th>Event</th>
                <th>Mode</th>
                <th>Trigger</th>
                <th>Delivery</th>
                <th>Render ACK</th>
                <th>RTT</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {measurements.map((m) => (
                <tr key={m.id} className={m.failed ? 'row-failed' : 'row-ok'}>
                  <td title={m.event_id}>{m.event_id.slice(0, 8)}</td>
                  <td>{m.mode}</td>
                  <td>{m.trigger_at ? new Date(m.trigger_at).toLocaleTimeString() : '—'}</td>
                  <td>{m.delivery_at ? new Date(m.delivery_at).toLocaleTimeString() : '—'}</td>
                  <td>{m.render_ack_at ? new Date(m.render_ack_at).toLocaleTimeString() : '—'}</td>
                  <td>{m.rtt_ms !== null ? `${m.rtt_ms.toFixed(1)} ms` : '—'}</td>
                  <td>
                    {m.failed ? (
                      <span className="badge-failed">FAILED{m.failure_reason ? `: ${m.failure_reason}` : ''}</span>
                    ) : (
                      <span className="badge-ok">OK</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="notice notice-caution" aria-label="Clock sync documentation">
        <strong>Clock Synchronisation</strong>
        <p>
          Local mode uses a single clock on the server, so timestamps are directly
          comparable and one-way latency is exact. Relay mode requires NTP-synced
          clocks on both the server and the relay endpoint; one-way latency is
          reliable only when clocks are synchronised. RTT (trigger → render ACK) is
          always measured on the server's clock and is reliable in both modes.
        </p>
        <p>
          Same-hotspot LAN is <strong>not</strong> cellular proof. Mode is recorded
          with every measurement. Late and expired alerts are reported, not hidden.
        </p>
      </section>
    </>
  )
}
