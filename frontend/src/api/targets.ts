import { request } from './client'
import type { RegisteredTarget, TargetRegistrationRequest } from '../types/api'

export function getTargets(): Promise<RegisteredTarget[]> {
  return request('/api/targets')
}

export function getTarget(id: string): Promise<RegisteredTarget> {
  return request(`/api/targets/${id}`)
}

export function registerTarget(
  registration: TargetRegistrationRequest,
): Promise<RegisteredTarget> {
  return request('/api/targets', { method: 'POST', body: registration })
}
