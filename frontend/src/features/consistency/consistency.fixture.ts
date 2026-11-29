/** Test-only wire fixture. Never imported by product code or represented as recorded evidence. */
import type { ConsistencyReportWire } from '../../api/consistency'
export function consistencyFixture(): ConsistencyReportWire {
  const uncached = '11111111-1111-4111-8111-111111111111'
  const cached = '22222222-2222-4222-8222-222222222222'
  const baseline = [{ feature_id: 1001, feature_state_id: 2001, value: { kind: 'integer' as const, value: 1000 } }]
  const expected = [{ feature_id: 1001, feature_state_id: 2001, value: { kind: 'integer' as const, value: 2000 } }]
  return {
    report_id: '33333333-3333-4333-8333-333333333333', mutation_experiment_id: '44444444-4444-4444-8444-444444444444', target_id: '55555555-5555-4555-8555-555555555555', scope_fingerprint: 'a'.repeat(64),
    context: 'environment-default:controlled-scalar-v1', request: { feature: 'credit_limit', timeout_ms: 500, poll_ms: 10, max_polls: 64, instances: [{ name: 'uncached', ttl_ms: 0 }, { name: 'cached', ttl_ms: 80 }] },
    baseline, expected, control_outcome: 'matched', control_code: 'completed', acknowledgement: 'acknowledged', mutation_ack_elapsed_ms: 1,
    outcome: 'converged', stop_reason: 'converged', recovery: 'verified',
    timeline: [
      { after_ack_ms: 1, agreement: 'divergent', readings: [{ instance_id: uncached, name: 'uncached', after_ack_ms: 0.5, status: 'converged', configuration: expected, cache_hit: false, differing_feature_ids: [] }, { instance_id: cached, name: 'cached', after_ack_ms: 1, status: 'stale', configuration: baseline, cache_hit: true, differing_feature_ids: [1001] }] },
      { after_ack_ms: 90, agreement: 'converged', readings: [{ instance_id: uncached, name: 'uncached', after_ack_ms: 89, status: 'converged', configuration: expected, cache_hit: false, differing_feature_ids: [] }, { instance_id: cached, name: 'cached', after_ack_ms: 90, status: 'converged', configuration: expected, cache_hit: false, differing_feature_ids: [] }] },
    ],
    propagation: [{ instance_id: uncached, name: 'uncached', ttl_ms: 0, first_expected_ms: 0.5, stale_reads: 0, unavailable_reads: 0, late_reads: 0, censored: false }, { instance_id: cached, name: 'cached', ttl_ms: 80, first_expected_ms: 90, stale_reads: 1, unavailable_reads: 0, late_reads: 0, censored: false }],
    windows: [{ first_divergent_ms: 1, last_divergent_ms: 1, first_later_converged_ms: 90, first_later_agreement_ms: 90, ended_in: 'expected', censored: false, incomplete_observations: false }],
    mode: 'controlled_actual_ttl_cache', live_flagsmith_sdk: 'unverified', limitations: ['Test-only controlled evidence.'],
  }
}
