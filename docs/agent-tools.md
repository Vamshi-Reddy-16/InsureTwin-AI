# Agent tools

The ADK root agent exposes narrow functions from `backend/app/agents/tools/`:

| Tool | Authority | Scope |
|---|---|---|
| `get_active_policy` | approved policy store or explicit demo fixture | one active policy/version |
| `get_policy_clause` | approved policy store | one clause ID |
| `search_policy_evidence` | local hybrid index | active policy version only |
| `get_supported_rule_types` | typed engine contract | read-only |
| `get_policy_limitations` | typed engine contract | read-only |
| `validate_simulation_inputs` | Pydantic estimate schema | no calculation |
| `calculate_expenses` | Phase 2 deterministic engine | one validated estimate |
| `compare_scenarios` | Phase 2 comparison service | 2–5 estimates |
| `run_sensitivity_analysis` | Phase 2 sensitivity service | at most 12 points |
| `verify_evidence` | deterministic scope checks | at most 10 citations |

No tool accepts a shell command, path, SQL, Python expression, URL, credential or policy mutation. Financial tool output includes the existing disclaimer and calculation trace. The response composer may paraphrase only verified evidence and authorized facts.

