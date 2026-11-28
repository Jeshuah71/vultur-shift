import { NavLink, Outlet } from 'react-router-dom'
import styles from './ConnectionStudioLayout.module.css'

/**
 * Connection Studio bundles four related features (F01-F04) behind one
 * nested route. `end` on the first tab keeps it from matching every
 * sub-route — otherwise NavLink's prefix matching would mark "Instance
 * Connector" active while viewing "Environment Explorer" too.
 */
const tabs = [
  { to: '/connection-studio', label: 'Instance Connector', end: true },
  { to: '/connection-studio/environments', label: 'Environment Explorer', end: false },
  { to: '/connection-studio/targets', label: 'Target Registration', end: false },
  { to: '/connection-studio/compatibility', label: 'Compatibility Check', end: false },
]

export function ConnectionStudioLayout() {
  return (
    <div>
      <nav className={styles.tabs} aria-label="Connection Studio sections">
        {tabs.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            className={({ isActive }) => [styles.tab, isActive ? styles.tabActive : ''].filter(Boolean).join(' ')}
          >
            {tab.label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </div>
  )
}
