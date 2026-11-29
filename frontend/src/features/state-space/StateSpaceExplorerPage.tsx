import { useMemo, useState } from 'react'
import { Card, ErrorState } from '../../components/ui'
import { MAX_CASES, type ConstraintSet } from '../../types/stateSpace'
import { ConfigurationGraph } from './components/ConfigurationGraph'
import { ConfigurationStateTable } from './components/ConfigurationStateTable'
import { ConstraintBuilder } from './components/ConstraintBuilder'
import { ConstraintResultSummary } from './components/ConstraintResultSummary'
import { DataSourceToggle, type DataSource } from './components/DataSourceToggle'
import { FeatureFlagSelector } from './components/FeatureFlagSelector'
import { NodeDetailsPanel } from './components/NodeDetailsPanel'
import { PairwiseCoveragePanel } from './components/PairwiseCoveragePanel'
import { PreviewBanner } from './components/PreviewBanner'
import { TransitionSequencePanel } from './components/TransitionSequencePanel'
import type { FlagRef } from './flagRef'
import { LiveConstraintSection } from './live/LiveConstraintSection'
import { LivePairwiseSection } from './live/LivePairwiseSection'
import { LiveSequenceSection } from './live/LiveSequenceSection'
import { LiveStateGraphSection } from './live/LiveStateGraphSection'
import { evaluatePreviewConstraints } from './preview/constraints'
import { buildPreviewGraph } from './preview/graphBuilder'
import { generatePreviewPairwiseSuite } from './preview/pairwise'
import { StateSpaceValidationError } from './preview/stateGeneration'
import styles from './StateSpaceExplorerPage.module.css'

type TabId = 'select' | 'graph' | 'pairwise' | 'constraints' | 'sequences'

const TABS: Array<{ id: TabId; label: string }> = [
  { id: 'select', label: 'Feature Selection' },
  { id: 'graph', label: 'State Graph' },
  { id: 'pairwise', label: 'Pairwise Coverage' },
  { id: 'constraints', label: 'Constraints' },
  { id: 'sequences', label: 'Transition Sequences' },
]

/**
 * F05-F09 (State Space Explorer).
 *
 * All five now have real backend routes — POST /api/planning/{states,
 * graph,pairwise,constraints,sequences} (backend/app/planning_router.py) —
 * confirmed directly against the running backend, not just by reading
 * source. One page-level `dataSource` toggle controls all four
 * computing tabs (Graph/Pairwise/Constraints/Sequences) together, so the
 * same selected flags and the same constraint declaration are always used
 * by whichever mode is active — "maintain one consistent source of
 * selected flags and constraint declarations." "Local preview"
 * (./preview/) remains available as an explicit, user-chosen offline
 * fallback; it is never selected automatically, including after a live
 * request fails. See frontend/README.md for this integration's details.
 */
