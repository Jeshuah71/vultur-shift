import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'
import styles from './Layout.module.css'

/**
 * The application shell: sidebar + top bar are rendered once and persist
 * across navigation; `<Outlet />` is where React Router swaps in whichever
 * page matches the current route. This avoids remounting navigation chrome
 * (and re-running its effects, like the health check) on every page change.
 */
export function Layout() {
  return (
    <div className={styles.shell}>
      <a className={styles.skip} href="#main-content">Skip to content</a>
      <Sidebar />
      <div className={styles.main}>
        <Topbar />
        <main id="main-content" tabIndex={-1} className={styles.content}>
          <Outlet />
        </main>
      </div>
    </div>
  )
}
