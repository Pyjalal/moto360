import { LiveIntelligence } from './LiveIntelligence'
import { JunctionStudio } from './JunctionStudio'
import { RoadsideDisplay } from './RoadsideDisplay'
import { OperatorWorkflow } from './OperatorWorkflow'
import { ConnectivityDashboard } from './ConnectivityDashboard'

const workspaces = [
  { path: '/', name: 'Live Intelligence', description: 'Monitor camera observations and conflict decisions.' },
  { path: '/sites', name: 'Sites', description: 'Prepare camera coverage and junction calibration.' },
  { path: '/safety-lab', name: 'Safety Lab', description: 'Review scenarios and compare interventions.' },
  { path: '/insights', name: 'Insights', description: 'Assess risk and system performance.' },
  { path: '/connectivity', name: 'Connectivity', description: 'Inspect warning delivery and roadside displays.' },
]

export function App() {
  const path = window.location.pathname
  const workspace = workspaces.find((item) => item.path === path)
  const isRoadsideDisplay = path === '/roadside-display'
  const isIncidents = path === '/incidents'
  return <div className="layout">
    <header><a className="brand" href="/">MOTO360 <span>Junction safety</span></a></header>
    <nav aria-label="Workspaces">{workspaces.map((item) => <a key={item.path} href={item.path} aria-current={workspace?.path === item.path ? 'page' : undefined}>{item.name}</a>)}</nav>
    <main>
      {isRoadsideDisplay ? <RoadsideDisplay /> : isIncidents ? <OperatorWorkflow /> : workspace ? (
        workspace.path === '/' ? <LiveIntelligence /> : workspace.path === '/sites' ? <JunctionStudio /> : workspace.path === '/connectivity' ? <ConnectivityDashboard /> : <><p className="eyebrow">Workspace</p><h1>{workspace.name}</h1><p>{workspace.description}</p><section className="notice" aria-label="System status"><strong>SYSTEM UNAVAILABLE</strong><p>This workspace is not implemented yet. No camera monitoring or warnings are active.</p></section></>
      ) : <><h1>Page not found</h1><p>Choose a workspace from the navigation.</p></>}
    </main>
  </div>
}
