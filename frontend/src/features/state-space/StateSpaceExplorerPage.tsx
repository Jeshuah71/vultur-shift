import { useMemo, useState } from 'react'
import { Card, ErrorState } from '../../components/ui'
import { MAX_CASES, type ConstraintSet } from '../../types/stateSpace'
import { ConfigurationGraph } from './components/ConfigurationGraph'
import { ConfigurationStateTable } from './components/ConfigurationStateTable'
import { ConstraintBuilder } from './components/ConstraintBuilder'
import { ConstraintResultSummary } from './components/ConstraintResultSummary'
import { FeatureFlagSelector } from './components/FeatureFlagSelector'
import { NodeDetailsPanel } from './components/NodeDetailsPanel'
import { PairwiseCoveragePanel } from './components/PairwiseCoveragePanel'
import { PreviewBanner } from './components/PreviewBanner'
import { TransitionSequencePanel } from './components/TransitionSequencePanel'
import type { FlagRef } from './flagRef'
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
 * F05-F09 (State Space Explorer) implementation preview.
 *
 * None of these features has a backend HTTP route yet (verified against
 * backend/app/main.py) — every number below is computed in this browser
 * tab by the pure functions in ./preview, which mirror the actual Python
 * algorithms' shape and limits but are not the backend's own code path.
 * See frontend/README.md for the exact proposed API contracts this page
 * is built to eventually call.
 */
export function StateSpaceExplorerPage() {
  const [activeTab, setActiveTab] = useState<TabId>('select')
  const [flags, setFlags] = useState<FlagRef[]>([])
  const [constraints, setConstraints] = useState<ConstraintSet>({ rules: [] })
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)
  const [initialStateId, setInitialStateId] = useState<string | null>(null)
  const [targetStateId, setTargetStateId] = useState<string | null>(null)

  const flagIds = useMemo(() => flags.map((flag) => flag.id), [flags])

  const derived = useMemo(() => {
    if (flagIds.length === 0) return null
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
  }, [flagIds, constraints])

  // Carry a selection forward only while it still exists in the current
  // (possibly constraint-filtered) graph, without discarding the user's
  // choice outright if they temporarily remove and re-add a flag.
  const validNodeId = (id: string | null) =>
    id && derived?.ok && derived.graph.nodes.has(id) ? id : null

  const effectiveSelected = validNodeId(selectedNodeId)
  const effectiveInitial = validNodeId(initialStateId)
  const effectiveTarget = validNodeId(targetStateId)

  return (
    <Card title="State Space Explorer">
      <PreviewBanner />
      <div className={styles.tabs} role="tablist" aria-label="State Space Explorer sections">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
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

      {activeTab !== 'select' && flags.length > 0 && derived && !derived.ok && (
        <ErrorState message={derived.message} />
      )}

      {activeTab === 'graph' && derived?.ok && (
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
      )}

      {activeTab === 'graph' && derived?.ok && (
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
      )}

      {activeTab === 'pairwise' && derived?.ok && (
        <PairwiseCoveragePanel result={derived.pairwiseResult} flags={flags} />
      )}

      {activeTab === 'constraints' && (
        <div className={styles.stack}>
          <ConstraintBuilder flags={flags} constraints={constraints} onChange={setConstraints} />
          {derived?.ok && <ConstraintResultSummary result={derived.constraintResult} />}
        </div>
      )}

      {activeTab === 'sequences' && derived?.ok && (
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
