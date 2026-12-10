import { useEffect, useState } from 'react'
import { PageHeader } from './PageHeader'
import { StatePanel } from './StatePanel'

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

const API_BASE = import.meta.env.DEV ? `${window.location.protocol}//${window.location.hostname}:8000` : ''
const POLL_INTERVAL_MS = 2000
const NO_VALUE = '—'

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

const formatMs = (value: number | null) => (value !== null ? `${value}` : NO_VALUE)

export function ConnectivityDashboard() {
  const [status, setStatus] = useState<ConnectivityStatus>(IDLE_STATUS)
  const [measurements, setMeasurements] = useState<Measurement[]>([])
  const [loaded, setLoaded] = useState(false)
  const [loading, setLoading] = useState(true)
  const [unavailable, setUnavailable] = useState(false)

  const fetchAll = async () => {
    setLoading(true)
    try {
      const [statusResp, measResp] = await Promise.all([
        fetch(`${API_BASE}/connectivity/status`),
        fetch(`${API_BASE}/connectivity/measurements`),
      ])
      if (!statusResp.ok || !measResp.ok) throw new Error('Failed to fetch')
      setStatus(await statusResp.json())
      setMeasurements(await measResp.json())
      setUnavailable(false)
      setLoaded(true)
    } catch {
      // Fail visible: show the unavailable state instead of stale or empty-looking data.
      setUnavailable(true)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void fetchAll()
    const interval = setInterval(() => void fetchAll(), POLL_INTERVAL_MS)
    return () => clearInterval(interval)
  }, [])

  const online = status.online
  const hasMeasurements = status.recent_count > 0
  const successRate = hasMeasurements ? `${Math.round(status.delivery_success_rate * 100)}%` : NO_VALUE

  return (
    <>
      <PageHeader code="Workspace 05 · M07 + M08" title="Connectivity" description="Inspect warning delivery, latency and roadside display connectivity." />
      <a id="open-roadside-display" className="btn roadside-open" href="/roadside-display" target="_blank" rel="noreferrer">Open roadside display</a>

      {!loaded && loading ? (
        <StatePanel kind="loading" title="Loading connectivity measurements…" />
      ) : unavailable ? (
        <StatePanel
          kind="unavailable"
          description="Connectivity measurements could not be loaded. The backend is unreachable. Retrying automatically."
        />
      ) : (
        <>
          <section className={`link-banner ${online ? 'link-banner-online' : 'link-banner-offline'}`} aria-label="Connectivity status">
            <span className={`state-chip tone-${online ? 'monitor' : 'unavailable'}`}>{online ? 'ONLINE' : 'OFFLINE'}</span>
            <span className="link-banner-label">Delivery link</span>
            <dl className="link-banner-meta">
              <div><dt>Mode</dt><dd>{status.mode}</dd></div>
              <div><dt>Clock sync</dt><dd>{status.clock_sync}</dd></div>
            </dl>
          </section>

          <dl className="stat-grid" aria-label="Latency and delivery statistics">
            <div className="stat-tile stat-tile-major">
              <dt>Last RTT</dt>
              <dd>{formatMs(status.last_rtt_ms)}<span className="stat-unit">ms</span></dd>
              <p className="stat-hint">Most recent warning, trigger to render ACK</p>
            </div>
            <div className="stat-tile stat-tile-major">
              <dt>Average RTT</dt>
              <dd>{formatMs(status.avg_rtt_ms)}<span className="stat-unit">ms</span></dd>
              <p className="stat-hint">Mean across recent warnings</p>
            </div>
            <div className="stat-tile stat-tile-major">
              <dt>Delivery success</dt>
              <dd>{successRate}</dd>
              <p className="stat-hint">Warnings with a render ACK</p>
            </div>
            <div className="stat-tile">
              <dt>Recent measurements</dt>
              <dd>{status.recent_count}</dd>
              <p className="stat-hint">Warnings measured</p>
            </div>
            <div className={`stat-tile${status.expired_count > 0 ? ' stat-tile-caution' : ''}`}>
              <dt>Delivered late</dt>
              <dd>{status.expired_count}</dd>
              <p className="stat-hint">Delivered after the warning expired</p>
            </div>
            <div className={`stat-tile${status.failed_count > 0 ? ' stat-tile-conflict' : ''}`}>
              <dt>Failed deliveries</dt>
              <dd>{status.failed_count}</dd>
              <p className="stat-hint">No render ACK received</p>
            </div>
          </dl>

          <section className="panel connectivity-timeline" aria-label="Delivery measurements">
            <div className="panel-header">
              <h2>Delivery Timeline</h2>
              <span className="panel-meta">{measurements.length} recorded</span>
            </div>
            {measurements.length === 0 ? (
              <StatePanel kind="empty" title="No measurements yet" compact description="Deliver a warning to see timing." />
            ) : (
              <div className="table-wrap">
                <table className="measurement-table">
                  <thead>
                    <tr>
                      <th scope="col">Event</th>
                      <th scope="col">Mode</th>
                      <th scope="col">Trigger</th>
                      <th scope="col">Delivery</th>
                      <th scope="col">Render ACK</th>
                      <th scope="col">RTT</th>
                      <th scope="col">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {measurements.map((m) => (
                      <tr key={m.id} className={m.failed ? 'row-failed' : 'row-ok'}>
                        <td title={m.event_id}>{m.event_id.slice(0, 8)}</td>
                        <td>{m.mode}</td>
                        <td>{m.trigger_at ? new Date(m.trigger_at).toLocaleTimeString() : NO_VALUE}</td>
                        <td>{m.delivery_at ? new Date(m.delivery_at).toLocaleTimeString() : NO_VALUE}</td>
                        <td>{m.render_ack_at ? new Date(m.render_ack_at).toLocaleTimeString() : NO_VALUE}</td>
                        <td>{m.rtt_ms !== null ? `${m.rtt_ms.toFixed(1)} ms` : NO_VALUE}</td>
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
              </div>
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
      )}
    </>
  )
}
