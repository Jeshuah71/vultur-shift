import { useState } from 'react'
import { Badge, Button, Card } from '../../components/ui'
import { Help, WorkspaceTabs } from '../../components/workspace/Workspace'
import styles from './DeveloperToolsPage.module.css'

const python = 'PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli'
const commands = {
  cli: `${python} --help\n${python} capabilities\n${python} history --limit 10\n${python} result EXPERIMENT_UUID`,
  yaml: `${python} yaml-check examples/scenarios/bank-schema-first.yaml\n${python} yaml-template bank-schema-first > /private/tmp/my-bank.yaml\n${python} yaml-check /private/tmp/my-bank.yaml --registered\n${python} run --file /private/tmp/my-bank.yaml`,
  gate: `sh scripts/local_quality_gate.sh\n# Explicit controlled execution in a NEW private directory:\nsh scripts/controlled_release_gate.sh /private/tmp/vultur-ci-safe schema-first > /private/tmp/result.json\n${python} gate /private/tmp/result.json --policy examples/ci/gate-policy.json`,
  mcp: `{
  "mcpServers": {
    "vultur-shift": {
      "command": "/ABSOLUTE/vultur-shift/backend/.venv/bin/python",
      "args": ["-B", "-m", "app.mcp_server", "--database", "/PRIVATE/LAB/experiments.sqlite3"],
      "env": {"PYTHONPATH": "/ABSOLUTE/vultur-shift/backend"}
    }
  }
}`,
}

function CopyCode({ text, label }: { text: string; label: string }) {
  const [message, setMessage] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setMessage('Copied')
    } catch {
      setMessage('Clipboard unavailable. Select and copy the text below.')
    }
  }
  return <div><Button variant="secondary" onClick={() => void copy()}>Copy {label}</Button>{' '}<span role="status">{message}</span><pre className={styles.code}><code>{text}</code></pre></div>
}

export function DeveloperToolsPage() {
  const [tab, setTab] = useState('cli')
  return <div className={styles.page}>
    <header><h1>Developer Tools</h1><p>Use the same local evidence from a terminal, YAML scenario, release gate or read-only assistant. Commands run from the repository root; copying never executes them.</p></header>
    <WorkspaceTabs label="Developer workflows" value={tab} onChange={setTab} tabs={[
      { id: 'cli', label: 'CLI', content: <Card title="Command-line interface"><Badge tone="neutral">Verified locally in backend scope</Badge><p>The CLI calls fixed loopback APIs on port 8002. Start the opt-in controlled lab separately when execution is needed. History inspection does not authorize a run.</p><CopyCode text={commands.cli} label="CLI commands" /><p>Exit codes: 0 success; 1 failed experiment or gate; 2 invalid input; 3 uncertain or incomplete; 4 unavailable or required live integration unverified. A reproduced failure is not release approval.</p></Card> },
      { id: 'yaml', label: 'YAML scenarios', content: <Card title="YAML scenarios"><p>Safe YAML uses the shared scenario schema. Complete declarations are in <code>examples/scenarios/</code>. The example UUID is not a trusted registration; obtain the current template before execution. Modified declarations are refused by the fixed controlled runner.</p><CopyCode text={commands.yaml} label="YAML commands" /><p>Validation is separate from authorization and experimental safety. No anchors, aliases, custom tags or executable expressions are supported.</p></Card> },
      { id: 'gate', label: 'CI/CD gates', content: <Card title="Local release gates"><Badge tone="neutral">Local pipeline verified</Badge>{' '}<Badge tone="warning">Hosted CI unverified</Badge><p>Gates require passing business evidence, confirmed transitions and verified restoration. Unknown evidence fails closed. Exports and gates do not deploy or change Flagsmith configuration.</p><CopyCode text={commands.gate} label="gate commands" /><p>The portable pipeline is <code>examples/ci/pipeline.sh</code>. The optional self-hosted Actions example is documentation, not an installed workflow. No hosted minutes are required.</p></Card> },
      { id: 'mcp', label: 'MCP server', content: <Card title="Read-only MCP server"><Badge tone="neutral">Local stdio verified</Badge>{' '}<Badge tone="passed">Codex interoperability verified</Badge><Help label="MCP and stdio">Model Context Protocol exposes structured read-only tools to a compatible client. Stdio means the client launches a local process and exchanges messages through standard input/output. Codex interoperability is verified with codex --no-daemon: all five tools were discovered and invoked against recorded evidence. Other external clients remain unverified.</Help><p>User-observed Codex verification retrieved 16 experiments, banking invariant failures despite successful HTTP responses, verified restoration and application reset, and a complete-rerun validated path with activation order 2 → 1 → 3 → 4 → 5 → 6. Invalid arguments were rejected with JSON-RPC -32602. Other external MCP clients remain unverified.</p><p>Codex uses private TOML configuration managed by <code>codex mcp add</code>; the JSON below is a generic client example. Keep personal client configuration outside this repository.</p><p>Replace the absolute paths with an existing private lab database. The server opens SQLite read-only and provides no mutation or replay tools.</p><CopyCode text={commands.mcp} label="MCP configuration" /><p>Tools: <code>list_experiments</code>, <code>get_experiment_results</code>, <code>get_failed_transitions</code>, <code>get_validated_paths</code>, <code>get_failure_details</code>.</p></Card> }
    ]}/>
  </div>
}
