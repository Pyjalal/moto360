import type { ReactElement, ReactNode } from 'react'

export type StateKind = 'empty' | 'loading' | 'unavailable' | 'error'

const DEFAULT_TITLES: Record<StateKind, string> = {
  empty: 'Nothing to show yet',
  loading: 'Loading…',
  unavailable: 'SYSTEM UNAVAILABLE',
  error: 'Something went wrong',
}

function StateIcon({ kind }: { kind: Exclude<StateKind, 'loading'> }): ReactElement {
  const common = { viewBox: '0 0 48 48', width: 40, height: 40, fill: 'none', stroke: 'currentColor', strokeWidth: 2.5, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const }
  if (kind === 'unavailable') {
    return (
      <svg {...common} aria-hidden="true">
        <circle cx="24" cy="24" r="17" />
        <line x1="12.5" y1="11.5" x2="36.5" y2="36.5" />
      </svg>
    )
  }
  if (kind === 'error') {
    return (
      <svg {...common} aria-hidden="true">
        <path d="M24 6 44 41 H4 Z" />
        <line x1="24" y1="19" x2="24" y2="29" />
        <line x1="24" y1="34" x2="24" y2="35" />
      </svg>
    )
  }
  return (
    <svg {...common} aria-hidden="true">
      <rect x="7" y="7" width="34" height="34" rx="4" strokeDasharray="5 4" />
    </svg>
  )
}

interface StatePanelProps {
  kind: StateKind
  /** Overrides the default title for this kind. */
  title?: string
  /** Render the title as a heading (use on pages where it is the page's main heading). */
  headingLevel?: 1 | 2
  /** Explanation shown under the title. */
  description?: ReactNode
  /** Optional call to action, e.g. a retry button. */
  action?: ReactNode
  /** Tighter layout for use inside a panel. */
  compact?: boolean
}

/**
 * Shared panel for the explicit empty / loading / unavailable / error states.
 * Every page uses this so "fail visible" always looks the same.
 */
export function StatePanel({ kind, title, headingLevel, description, action, compact }: StatePanelProps) {
  const Title = headingLevel === 1 ? 'h1' : headingLevel === 2 ? 'h2' : 'p'
  return (
    <div
      className={`state-panel state-${kind}${compact ? ' state-compact' : ''}`}
      role={kind === 'loading' ? 'status' : undefined}
    >
      <span className="state-icon" aria-hidden="true">
        {kind === 'loading' ? <span className="spinner" /> : <StateIcon kind={kind} />}
      </span>
      <div className="state-body">
        <Title className="state-title">{title ?? DEFAULT_TITLES[kind]}</Title>
        {description ? <div className="state-text">{description}</div> : null}
        {action ? <div className="state-action">{action}</div> : null}
      </div>
    </div>
  )
}
