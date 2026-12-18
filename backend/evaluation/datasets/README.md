# Phase 7 synthetic evaluation datasets

`manifest.json` records the fixed offline evaluation sizes and coverage. The
runner expands the compact fixture vocabulary deterministically using seed
`20261218`; it does not call Gemini, ADK or embedding APIs. Live measurements,
when run separately, must be stored with their model identifiers and request
counts and must not overwrite the offline track.
