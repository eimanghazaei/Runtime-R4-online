# CodeQL PR incremental analysis adjudication (2026-12-24)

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
record is bound to the repository, source run, and CodeQL version. Main and
scheduled scans continue to use the original full-scan baseline without this
PR-only quality record. A full branch scan marked incremental fails closed.

The full `main` SARIF from [run 51640911038](https://github.com/eimanghazaei/Runtime-R4-online/actions/runs/51640911038) reported 1,305 Python and 42
JavaScript findings beyond the older baseline. Those findings require separate
triage against the current repository. This change does not declare them fixed,
accept them as a new baseline, or make the full `main` gate green.
