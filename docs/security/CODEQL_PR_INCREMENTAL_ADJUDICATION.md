# CodeQL findings in Runtime R4 Online

## Full scans (2026-12-28)

The imported comparison files came from another repository. The owner approved
using this repository's [first full scan](https://github.com/eimanghazaei/Runtime-R4-online/actions/runs/51631223903)
as the ceiling for existing debt. We compared it with [main at 19fb38c](https://github.com/eimanghazaei/Runtime-R4-online/actions/runs/52377626877).
Both used CodeQL 2.27.7 and the full security-and-quality suite. For each
language, take the multiset intersection of unsuppressed findings using
`finding_key` in `scripts/youtab/codeql_sarif_gate.py`. Each key retains the
smaller occurrence count. The JSON files record both commit IDs, run URLs and
SHA-256 digests of the original SARIF files. Coverage comes from the second
scan, with the same required query IDs as the first.

| Language | First scan | Still present | Security | Quality | Added since import |
| --- | ---: | ---: | ---: | ---: | ---: |
| Python | 8,844 | 8,841 | 1,373 | 7,468 | 0 |
| JavaScript and TypeScript | 110 | 110 | 57 | 53 | 0 |

All 1,305 Python and 42 JavaScript findings above the foreign baseline were
present at import. Three Python findings disappeared in the intervening
commits. Replaying the first scan now fails on exactly those three.
The gate rejects a new fingerprint or an increased count and checks the
repository and run provenance. GitHub continues to receive full results.
The 1,430 security findings above remain open for triage and remediation.

## Incremental scans (2026-12-24)

This repository's CodeQL action uses `security-and-quality`. The full `main`
analysis and the `pull_request` analyses are different modes: the latter report
`run.properties.incrementalMode = diff-informed`. A PR SARIF is therefore not a
complete inventory of the repository's open findings.

The Python PR SARIF from [this repository's run 51659649903](https://github.com/eimanghazaei/Runtime-R4-online/actions/runs/51659649903)
reported 35 findings absent from the older baseline. All 35 are quality findings
in 14 files. Each file has an identical Git blob on `main` and the analyzed PR
head, and none of those 14 files changed in PRs #22–#26. The findings comprise
22 `py/cyclic-import`, eight `py/import-and-import-from`, two `py/empty-except`,
two `py/unused-import`, and one `py/unnecessary-lambda`. They are recorded by
fingerprint in `scripts/youtab/codeql_baselines/pr_incremental_quality_python.json`.

The gate applies that record only to Python PR runs, only when CodeQL marks the
SARIF `diff-informed`, and only if a recorded finding remains in an unchanged
source file and its query is classified as quality, reliability, maintainability,
or correctness. A changed file or a security classified query fails closed. The
record is bound to the repository, source run, and CodeQL version. All 35
fingerprints also occur in the initial full scan. Since the December 28
comparison, the PR record must be a subset of the full baseline and cannot
increase the count for a finding. Main and scheduled scans require full
analysis and ignore the PR record.
