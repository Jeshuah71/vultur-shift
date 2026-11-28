import { request } from './client'
import type { CompatibilityReport } from '../types/api'

export function getCompatibility(
  projectId: number,
  environmentId: number,
  targetId?: string,
): Promise<CompatibilityReport> {
  return request('/api/compatibility', {
    query: { project_id: projectId, environment_id: environmentId, target_id: targetId },
  })
}
