import { afterEach, describe, expect, it, vi } from 'vitest'
import { getCompatibility } from './compatibility'

const legacy = {
  scope: 'read_only_discovery', project_id: 1, environment_id: 1, target_id: null,
  read_status: 'verified', version: { value: null, status: 'untested', reason: 'no_verified_version_contract' },
  capabilities: [{ capability: 'configuration_write', status: 'untested', reason: 'not_probed_read_only' }],
}
afterEach(() => vi.unstubAllGlobals())
describe('Compatibility response integration', () => {
  it('preserves responses from older backends without integration boundaries', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify(legacy))))
    const result = await getCompatibility(1, 1)
    expect(result.integration).toBeUndefined()
    expect(result.capabilities).toEqual(legacy.capabilities)
  })
  it('retains additive live safety boundaries and bounded-read reasons', async () => {
    const integration = {
      authenticated_discovery: 'verified', controlled_execution: 'separate_opt_in_laboratory',
      typed_configuration: 'boolean_integer_string_null_controlled_only',
      sdk_read_only: 'unverified_for_selected_environment', identity_evaluation: 'unverified_for_selected_environment',
      segment_evaluation: 'unverified_for_selected_environment', multivariate_evaluation: 'unverified_for_selected_environment',
      atomic_write: 'no_verified_contract', trusted_target_identity: 'not_established_by_registration',
      restart_rebinding: 'not_automatically_authorized', live_restoration: 'unverified', ready_for_live_execution: false,
    }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ ...legacy, integration,
      capabilities: [{ capability: 'connection', status: 'failed', reason: 'response_too_large' }],
    }))))
    const result = await getCompatibility(1, 1)
    expect(result.integration?.ready_for_live_execution).toBe(false)
    expect(result.integration?.authenticated_discovery).toBe('verified')
    expect(result.capabilities[0]?.reason).toBe('response_too_large')
  })
})
