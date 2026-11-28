import type { ModuleDefinition } from '../../app/modules'
import { Card } from '../../components/ui'

interface PlaceholderPageProps {
  module: ModuleDefinition
}

/**
 * Explicit "under development" placeholder for the nine modules this
 * milestone does not implement. The assignment is clear that building a page
 * must never be presented as completing the underlying feature (F05–F40);
 * this component exists so navigating to those modules is honest about
 * their status rather than 404ing or silently rendering nothing.
 */
export function PlaceholderPage({ module }: PlaceholderPageProps) {
  return (
    <Card title={module.label}>
      <p>
        This module is not implemented yet. It is reserved navigation space for upcoming work
        described in <code>docs/FEATURES.md</code>.
      </p>
    </Card>
  )
}
