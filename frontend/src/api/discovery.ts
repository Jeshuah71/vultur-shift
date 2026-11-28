import { request } from './client'
import type { EnvironmentPage, FeaturePage, ProjectSummary } from '../types/api'

export function getProjects(): Promise<ProjectSummary[]> {
  return request('/api/projects')
}

export function getEnvironments(projectId: number, page = 1): Promise<EnvironmentPage> {
  return request('/api/environments', { query: { project_id: projectId, page } })
}

export function getFeatures(
  projectId: number,
  environmentId: number,
  page = 1,
): Promise<FeaturePage> {
  return request('/api/features', {
    query: { project_id: projectId, environment_id: environmentId, page },
  })
}
