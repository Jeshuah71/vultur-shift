import { Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Button, ErrorState, Input } from '../../../components/ui'
import { MAX_CONDITIONS_PER_RULE, MAX_CONSTRAINTS, type ConstraintSet } from '../../../types/stateSpace'
import type { FlagRef } from '../flagRef'
import styles from './ConstraintBuilder.module.css'

interface ConstraintBuilderProps {
  flags: readonly FlagRef[]
  constraints: ConstraintSet
  onChange: (constraints: ConstraintSet) => void
}

const RULE_ID_PATTERN = /^[A-Za-z0-9_-]+$/

/**
 * Builds F08 ForbiddenCombination rules (backend/app/constraint_models.py):
 * a rule is violated only when EVERY one of its conditions matches — i.e.
 * this is a bounded declarative "forbid this exact conjunction", not a
 * general expression language. "A implies B" becomes forbid(A=true, B=false);
 * mutual exclusion becomes forbid(A=true, B=true) — the same encoding the
 * backend's own docstring describes.
 */
export function ConstraintBuilder({ flags, constraints, onChange }: ConstraintBuilderProps) {
  const [ruleId, setRuleId] = useState('')
  const [draftValues, setDraftValues] = useState<Map<number, boolean>>(new Map())
  const [error, setError] = useState<string | null>(null)

  function toggleCondition(flagId: number, included: boolean) {
    const next = new Map(draftValues)
    if (included) next.set(flagId, next.get(flagId) ?? true)
    else next.delete(flagId)
    setDraftValues(next)
  }

  function setConditionValue(flagId: number, value: boolean) {
    const next = new Map(draftValues)
    next.set(flagId, value)
    setDraftValues(next)
  }

  function handleAddRule(event: FormEvent) {
    event.preventDefault()
    setError(null)

    if (!RULE_ID_PATTERN.test(ruleId)) {
      setError('Rule id must use only letters, digits, underscore or hyphen.')
      return
    }
    if (constraints.rules.some((rule) => rule.ruleId === ruleId)) {
      setError('Rule ids must be unique.')
      return
    }
    if (constraints.rules.length >= MAX_CONSTRAINTS) {
      setError(`Cannot exceed ${MAX_CONSTRAINTS} rules.`)
      return
    }
    if (draftValues.size === 0) {
      setError('A rule needs at least one condition.')
      return
    }
    if (draftValues.size > MAX_CONDITIONS_PER_RULE) {
      setError(`A rule cannot exceed ${MAX_CONDITIONS_PER_RULE} conditions.`)
      return
    }

    onChange({
      rules: [
        ...constraints.rules,
        {
          ruleId,
          kind: 'forbid',
          conditions: [...draftValues.entries()].map(([flagId, value]) => ({ flagId, value })),
        },
      ],
    })
    setRuleId('')
    setDraftValues(new Map())
  }

  function removeRule(ruleIdToRemove: string) {
    onChange({ rules: constraints.rules.filter((rule) => rule.ruleId !== ruleIdToRemove) })
  }

  if (flags.length === 0) {
    return <p>Select at least one flag above before declaring constraints.</p>
  }

  return (
    <div>
      <div className={styles.ruleList}>
        {constraints.rules.length === 0 && <p>No constraints declared — every generated state is feasible.</p>}
        {constraints.rules.map((rule) => (
          <div key={rule.ruleId} className={styles.rule}>
            <span>
              <strong>{rule.ruleId}</strong>: forbid{' '}
              {rule.conditions
                .map((condition) => {
                  const flag = flags.find((f) => f.id === condition.flagId)
                  return `${flag?.name ?? condition.flagId}=${condition.value ? 'on' : 'off'}`
                })
                .join(' AND ')}
            </span>
            <Button variant="ghost" onClick={() => removeRule(rule.ruleId)} aria-label={`Remove rule ${rule.ruleId}`}>
              <Trash2 size={14} aria-hidden="true" />
            </Button>
          </div>
        ))}
      </div>

      <form onSubmit={handleAddRule}>
        <div className={styles.conditionGrid}>
          {flags.map((flag) => {
            const included = draftValues.has(flag.id)
            return (
              <label key={flag.id} className={styles.conditionRow}>
                <input
                  type="checkbox"
                  checked={included}
                  onChange={(event) => toggleCondition(flag.id, event.target.checked)}
                />
                {flag.name}
                <select
                  className={styles.select}
                  disabled={!included}
                  value={included ? String(draftValues.get(flag.id)) : 'true'}
                  onChange={(event) => setConditionValue(flag.id, event.target.value === 'true')}
                >
                  <option value="true">on</option>
                  <option value="false">off</option>
                </select>
              </label>
            )
          })}
        </div>

        <div className={styles.formRow}>
          <Input
            label="Rule id"
            value={ruleId}
            onChange={(event) => setRuleId(event.target.value)}
            maxLength={64}
            hint="Letters, digits, underscore or hyphen"
          />
          <Button type="submit">Add forbid rule</Button>
        </div>
        {error && <ErrorState message={error} />}
      </form>
    </div>
  )
}
