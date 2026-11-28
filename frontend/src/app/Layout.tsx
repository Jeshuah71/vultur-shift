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
      <Sidebar />
      <div className={styles.main}>
        <Topbar />
        <main className={styles.content}>
          <Outlet />
        </main>
      </div>
    </div>
  )
}
