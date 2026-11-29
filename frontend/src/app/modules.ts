import {
  Bug,
  Cable,
  FlaskConical,
  GitBranch,
  LayoutDashboard,
  LineChart,
  Network,
  Route,
  ShieldCheck,
  Terminal,
  type LucideIcon,
} from 'lucide-react'

/** Navigation availability describes a UI surface, not feature acceptance or execution authorization. */
export interface ModuleDefinition {
  id: string
  label: string
  path: string
  icon: LucideIcon
  available: boolean
}

export const modules: ModuleDefinition[] = [
  { id: 'overview', label: 'Overview', path: '/', icon: LayoutDashboard, available: true },
  { id: 'connection-studio', label: 'Connection Studio', path: '/connection-studio', icon: Cable, available: true },
  { id: 'state-space-explorer', label: 'State Space Explorer', path: '/state-space-explorer', icon: GitBranch, available: true },
  { id: 'transition-intelligence', label: 'Transition Intelligence', path: '/transition-intelligence', icon: Network, available: true },
  { id: 'experiment-runner', label: 'Experiment Lab', path: '/experiment-runner', icon: FlaskConical, available: true },
  { id: 'fault-intelligence', label: 'Fault Intelligence', path: '/fault-intelligence', icon: Bug, available: true },
  { id: 'safe-path-discovery', label: 'Safe Path Discovery', path: '/safe-path-discovery', icon: Route, available: true },
  { id: 'distributed-consistency', label: 'Distributed Consistency', path: '/distributed-consistency', icon: Network, available: true },
  { id: 'safety-and-recovery', label: 'Safety and Recovery', path: '/safety-and-recovery', icon: ShieldCheck, available: true },
  { id: 'visualization-and-analytics', label: 'Visualization and Analytics', path: '/visualization-and-analytics', icon: LineChart, available: true },
  { id: 'developer-ecosystem', label: 'Developer Ecosystem', path: '/developer-ecosystem', icon: Terminal, available: true },
]
