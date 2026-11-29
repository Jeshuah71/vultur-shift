import { MalformedResponseError, request } from './client'
export type ArtifactKind = 'replay' | 'minimization' | 'release_plan' | 'remote_config'
export interface ArtifactPage { ids: string[]; nextAfter: string | null }
const endpoint = '/api/evidence/artifacts'
const uuid = (value: unknown): value is string => typeof value === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)
export async function getArtifacts(kind: ArtifactKind, after?: string, signal?: AbortSignal): Promise<ArtifactPage> {
  const wire = await request<unknown>(endpoint, { query: { kind, limit: 20, after }, signal })
  if (!wire || typeof wire !== 'object' || Array.isArray(wire)) throw new MalformedResponseError(endpoint)
  const value = wire as Record<string, unknown>
  if (value.kind !== kind || !Array.isArray(value.identifiers) || value.identifiers.length > 20 || !value.identifiers.every(uuid) || (value.next_after !== null && !uuid(value.next_after))) throw new MalformedResponseError(endpoint)
  return { ids: value.identifiers, nextAfter: value.next_after }
}
