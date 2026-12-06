#!/usr/bin/env python3
"""Weekly claims ledger for the profile README (github.com/Manzela).

Re-derives every load-bearing figure on the profile from a fresh shallow clone
of its public source repo, then rewrites the "Weekly claims ledger" table
between the <!--START_SECTION:claims--> markers and persists
profile/data/claims.json.

Fail-closed contract, per claim: a claim that cannot be re-derived keeps its
last verified value and is rendered with a visible "⚠ stale since <date>"
marker — never re-stamped fresh, never invented. If any claim failed, the
process exits nonzero (after writing everything that succeeded) so the
workflow-failure email fires.

Derivation specs live in profile/data/sources.json. Stdlib + git only.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "profile"
README = ROOT / "README.md"


def today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def clone(owner: str, repo: str, dest: Path) -> Path | None:
    target = dest / repo
    result = subprocess.run(
        [
            "git",
            "clone",
            "--quiet",
            "--depth",
            "1",
            f"https://github.com/{owner}/{repo}.git",
            str(target),
        ],
        capture_output=True,
        timeout=300,
    )
    return target if result.returncode == 0 else None


# ------------------------------------------------------------- derivations
# Each returns (value, derived_by) or raises.

PY_TEST_RE = re.compile(r"^\s*(async\s+)?def test_", re.MULTILINE)
JS_TEST_RE = re.compile(r"\b(?:test|it)\s*\(")
JS_TEST_GLOBS = ("*.test.mjs", "*.test.js", "*.test.ts", "*.spec.mjs", "*.spec.js", "*.spec.ts")


def derive_test_count(repo_dir: Path, _spec: dict):
    total, files = 0, 0
    for py in repo_dir.rglob("*.py"):
        if ".git" in py.parts:
            continue
        hits = len(PY_TEST_RE.findall(py.read_text(encoding="utf-8", errors="ignore")))
        if hits:
            total += hits
            files += 1
    if total == 0:
        raise RuntimeError("no Python test functions found")
    return f"{total:,} in {files} files", "`def test_` count across `*.py`, fresh clone"


def derive_js_test_count(repo_dir: Path, _spec: dict):
    total, files = 0, 0
    seen: set[Path] = set()
    for pattern in JS_TEST_GLOBS:
        for path in repo_dir.rglob(pattern):
            if path in seen or ".git" in path.parts or "node_modules" in path.parts:
                continue
            seen.add(path)
            hits = len(JS_TEST_RE.findall(path.read_text(encoding="utf-8", errors="ignore")))
            if hits:
                total += hits
                files += 1
    if total == 0:
        raise RuntimeError("no JS/TS test cases found")
    unit = "file" if files == 1 else "files"
    return f"{total:,} in {files} {unit}", "`test(`/`it(` count across `*.test.*`, fresh clone"


def derive_z3_checks(repo_dir: Path, _spec: dict):
    target = repo_dir / "verification" / "formal_verification_merged.py"
    text = target.read_text(encoding="utf-8")
    count = len(re.findall(r"^\s*check\(", text, re.MULTILINE))
    if count == 0:
        raise RuntimeError("no check() assertions found")
    return str(count), "`check(` calls in `verification/formal_verification_merged.py`, fresh clone"


def derive_npm_zero_deps(repo_dir: Path, _spec: dict):
    pkg = json.loads((repo_dir / "package.json").read_text(encoding="utf-8"))
    version = pkg.get("version")
    deps = pkg.get("dependencies") or {}
    if not version:
        raise RuntimeError("package.json missing version")
    return f"v{version} · {len(deps)} runtime deps", "`version` & `dependencies` in `package.json`, fresh clone"


def derive_orav_thresholds(repo_dir: Path, _spec: dict):
    config = (repo_dir / "agent_dag" / "config.py").read_text(encoding="utf-8")
    values = {}
    for dim in ("originality", "relevance", "accuracy", "value"):
        m = re.search(rf"^\s*{dim}:\s*float\s*=\s*Field\(default=([0-9.]+)", config, re.MULTILINE)
        if not m:
            raise RuntimeError(f"threshold for {dim} not found")
        values[dim] = m.group(1)
    joined = " / ".join(values[d] for d in ("originality", "relevance", "accuracy", "value"))
    return joined, "constants in `agent_dag/config.py`, fresh clone"


def derive_rule_count(repo_dir: Path, _spec: dict):
    rules = sorted((repo_dir / "templates" / "rules").glob("*.md"))
    if not rules:
        raise RuntimeError("no rule files found")
    return str(len(rules)), "count of `templates/rules/*.md`, fresh clone"


def derive_runbook_sections(repo_dir: Path, _spec: dict):
    runbook = (repo_dir / "docs" / "FORENSIC_RUNBOOK.md").read_text(encoding="utf-8")
    count = len(re.findall(r"^### \d+\.\d+ ", runbook, re.MULTILINE))
    if count == 0:
        raise RuntimeError("no numbered failure-mode sections found")
    return str(count), "numbered `###` sections in `docs/FORENSIC_RUNBOOK.md`, fresh clone"


def derive_file_lines(repo_dir: Path, spec: dict):
    filename = spec.get("file")
    if not filename:
        raise RuntimeError("file_lines spec missing 'file'")
    matches = [p for p in repo_dir.rglob(filename) if ".git" not in p.parts]
    if not matches:
        raise RuntimeError(f"{filename} not found in repo")
    lines = len(matches[0].read_text(encoding="utf-8").splitlines())
    return f"{lines:,}", f"line count of `{filename}`, fresh clone"


DERIVATIONS = {
    "test_count": derive_test_count,
    "js_test_count": derive_js_test_count,
    "z3_checks": derive_z3_checks,
    "npm_zero_deps": derive_npm_zero_deps,
    "orav_thresholds": derive_orav_thresholds,
    "rule_count": derive_rule_count,
    "runbook_sections": derive_runbook_sections,
    "file_lines": derive_file_lines,
}


# --------------------------------------------------------------------- main


def main() -> int:
    spec = load_json(PROFILE / "data" / "sources.json")
    previous = {
        c["id"]: c
        for c in load_json(PROFILE / "data" / "claims.json", {"claims": []})["claims"]
    }
    owner = spec["owner"]

    clones: dict[str, Path | None] = {}
    rows, failed = [], []
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        for claim in spec["claims"]:
            repo = claim["repo"]
            if repo not in clones:
                clones[repo] = clone(owner, repo, tmpdir)
            repo_dir = clones[repo]
            entry = {
                "id": claim["id"],
                "label": claim["label"],
                "repo": f"{owner}/{repo}",
            }
            try:
                if repo_dir is None:
                    raise RuntimeError(f"clone of {repo} failed")
                value, derived_by = DERIVATIONS[claim["kind"]](repo_dir, claim)
                entry.update(value=value, derived_by=derived_by, verified_at=today(), stale=False)
            except Exception as exc:
                prev = previous.get(claim["id"])
                if prev:
                    entry.update(
                        value=prev["value"],
                        derived_by=prev["derived_by"],
                        verified_at=prev["verified_at"],
                        stale=True,
                    )
                else:
                    entry.update(value="—", derived_by="(never derived)", verified_at="—", stale=True)
                failed.append(f"{claim['id']}: {exc}")
            rows.append(entry)

    payload = json.dumps({"claims": rows}, indent=2, ensure_ascii=False) + "\n"
    (PROFILE / "data" / "claims.json").write_text(payload, encoding="utf-8")

    lines = ["", "| Claim | Value | Derived by | Verified |", "|---|---:|---|---|"]
    esc = lambda s: str(s).replace("|", "\\|")
    for r in rows:
        repo_link = f"[{r['repo'].split('/')[1]}](https://github.com/{r['repo']})"
        verified = f"⚠ stale since {r['verified_at']}" if r["stale"] else r["verified_at"]
        lines.append(
            f"| {esc(r['label'])} ({repo_link}) | {esc(r['value'])} | {esc(r['derived_by'])} | {verified} |"
        )
    table = "\n".join(lines) + "\n"

    text = README.read_text(encoding="utf-8")
    pattern = re.compile(r"(<!--START_SECTION:claims-->)(.*?)(<!--END_SECTION:claims-->)", re.DOTALL)
    if not pattern.search(text):
        print("::error::claims marker pair missing in README.md")
        return 2
    new_text = pattern.sub(lambda m: m.group(1) + table + m.group(3), text)
    if new_text != text:
        README.write_text(new_text, encoding="utf-8")

    for f in failed:
        print(f"::warning::claim held stale — {f}")
    print("claims:", f"{len(rows) - len(failed)}/{len(rows)} re-derived")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
