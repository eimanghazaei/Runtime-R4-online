<div align="center">
  <img src="assets/banner.png" alt="Youtab Agent Runtime" width="100%">
</div>

<div align="center">
  <a href="https://youtab-agent-runtime.youtab.io/docs/"><img src="https://img.shields.io/badge/Docs-youtab--agent.youtab.io-FFD700?style=for-the-badge" alt="Documentation"></a>
  <a href="https://github.com/eimanghazaei/Runtime-R4-online/issues"><img src="https://img.shields.io/badge/Issues-2EA043?style=for-the-badge&logo=github&logoColor=white" alt="Issues"></a>
  <a href="https://github.com/eimanghazaei/Runtime-R4-online/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-Enterprise%20authorization-blue?style=for-the-badge" alt="Enterprise authorization required"></a>
  <a href="https://youtab.io"><img src="https://img.shields.io/badge/Built%20by-Youtab%20B.V.-blueviolet?style=for-the-badge" alt="Built by Youtab B.V."></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/Lang-中文-red?style=for-the-badge" alt="中文"></a>
  <a href="README.ur-pk.md"><img src="https://img.shields.io/badge/Lang-اردو-green?style=for-the-badge" alt="اردو"></a>
  <a href="README.es.md"><img src="https://img.shields.io/badge/Lang-Español-orange?style=for-the-badge" alt="Español"></a>
</div>

# Youtab Agent Runtime

Runtime R4 Online is a Youtab B.V. project for enterprise use only with prior
express written authorization from Youtab B.V. For licensing and support,
contact [support@youtabgroup.com](mailto:support@youtabgroup.com).

Youtab Agent Runtime is the portable execution layer for Youtab agents and
Super-Agent Units. It supplies model-neutral reasoning loops, tools, skills,
plugins, delegation, scheduling, messaging adapters, CLI/TUI/Desktop surfaces,
and offline-capable execution without becoming a second Cognitive Authority.

## Architectural position

Youtab uses one sovereign Brain and multiple replaceable Engines. This runtime
executes Brain-issued task contracts; it does not own final cognitive authority,
durable memory policy, tenant policy, effect authorization, model admission, or
verified knowledge promotion.

<div align="center">
  <img src="assets/architecture.svg" alt="One Youtab Brain issues signed task contracts to the Youtab Agent Runtime, which executes against N replaceable Engines and returns completion, evidence and effect proposals to the Brain" width="100%">
</div>

The managed-runtime boundary follows these invariants:

- One Brain; no agent, model, verifier, workflow or coalition becomes authority.
- Agents may be powerful and may create sub-agents only inside a signed task
  contract, shared reasoning envelope, tenant scope, trace and stop policy.
- Runtime memory access is mediated; the runtime cannot promote knowledge or
  write sovereign long-term memory directly.
- External effects remain subject to the Youtab Effect Gate.
- Intelligence escalation is not authority escalation.
- Completion reports include evidence, uncertainty, unresolved items and
  deactivation state.

## Product identity

The public and runtime identity is Youtab throughout:

- Python distribution: `youtab-agent-runtime`
- CLI: `youtab`
- managed worker: `youtab-agent-worker`
- configuration root: `~/.youtab-agent-runtime`
- environment prefix: `YOUTAB_AGENT_`
- Desktop product: `Youtab`

Third-party legal notices are isolated in `THIRD_PARTY_NOTICES.md`; original
upstream names are forbidden everywhere else by the branding gate.

## Local development

Use Python 3.11–3.13 and Node.js 22.20 or later on the 22.x line, or Node.js
24.12 or later. The JavaScript workspaces and desktop build share this requirement.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
scripts/run_tests.sh
```

On Windows, use the maintained PowerShell installer:

```powershell
.\scripts\install.ps1
```

The JavaScript workspaces use the root lockfile:

```bash
npm ci
npm run check
```

## Validation gates

The release candidate must pass all of the following without a fake-green or
suppressed finding:

- Python and JavaScript unit suites
- integration and managed-boundary contract tests
- CLI/TUI/Desktop E2E tests
- deterministic smoke tests
- OWASP Web/API and OWASP LLM disposition suites
- SAST and lint
- secret scanning
- dependency vulnerability and lock-integrity checks
- branding leakage and binary OCR checks

Run the Youtab aggregate gate:

```bash
scripts/youtab/run_all_gates.sh
```

## Supply-chain intake

Upstream candidates never merge automatically into this product history. The
intake process materializes a candidate outside the product repository, records
an immutable source digest, applies the Youtab transformation and patch registry,
then runs the full gate set. Promotion requires a reviewed Youtab PR and explicit
owner/release approval.

## Release boundary

This repository does not authorize a merge, deployment, VPS mutation, credential
change or Production admission. Those actions require a separate exact owner
authorization after evidence review.

## License

Youtab-owned material requires express written enterprise authorization under
`LICENSE`. Third-party material retains its own license terms and provenance
in `THIRD_PARTY_NOTICES.md`.
