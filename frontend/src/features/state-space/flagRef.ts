/**
 * A flag selected for exploration, independent of how it was added. The
 * backend's F05-F09 models only ever carry a numeric flag_id (see
 * ConfigurationState in src/types/stateSpace.ts) — this local, UI-only type
 * pairs that id with a human-readable label so the rest of the page doesn't
 * have to re-fetch or guess a name for every rendered flag_id.
 */
export interface FlagRef {
  id: number
  name: string
  source: 'discovered' | 'manual'
}

export function flagLabel(flags: readonly FlagRef[], flagId: number): string {
  return flags.find((flag) => flag.id === flagId)?.name ?? `flag ${flagId}`
}
