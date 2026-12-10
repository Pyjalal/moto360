import { LiveIntelligence } from './LiveIntelligence'
import { JunctionStudio } from './JunctionStudio'
import { RoadsideDisplay } from './RoadsideDisplay'
import { OperatorWorkflow } from './OperatorWorkflow'
import { ConnectivityDashboard } from './ConnectivityDashboard'
import { PageHeader } from './PageHeader'
import { StatePanel } from './StatePanel'
import { SystemStatusPill } from './SystemStatus'
import { ScenarioLab } from './ScenarioLab'
import { Insights } from './Insights'

const workspaces = [
  { path: '/', code: 'Workspace 01 · M01 + M02', name: 'Live Intelligence', description: 'Monitor camera observations and conflict decisions.' },
  { path: '/sites', code: 'Workspace 02 · M03', name: 'Sites', description: 'Prepare camera coverage and junction calibration.' },
  { path: '/safety-lab', code: 'Workspace 03 · M04 + M06', name: 'Safety Lab', description: 'Run simulated encounters through the live engine.' },
  { path: '/insights', code: 'Workspace 04 · M05', name: 'Insights', description: 'Assess risk and system performance.' },
  { path: '/connectivity', code: 'Workspace 05 · M07 + M08', name: 'Connectivity', description: 'Inspect warning delivery and roadside displays.' },
]

/** Secondary routes that belong to a workspace but are not one of the five workspaces. */
const tools = [
  { path: '/incidents', name: 'Operator Workflow' },
  { path: '/roadside-display', name: 'Roadside Display' },
]

const normalise = (path: string) => (path.length > 1 ? path.replace(/\/+$/, '') : path)

export function App() {
  const path = normalise(window.location.pathname)

  // The roadside display is a full-screen sign: it gets no app shell.
  if (path === '/roadside-display') return <RoadsideDisplay />

  const workspace = workspaces.find((item) => item.path === path)
  const isIncidents = path === '/incidents'

  return (
    <div className="layout">
      <aside className="sidebar">
        <a className="brand" href="/">MOTO360 <span>Junction safety</span></a>

        <nav aria-label="Workspaces">
          <ul className="nav-list">
            {workspaces.map((item, index) => (
              <li key={item.path}>
                <a
                  className="nav-link"
                  href={item.path}
                  aria-current={workspace?.path === item.path ? 'page' : undefined}
                >
                  <span className="nav-index" aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>
                  {item.name}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <nav aria-label="Tools">
          <p className="nav-group-title">Tools</p>
          <ul className="nav-list">
            {tools.map((item) => (
              <li key={item.path}>
                <a
                  className="nav-link"
                  href={item.path}
                  aria-current={path === item.path ? 'page' : undefined}
                >
                  <span className="nav-index" aria-hidden="true">•</span>
                  {item.name}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="sidebar-footer">
          <SystemStatusPill />
        </div>
      </aside>

      <main className="content">
        {isIncidents ? <OperatorWorkflow /> : workspace ? (
          workspace.path === '/' ? <LiveIntelligence /> : workspace.path === '/sites' ? <JunctionStudio /> : workspace.path === '/connectivity' ? <ConnectivityDashboard /> : workspace.path === '/safety-lab' ? <ScenarioLab /> : workspace.path === '/insights' ? <Insights /> : (
            <>
              <PageHeader code={workspace.code} title={workspace.name} description={workspace.description} />
              <StatePanel kind="unavailable" description="This workspace is not implemented yet. No camera monitoring or warnings are active." />
            </>
          )
        ) : (
          <>
            <StatePanel kind="empty" title="Page not found" headingLevel={1} description={<>The page <code>{path}</code> does not exist. Choose a workspace from the navigation.</>} action={<a className="btn btn-primary" href="/">Open Live Intelligence</a>} />
          </>
        )}
      </main>
    </div>
  )
}
