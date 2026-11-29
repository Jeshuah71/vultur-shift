import { useId, useState } from 'react'
import { getArtifacts, type ArtifactKind } from '../../api/artifacts'
import { useAsync } from '../../api/useAsync'
import { Button, EmptyState, ErrorState } from '../../components/ui'
import { Identifier } from '../../components/workspace/Workspace'
import styles from './Intelligence.module.css'
export function ArtifactPicker({ kind, selected, onSelect, disabled = false }: { kind: ArtifactKind; selected: string; onSelect: (id: string) => void; disabled?: boolean }) {
  const [after, setAfter] = useState<string | undefined>()
  const page = useAsync(signal => getArtifacts(kind, after, signal), [kind, after])
  const name = useId()
  return <section aria-label="Persisted report index"><p>Recorded {kind.replaceAll('_', ' ')} report IDs, at most 20 per page. Selection is passive; use Open to load evidence.</p>{page.status === 'loading' && <p role="status">Loading report identifiers…</p>}{page.status === 'error' && <ErrorState message={page.message} onRetry={page.reload}/>} {page.status === 'success' && <>{!page.data.ids.length && <EmptyState title="No recorded reports on this page"/>}<ul>{page.data.ids.map(id => <li key={id}><label className={styles.row}><input type="radio" name={name} disabled={disabled} checked={selected === id} onChange={() => onSelect(id)}/>Select report {id.slice(0, 8)}</label><Identifier value={id} label="report ID"/></li>)}</ul><div className={styles.row}><Button variant="secondary" disabled={!after || disabled} onClick={() => setAfter(undefined)}>First report page</Button><Button variant="secondary" disabled={!page.data.nextAfter || disabled} onClick={() => setAfter(page.data.nextAfter ?? undefined)}>Next report page</Button><Button variant="ghost" disabled={disabled} onClick={page.reload}>Refresh report index</Button></div></>}</section>
}
