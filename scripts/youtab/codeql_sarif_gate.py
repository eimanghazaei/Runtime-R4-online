"""Fail closed on new CodeQL findings against an explicit repository baseline.

The baseline measures regression against open debt. GitHub Code Scanning
continues to receive the original alerts.
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path


def finding_key(result: dict) -> str:
    location = result["locations"][0]["physicalLocation"]
    uri = location["artifactLocation"]["uri"]
    fingerprints = result["partialFingerprints"]
    line_hash = fingerprints["primaryLocationLineHash"]
    column = fingerprints["primaryLocationStartColumnFingerprint"]
    rule = result["ruleId"]
    if not all(isinstance(value, str) and value for value in (rule, uri, line_hash, column)):
        raise ValueError("incomplete finding identity")
    return json.dumps([rule, uri, line_hash, column], separators=(",", ":"))


def valid_provenance(document: dict) -> bool:
    repository = document.get("source_repository")
    source = document.get("source_run")
    head = document.get("source_head")
    expected = os.environ.get("GITHUB_REPOSITORY")
    prefix = f"https://github.com/{repository}/actions/runs/"
    return bool(
        isinstance(repository, str) and repository and (not expected or repository == expected)
        and isinstance(source, str) and source.startswith(prefix) and source[len(prefix):].isdigit()
        and isinstance(head, str) and len(head) == 40 and all(c in "0123456789abcdef" for c in head)
    )


def inspect(directory: Path, baseline_path: Path | None = None,
            changed_files_path: Path | None = None,
            pull_request: bool = False,
            reviewed_pr_quality_path: Path | None = None) -> int:
    paths = sorted(directory.glob("*.sarif"))
    if not paths:
        print(f"CodeQL SARIF missing in {directory}", file=sys.stderr)
        return 2

    current: Counter[str] = Counter()
    details: dict[str, tuple[str, str, int, str]] = {}
    run_metadata: list[dict] = []
    reviewed_quality_count = 0
    try:
        for path in paths:
            document = json.loads(path.read_text(encoding="utf-8"))
            if document.get("version") != "2.1.0":
                raise ValueError(f"{path}: unsupported SARIF version")
            runs = document["runs"]
            if not isinstance(runs, list) or not runs:
                raise ValueError(f"{path}: no analysis runs")
            for run in runs:
                if ((run.get("tool") or {}).get("driver") or {}).get("name") != "CodeQL":
                    raise ValueError(f"{path}: analysis is not from CodeQL")
                run_metadata.append(run)
                results = run["results"]
                if not isinstance(results, list):
                    raise ValueError(f"{path}: invalid results")
                for result in results:
                    if any(item.get("status") == "accepted" for item in result.get("suppressions", [])):
                        continue
                    key = finding_key(result)
                    location = result["locations"][0]["physicalLocation"]
                    details[key] = (
                        result["ruleId"],
                        location["artifactLocation"]["uri"],
                        int(location.get("region", {}).get("startLine") or 0),
                        str((result.get("message") or {}).get("text", "")),
                    )
                    current[key] += 1

        if baseline_path is None:
            baseline: Counter[str] = Counter()
        else:
            document = json.loads(baseline_path.read_text(encoding="utf-8"))
            if document.get("schema") != 1 or not isinstance(document.get("findings"), dict):
                raise ValueError(f"{baseline_path}: invalid baseline schema")
            if not valid_provenance(document):
                raise ValueError(f"{baseline_path}: invalid repository or source run provenance")
            if any(type(count) is not int or count < 1 for count in document["findings"].values()):
                raise ValueError(f"{baseline_path}: invalid finding count")
            baseline = Counter(document["findings"])
            open_total = document.get("open_total")
            open_security = document.get("open_security")
            open_quality = document.get("open_quality")
            if not all(type(count) is int and count >= 0 for count in
                       (open_total, open_security, open_quality)):
                raise ValueError(f"{baseline_path}: missing finding totals")
            if sum(baseline.values()) != open_total or open_security + open_quality != open_total:
                raise ValueError(f"{baseline_path}: inconsistent finding totals")
            language = document.get("language")
            expected_queries = {
                "python": "codeql/python-queries",
                "javascript-typescript": "codeql/javascript-queries",
            }.get(language)
            artifact_count = document.get("artifact_count")
            query_count = document.get("query_count")
            extracted_count = document.get("extracted_count")
            baseline_extracted_paths = document.get("extracted_paths")
            required_rules = document.get("required_rules")
            if not expected_queries or not all(type(count) is int and count > 0 for count in
                                               (artifact_count, query_count, extracted_count)):
                raise ValueError(f"{baseline_path}: missing analysis coverage metadata")
            if (not isinstance(baseline_extracted_paths, list) or
                    len(baseline_extracted_paths) != extracted_count or
                    len(set(baseline_extracted_paths)) != extracted_count):
                raise ValueError(f"{baseline_path}: invalid extracted-source inventory")
            if not isinstance(required_rules, list) or not required_rules or any(
                not isinstance(rule, str) or not rule for rule in required_rules
            ):
                raise ValueError(f"{baseline_path}: missing required query identities")
            if len(run_metadata) != 1:
                raise ValueError("expected exactly one CodeQL analysis run per language")
            run = run_metadata[0]
            incremental_mode = (run.get("properties") or {}).get("incrementalMode")
            if incremental_mode and not pull_request:
                raise ValueError("full branch analysis was replaced by incremental analysis")
            if not any(item.get("executionSuccessful") is True for item in run.get("invocations", [])):
                raise ValueError("CodeQL analysis invocation was not successful")
            if (run.get("automationDetails") or {}).get("id") != f"/language:{language}/":
                raise ValueError("CodeQL analysis language does not match baseline")
            queries = (run.get("properties") or {}).get("codeqlConfigSummary", {}).get("queries")
            if queries != [{"type": "builtinSuite", "uses": "security-and-quality"}]:
                raise ValueError("CodeQL security-and-quality suite was not used")
            artifacts = run.get("artifacts")
            if not isinstance(artifacts, list) or not artifacts:
                raise ValueError("CodeQL analysis has no artifacts")
            # PR SARIF can omit unchanged artifact entries even when the full
            # source inventory was extracted. Check extraction below instead.
            if not pull_request and len(artifacts) < artifact_count * 0.9:
                raise ValueError("CodeQL analyzed artifact coverage dropped unexpectedly")
            query_sets = [item for item in run["tool"].get("extensions", [])
                          if item.get("name") == expected_queries]
            if len(query_sets) != 1 or len(query_sets[0].get("rules", [])) < query_count:
                raise ValueError("CodeQL query coverage dropped unexpectedly")
            actual_rules = {rule.get("id") for rule in query_sets[0]["rules"]}
            if not set(required_rules).issubset(actual_rules):
                raise ValueError("CodeQL required query identities are missing")
            diagnostic = ("py" if language == "python" else "js") + "/diagnostics/successfully-extracted-files"
            extracted = {
                item["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
                for invocation in run["invocations"]
                for item in invocation.get("toolExecutionNotifications", [])
                if (item.get("descriptor") or {}).get("id") == diagnostic and item.get("locations")
            }
            if len(extracted) < extracted_count * 0.9:
                raise ValueError("CodeQL source extraction coverage dropped unexpectedly")
            changed: set[str] = set()
            if changed_files_path is not None:
                changed = {name.decode("utf-8").replace("\\", "/") for name in
                           changed_files_path.read_bytes().split(b"\0") if name}
                js_extensions = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
                                 ".html", ".yaml", ".yml")
                missing = sorted(
                    name for name in changed
                    if Path(name).exists() and (
                        name in baseline_extracted_paths or
                        (language == "python" and name.endswith(".py")) or
                        (language != "python" and (
                            name.endswith(js_extensions) or
                            Path(name).name in ("package.json", "manifest.json") or
                            Path(name).name.startswith("tsconfig") and name.endswith(".json")
                        ))
                    ) and name not in extracted
                )
                if missing:
                    raise ValueError(f"CodeQL did not extract changed source files: {missing[:10]}")
            if reviewed_pr_quality_path is not None:
                if not pull_request or incremental_mode != "diff-informed" or changed_files_path is None:
                    raise ValueError("reviewed PR quality findings require diff-informed PR analysis")
                reviewed = json.loads(reviewed_pr_quality_path.read_text(encoding="utf-8"))
                if (reviewed.get("schema") != 1 or reviewed.get("language") != language or
                        reviewed.get("analysis_mode") != "diff-informed" or
                        not valid_provenance(reviewed) or
                        reviewed["source_repository"] != document["source_repository"] or
                        reviewed.get("codeql_version") != run["tool"]["driver"].get("semanticVersion") or
                        reviewed.get("open_security") != 0 or
                        not isinstance(reviewed.get("findings"), dict)):
                    raise ValueError("reviewed PR quality provenance is incomplete")
                quality = Counter(reviewed["findings"])
                if (any(type(count) is not int or count < 1 for count in quality.values()) or
                        sum(quality.values()) != reviewed.get("open_quality")):
                    raise ValueError("reviewed PR quality totals are inconsistent")
                rules = {rule["id"]: rule for rule in query_sets[0]["rules"]}
                for key in quality:
                    rule_id, path, _, _ = json.loads(key)
                    tags = set(rules[rule_id].get("properties", {}).get("tags", []))
                    if ("security" in tags or not tags.intersection(
                            {"quality", "reliability", "maintainability", "correctness"}) or
                            not Path(path).is_file() or quality[key] > baseline[key]):
                        raise ValueError(f"reviewed PR quality finding is not eligible: {rule_id} {path}")
                    # A touched file must clear the reviewed fingerprint. The
                    # historical review record remains immutable after a fix.
                    if path in changed and current[key]:
                        raise ValueError(f"reviewed PR quality finding remains: {rule_id} {path}")
                # The first full scan already contains these fingerprints.
                # Adding them again would allow a duplicate occurrence.
                reviewed_quality_count = sum((quality & current).values())
            if baseline and not current and not pull_request:
                raise ValueError("CodeQL reported zero findings against a nonempty baseline")
    except (OSError, ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        print(f"CodeQL SARIF or baseline could not be verified: {exc}", file=sys.stderr)
        return 2

    new = current - baseline
    absent = baseline - current
    for key in list(new.elements())[:100]:
        rule, file, line, message = details[key]
        print(f"{file}:{line}: {rule}: {message[:300]}", file=sys.stderr)
    summary = (
        f"CodeQL SARIF: {sum(current.values())} open, {sum(new.values())} new, "
        f"{sum(absent.values())} absent from current SARIF against "
        f"{baseline_path if baseline_path else 'empty baseline'}"
    )
    if reviewed_quality_count:
        summary += f" (includes {reviewed_quality_count} reviewed PR quality findings)"
    print(summary)
    if sum(new.values()) > 100:
        print(f"... {sum(new.values()) - 100} more new findings", file=sys.stderr)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as handle:
            handle.write(f"### CodeQL existing-debt regression check\n\n{summary}\n\n")
            handle.write("A passing check means no new findings against the recorded baseline; it does not mean zero open findings. PR analysis is diff-informed and cannot replace a full main-branch scan.\n")
    return 1 if new else 0


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3, 4, 5):
        print("usage: codeql_sarif_gate.py SARIF_DIRECTORY [BASELINE_JSON] [CHANGED_FILES_NUL] [REVIEWED_PR_QUALITY_JSON]", file=sys.stderr)
        raise SystemExit(2)
    baseline_file = Path(sys.argv[2]) if len(sys.argv) >= 3 else None
    changed_files = Path(sys.argv[3]) if len(sys.argv) >= 4 else None
    reviewed_quality = Path(sys.argv[4]) if len(sys.argv) == 5 else None
    raise SystemExit(inspect(Path(sys.argv[1]), baseline_file, changed_files,
                             pull_request=os.environ.get("GITHUB_EVENT_NAME") == "pull_request",
                             reviewed_pr_quality_path=reviewed_quality))
