import { request } from './client'
import type { ConnectionResult } from '../types/api'

export function getHealth(): Promise<{ status: string }> {
  return request('/health')
}

export function getConnection(): Promise<ConnectionResult> {
  return request('/api/connection')
}
