import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Info, Copy, Check } from 'lucide-react'
import styles from './Workspace.module.css'

export interface WorkspaceTab { id: string; label: string; content: ReactNode }
/** Panels remain mounted so changing views never resets forms or evidence. */
export function WorkspaceTabs({ label, tabs, value, onChange }: { label: string; tabs: WorkspaceTab[]; value: string; onChange: (id: string) => void }) {
  const prefix = useId()
  const tabList = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const list = tabList.current
    const selected = list?.querySelector<HTMLButtonElement>('[aria-selected="true"]')
    if (!list || !selected || !list.clientWidth) return
    const left = selected.offsetLeft, right = left + selected.offsetWidth
    if (left < list.scrollLeft) list.scrollLeft = left
    else if (right > list.scrollLeft + list.clientWidth) list.scrollLeft = right - list.clientWidth
  }, [value])
  function change(id: string) { onChange(id) }
  return <div className={styles.workspace}><div ref={tabList} role="tablist" aria-label={label} className={styles.tabs}>{tabs.map((tab, index) => <button type="button" role="tab" key={tab.id} id={`${prefix}-${tab.id}`} aria-controls={`${prefix}-panel-${tab.id}`} aria-selected={value === tab.id} tabIndex={value === tab.id ? 0 : -1} onClick={() => change(tab.id)} onKeyDown={event => {
    const next = event.key === 'ArrowRight' ? (index + 1) % tabs.length : event.key === 'ArrowLeft' ? (index - 1 + tabs.length) % tabs.length : event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 : null
    if (next !== null) { event.preventDefault(); change(tabs[next]!.id); event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[next]?.focus() }
  }}>{tab.label}</button>)}</div>{tabs.map(tab => <section key={tab.id} id={`${prefix}-panel-${tab.id}`} role="tabpanel" aria-labelledby={`${prefix}-${tab.id}`} hidden={value !== tab.id} tabIndex={0}>{tab.content}</section>)}</div>
}

/** Explicit disclosure works on keyboard and touch; safety-critical text stays inline. */
export function Help({ label, children }: { label: string; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const id = useId()
  return <div className={styles.help}><button type="button" aria-label={`About ${label}`} aria-expanded={open} aria-controls={id} onClick={() => setOpen(value => !value)} onKeyDown={event => { if (event.key === 'Escape') setOpen(false) }}><Info size={15} aria-hidden="true"/>{label}</button><div id={id} hidden={!open}>{children}</div></div>
}
export function Identifier({ value, label = 'Identifier' }: { value: string; label?: string }) {
  const [message, setMessage] = useState('')
  return <details className={styles.identifier}><summary><code>{value.length > 24 ? `${value.slice(0, 8)}…${value.slice(-8)}` : value}</code><span className={styles.srOnly}> — show complete {label}</span></summary><div><code>{value}</code><button type="button" aria-label={`Copy ${label}`} onClick={async () => { try { await navigator.clipboard.writeText(value); setMessage('Copied') } catch { setMessage('Select the identifier to copy manually.') } }}>{message === 'Copied' ? <Check size={14}/> : <Copy size={14}/>} Copy</button><span role="status">{message}</span></div></details>
}
export function ResultRegion({ label, identity, children }: { label: string; identity: unknown; children: ReactNode }) {
  const ref = useRef<HTMLElement>(null)
  const previous = useRef<unknown>(null)
  useEffect(() => {
    if (identity && previous.current !== identity) { ref.current?.focus({ preventScroll: true }); ref.current?.scrollIntoView?.({ block: 'start', behavior: 'auto' }) }
    previous.current = identity
  }, [identity])
  return <section ref={ref} tabIndex={-1} aria-label={label} className={styles.result}>{children}</section>
}