export function StateSpaceExplorerPage() {
  const [activeTab, setActiveTab] = useState<TabId>('select')
  const [flags, setFlags] = useState<FlagRef[]>([])
  const [constraints, setConstraints] = useState<ConstraintSet>({ rules: [] })
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)
  const [initialStateId, setInitialStateId] = useState<string | null>(null)
  const [targetStateId, setTargetStateId] = useState<string | null>(null)
  // Defaults to the real backend now that it implements F05-F09 — "replace
  // authoritative client-side generation with actual backend results when
  // connected." A failed request never flips this automatically; only the
  // user switching the toggle does (see DataSourceToggle.tsx). This one
  // toggle now governs all four computing tabs, not just the Graph tab.
  const [dataSource, setDataSource] = useState<DataSource>('live')

  const flagIds = useMemo(() => flags.map((flag) => flag.id), [flags])

  // The preview engine's own computation — only actually used for rendering
  // while dataSource === 'preview', but kept available regardless so
  // flipping the toggle back to preview never shows a stale/empty result.
  const derived = useMemo(() => {
    if (dataSource !== 'preview' || flagIds.length === 0) return null
    try {
      const constraintResult = evaluatePreviewConstraints(flagIds, constraints)
      const feasibleIds = constraintResult.feasibleStateIds
      const graph = buildPreviewGraph(flagIds, feasibleIds)
      const pairwiseResult = generatePreviewPairwiseSuite(flagIds, MAX_CASES, feasibleIds)
      return { ok: true as const, constraintResult, graph, pairwiseResult }
    } catch (error) {
      if (error instanceof StateSpaceValidationError) {
        return { ok: false as const, message: error.message }
      }
      throw error
    }
  }, [flagIds, constraints, dataSource])

  // Carry a selection forward only while it still exists in the current
  // preview graph, without discarding the user's choice outright if they
  // temporarily remove and re-add a flag. Live sections do their own
  // equivalent clamping against their own fetched graph (see
  // LiveStateGraphSection.tsx/LiveSequenceSection.tsx) since a live graph
  // isn't available at this level without fetching it unconditionally.
  const validPreviewNodeId = (id: string | null) =>
    id && derived?.ok && derived.graph.nodes.has(id) ? id : null

  const effectiveSelected = validPreviewNodeId(selectedNodeId)
  const effectiveInitial = validPreviewNodeId(initialStateId)
  const effectiveTarget = validPreviewNodeId(targetStateId)

  const isLive = dataSource === 'live'

  return (
    <Card title="State Space Explorer">
      {/* Live sections show their own LiveResultBanner; showing the
          simulated-data disclaimer at the same time would contradict it
          ("not generated by the backend algorithm" next to data that is). */}
      {!isLive && <PreviewBanner />}
      <div className={styles.tabs} role="tablist" aria-label="State Space Explorer sections">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            tabIndex={activeTab === tab.id ? 0 : -1}
            onKeyDown={(event) => {
              const index = TABS.findIndex((item) => item.id === tab.id)
              const next = event.key === 'ArrowRight' ? (index + 1) % TABS.length
                : event.key === 'ArrowLeft' ? (index + TABS.length - 1) % TABS.length
                  : event.key === 'Home' ? 0 : event.key === 'End' ? TABS.length - 1 : null
              if (next !== null) {
                event.preventDefault()
                const nextTab = TABS[next]
                if (!nextTab) return
                setActiveTab(nextTab.id)
                const buttons = event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('[role="tab"]')
                buttons?.[next]?.focus()
              }
            }}
            className={`${styles.tab} ${activeTab === tab.id ? styles.tabActive : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === 'select' && <FeatureFlagSelector selected={flags} onChange={setFlags} />}

      {activeTab !== 'select' && flags.length === 0 && (
        <p>Select at least one flag in the Feature Selection tab first.</p>
      )}

      {activeTab !== 'select' && flags.length > 0 && (
        <DataSourceToggle value={dataSource} onChange={setDataSource} />
      )}

      {/* Live tabs don't depend on the preview engine's `derived` computation
          at all, so a preview-side error is irrelevant while live is active. */}
      {activeTab !== 'select' && !isLive && flags.length > 0 && derived && !derived.ok && (
        <ErrorState message={derived.message} />
      )}

      {activeTab === 'graph' && flags.length > 0 && isLive && (
        <LiveStateGraphSection
          selectedStateId={selectedNodeId}
          onSelectNode={setSelectedNodeId}
          flagIds={flagIds}
          flags={flags}
          constraints={constraints}
          initialStateId={initialStateId}
          targetStateId={targetStateId}
          onSetInitial={setInitialStateId}
          onSetTarget={setTargetStateId}
        />
      )}

      {activeTab === 'graph' && !isLive && derived?.ok && (
        <>
          <div className={styles.layout}>
            <ConfigurationGraph
              graph={derived.graph}
              selectedStateId={effectiveSelected}
              initialStateId={effectiveInitial}
              targetStateId={effectiveTarget}
              onSelectNode={setSelectedNodeId}
            />
            <NodeDetailsPanel graph={derived.graph} flags={flags} selectedStateId={effectiveSelected} />
          </div>

          <div className={styles.stack} style={{ marginTop: '1.5rem' }}>
            <ConfigurationStateTable
              states={[...derived.graph.nodes.values()]}
              flags={flags}
              initialStateId={effectiveInitial}
              targetStateId={effectiveTarget}
              onSetInitial={setInitialStateId}
              onSetTarget={setTargetStateId}
            />
          </div>
        </>
      )}

      {activeTab === 'pairwise' && flags.length > 0 && isLive && (
        <LivePairwiseSection flagIds={flagIds} flags={flags} constraints={constraints} />
      )}

      {activeTab === 'pairwise' && !isLive && derived?.ok && (
        <PairwiseCoveragePanel result={derived.pairwiseResult} flags={flags} />
      )}

      {activeTab === 'constraints' && (
        <div className={styles.stack}>
          <ConstraintBuilder flags={flags} constraints={constraints} onChange={setConstraints} />
          {flags.length > 0 && isLive && (
            <LiveConstraintSection flagIds={flagIds} constraints={constraints} />
          )}
          {!isLive && derived?.ok && <ConstraintResultSummary result={derived.constraintResult} />}
        </div>
      )}

      {activeTab === 'sequences' && flags.length > 0 && isLive && (
        <LiveSequenceSection
          flagIds={flagIds}
          flags={flags}
          constraints={constraints}
          initialStateId={initialStateId}
          targetStateId={targetStateId}
        />
      )}

      {activeTab === 'sequences' && !isLive && derived?.ok && (
        <TransitionSequencePanel
          graph={derived.graph}
          flags={flags}
          initialStateId={effectiveInitial}
          targetStateId={effectiveTarget}
        />
      )}
    </Card>
  )
}
