import { useEffect, useState } from 'react'
import { PageHeader } from './PageHeader'
import { StatePanel } from './StatePanel'
import { describeError } from './api'

interface IncidentEvent {
  id: number
  incident_id: string
  event_type: string
  recorded_at: string
  actor: string | null
  detail: string
}

interface Incident {
  incident_id: string
  warning_event_id: string | null
  junction_id: string
  camera_id: string
  risk_level: string
  state: string
  classification: string | null
  owner: string | null
  outcome: string | null
  created_at: string
  updated_at: string
  ack_status: string
  snapshot: { tracks?: unknown[]; reasons?: string[] } | null
  audit_trail: IncidentEvent[]
}

const API_BASE = import.meta.env.DEV ? `${window.location.protocol}//${window.location.hostname}:8000` : ''

const CLASSIFICATIONS = [
  { value: 'actual-incident', label: 'Actual Incident' },
  { value: 'near-miss', label: 'Near Miss' },
  { value: 'false-alert', label: 'False Alert' },
  { value: 'uncertain', label: 'Uncertain Evidence' },
]

export function OperatorWorkflow() {
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [selected, setSelected] = useState<Incident | null>(null)
  const [filter, setFilter] = useState<'open' | 'closed' | 'all'>('open')
  const [loading, setLoading] = useState(false)
  const [loadFailed, setLoadFailed] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [actorName, setActorName] = useState('')

  const fetchIncidents = async () => {
    setLoading(true)
    setError(null)
    try {
      const params = filter === 'all' ? '' : `?state=${filter}`
      const resp = await fetch(`${API_BASE}/incidents${params}`)
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const data: Incident[] = await resp.json()
      setIncidents(data)
      setLoadFailed(false)
    } catch {
      // Fail visible: an unreachable backend is not an empty incident list.
      setLoadFailed(true)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchIncidents()
  }, [filter])

  const refreshSelected = async (id: string) => {
    try {
      const resp = await fetch(`${API_BASE}/incidents/${id}`)
      if (!resp.ok) return
      const data: Incident = await resp.json()
      setSelected(data)
    } catch {
      // ignore
    }
  }

  const apiPost = async (path: string, body: Record<string, unknown>) => {
    setError(null)
    try {
      const resp = await fetch(`${API_BASE}${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!resp.ok) {
        const errBody = await resp.json().catch(() => ({}))
        throw new Error(errBody.detail || `HTTP ${resp.status}`)
      }
      const data: Incident = await resp.json()
      setSelected(data)
      await fetchIncidents()
    } catch (e) {
      setError(describeError(e, 'Operation failed'))
    }
  }

  const classify = (id: string, classification: string) =>
    apiPost(`/incidents/${id}/classify`, { classification, actor: actorName || undefined })

  const assign = (id: string, owner: string) =>
    apiPost(`/incidents/${id}/assign`, { owner, actor: actorName || undefined })

  const addAction = (id: string, action: string) =>
    apiPost(`/incidents/${id}/action`, { action, actor: actorName || undefined })

  const close = (id: string, outcome: string) =>
    apiPost(`/incidents/${id}/close`, { outcome, actor: actorName || undefined })

  const riskLabel = (level: string) =>
    level === 'conflict' ? 'CONFLICT' : level === 'caution' ? 'CAUTION' : level.toUpperCase()

  return (
    <>
      <PageHeader code="M01 · Operator incident response" title="Operator Workflow" description="Review warnings, classify incidents, assign owners and close with outcome." />
      <p className="operator-note">
        The roadside caution never waits on operator action. This is a post-hoc review tool.
      </p>

      <div className="operator-controls">
        <label>Actor name <input type="text" value={actorName} onChange={(e) => setActorName(e.target.value)} placeholder="your name" /></label>
        <div className="filter-buttons">
          {(['open', 'closed', 'all'] as const).map((f) => (
            <button key={f} className={`btn ${filter === f ? 'active' : ''}`} onClick={() => setFilter(f)}>
              {f === 'open' ? 'Open' : f === 'closed' ? 'Closed' : 'All'}
            </button>
          ))}
          <button className="btn" onClick={fetchIncidents} disabled={loading}>{loading ? 'Refreshing...' : 'Refresh'}</button>
        </div>
      </div>

      {error && <p className="vision-error" role="alert">{error}</p>}

      <div className="incident-layout">
        <section className="incident-list" aria-label="Incident list">
          {loadFailed ? (
            <StatePanel
              kind="unavailable"
              compact
              description="Incidents could not be loaded. The backend is unreachable."
              action={<button className="btn btn-small" onClick={fetchIncidents}>Retry</button>}
            />
          ) : loading && incidents.length === 0 ? (
            <StatePanel kind="loading" title="Loading incidents..." compact />
          ) : incidents.length === 0 ? (
            <StatePanel kind="empty" title="No incidents in this view." compact description="Warnings reviewed by an operator appear here." />
          ) : (
            <>
              {loading && <p className="incident-updating" role="status">Updating...</p>}
              {incidents.map((inc) => (
                <button
                  key={inc.incident_id}
                  className={`incident-card ${selected?.incident_id === inc.incident_id ? 'selected' : ''}`}
                  onClick={() => refreshSelected(inc.incident_id)}
                >
                  <div className="incident-card-header">
                    <span className={`risk-badge risk-${inc.risk_level}`}>{riskLabel(inc.risk_level)}</span>
                    <span className="incident-state">{inc.state}</span>
                  </div>
                  <div className="incident-card-body">
                    <span>{inc.junction_id} / {inc.camera_id}</span>
                    {inc.classification && <span className="incident-classification">{inc.classification}</span>}
                    {inc.owner && <span>Owner: {inc.owner}</span>}
                  </div>
                  <div className="incident-card-footer">
                    <span>ACK: {inc.ack_status}</span>
                    <span className="incident-time">{new Date(inc.created_at).toLocaleTimeString()}</span>
                  </div>
                </button>
              ))}
            </>
          )}
        </section>

        <section className="incident-detail" aria-label="Incident detail" id="incident-follow-up">
          {!selected ? (
            <StatePanel kind="empty" title="Select an incident to review." compact description="Choose an incident from the list to see its reasons, classification and audit trail." />
          ) : (
            <IncidentDetailPanel
              incident={selected}
              onClassify={classify}
              onAssign={assign}
              onAction={addAction}
              onClose={close}
            />
          )}
        </section>
      </div>
    </>
  )
}

function IncidentDetailPanel({
  incident,
  onClassify,
  onAssign,
  onAction,
  onClose,
}: {
  incident: Incident
  onClassify: (id: string, classification: string) => void
  onAssign: (id: string, owner: string) => void
  onAction: (id: string, action: string) => void
  onClose: (id: string, outcome: string) => void
}) {
  const [ownerInput, setOwnerInput] = useState('')
  const [actionInput, setActionInput] = useState('')
  const [outcomeInput, setOutcomeInput] = useState('')

  return (
    <div>
      <div className="detail-header">
        <h2>Incident</h2>
        <span className={`risk-badge risk-${incident.risk_level}`}>
          {incident.risk_level === 'conflict' ? 'CONFLICT' : 'CAUTION'}
        </span>
        <span className="incident-state">{incident.state}</span>
      </div>

      <dl className="detail-meta">
        <div><dt>Junction</dt><dd>{incident.junction_id}</dd></div>
        <div><dt>Camera</dt><dd>{incident.camera_id}</dd></div>
        <div><dt>Risk level</dt><dd>{incident.risk_level}</dd></div>
        <div><dt>Display ACK</dt><dd>{incident.ack_status}</dd></div>
        <div><dt>Classification</dt><dd>{incident.classification || '—'}</dd></div>
        <div><dt>Owner</dt><dd>{incident.owner || '—'}</dd></div>
        <div><dt>Created</dt><dd>{new Date(incident.created_at).toLocaleString()}</dd></div>
        <div><dt>Outcome</dt><dd>{incident.outcome || '—'}</dd></div>
      </dl>

      {incident.snapshot?.reasons && (
        <div className="detail-section">
          <h3>Reasons</h3>
          <ul className="reasons">
            {incident.snapshot.reasons.map((r, i) => <li key={i}>{r}</li>)}
          </ul>
        </div>
      )}

      {incident.state === 'open' && (
        <>
          <div className="detail-section">
            <h3>Classify</h3>
            <div className="classify-buttons">
              {CLASSIFICATIONS.map((c) => (
                <button
                  key={c.value}
                  className={incident.classification === c.value ? 'btn active' : 'btn'}
                  onClick={() => onClassify(incident.incident_id, c.value)}
                >
                  {c.label}
                </button>
              ))}
            </div>
          </div>

          <div className="detail-section">
            <h3>Assign owner</h3>
            <div className="inline-form">
              <input type="text" aria-label="Incident owner" value={ownerInput} onChange={(e) => setOwnerInput(e.target.value)} placeholder="owner name" />
              <button onClick={() => ownerInput && onAssign(incident.incident_id, ownerInput)} disabled={!ownerInput} className="btn">Assign</button>
            </div>
          </div>

          <div className="detail-section">
            <h3>Record action</h3>
            <div className="inline-form">
              <input type="text" value={actionInput} onChange={(e) => setActionInput(e.target.value)} placeholder="describe the action taken" />
              <button onClick={() => actionInput && onAction(incident.incident_id, actionInput)} disabled={!actionInput} className="btn">Add</button>
            </div>
          </div>

          <div className="detail-section">
            <h3>Close incident</h3>
            <div className="inline-form">
              <input type="text" value={outcomeInput} onChange={(e) => setOutcomeInput(e.target.value)} placeholder="outcome summary" />
              <button onClick={() => outcomeInput && onClose(incident.incident_id, outcomeInput)} disabled={!outcomeInput} className="btn btn-close">Close</button>
            </div>
          </div>
        </>
      )}

      <div className="detail-section">
        <h3>Audit trail</h3>
        <ol className="audit-trail">
          {incident.audit_trail.map((e) => (
            <li key={e.id}>
              <span className="audit-type">{e.event_type}</span>
              <span className="audit-time">{new Date(e.recorded_at).toLocaleString()}</span>
              {e.actor && <span className="audit-actor">{e.actor}</span>}
              <span className="audit-detail">{e.detail}</span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  )
}
