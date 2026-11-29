import { useId, useState } from 'react'
import { Menu, X } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { modules } from './modules'
import styles from './Sidebar.module.css'

/**
 * NavLink (rather than Link) exposes the currently active route via a
 * render-prop-style className callback, so the sidebar can highlight the
 * active module without manually comparing the current path.
 */
export function Sidebar() {
  const [open, setOpen] = useState(false)
  const id = useId()
  return (
    <nav className={styles.sidebar} aria-label="Product modules">
      <div className={styles.wordmark}>
        <span className={styles.wordmarkPrimary}>Vultur</span>
        <span className={styles.wordmarkSecondary}>Shift</span>
        <span className={styles.tagline}>Don&apos;t just test the state. Test the journey.</span>
      </div>
      <button className={styles.toggle} type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen(value => !value)}>{open ? <X size={18} aria-hidden="true"/> : <Menu size={18} aria-hidden="true"/>} Modules</button>
      <div id={id} className={`${styles.nav} ${open ? styles.navOpen : ''}`} onKeyDown={event => { if (event.key === 'Escape') { setOpen(false); (document.getElementById(id)?.previousElementSibling as HTMLButtonElement | null)?.focus() } }}>
        {modules.map((mod) => (
          <NavLink
            key={mod.id}
            to={mod.path}
            onClick={() => setOpen(false)}
            aria-label={mod.label}
            title={mod.label}
            end={mod.path === '/'}
            className={({ isActive }) =>
              [styles.link, isActive ? styles.linkActive : '', mod.available ? '' : styles.unavailable]
                .filter(Boolean)
                .join(' ')
            }
          >
            <mod.icon size={16} aria-hidden="true" />
            <span>{mod.label}</span>
            {!mod.available && <span className={styles.badge}>Soon</span>}
          </NavLink>
        ))}
      </div>
    </nav>
  )
}
