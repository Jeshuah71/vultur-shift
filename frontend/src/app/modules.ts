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

/**
 * The ten product modules from docs/FEATURES.md (AGENTS assignment section
 * 6). Only Connection Studio has implemented pages in this milestone; every
 * other module renders a visible "under development" placeholder instead of
 * a broken route, so the full navigation structure is demonstrable without
 * pretending unfinished features exist.
 */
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
  { id: 'state-space-explorer', label: 'State Space Explorer', path: '/state-space-explorer', icon: GitBranch, available: false },
  { id: 'transition-intelligence', label: 'Transition Intelligence', path: '/transition-intelligence', icon: Network, available: false },
  { id: 'experiment-runner', label: 'Experiment Runner', path: '/experiment-runner', icon: FlaskConical, available: false },
  { id: 'fault-intelligence', label: 'Fault Intelligence', path: '/fault-intelligence', icon: Bug, available: false },
  { id: 'safe-path-discovery', label: 'Safe Path Discovery', path: '/safe-path-discovery', icon: Route, available: false },
  { id: 'distributed-consistency', label: 'Distributed Consistency', path: '/distributed-consistency', icon: Network, available: false },
  { id: 'safety-and-recovery', label: 'Safety and Recovery', path: '/safety-and-recovery', icon: ShieldCheck, available: false },
  { id: 'visualization-and-analytics', label: 'Visualization and Analytics', path: '/visualization-and-analytics', icon: LineChart, available: false },
  { id: 'developer-ecosystem', label: 'Developer Ecosystem', path: '/developer-ecosystem', icon: Terminal, available: false },
]
