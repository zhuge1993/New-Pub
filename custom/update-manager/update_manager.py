#!/usr/bin/env python3
"""Read-only upstream release review for the pinned Sub2API baseline."""
import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = "Wei-Shaw/sub2api"
LOCK_PATH = Path(__file__).resolve().with_name("upstream.lock.json")
API = "https://api.github.com/repos/" + REPO
TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
CATEGORIES = ("plugin-contract", "plugin-host", "database", "frontend", "backend-core",
              "deployment", "tests", "docs", "build-ci", "other")
MAX_JSON = 12 * 1024 * 1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise urllib.error.URLError("Redirects are disabled for the official API.")

def api_json(suffix):
    request = urllib.request.Request(API + suffix, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "sub2api-upstream-review/1"})
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(request, timeout=20) as response:
        raw = response.read(MAX_JSON + 1)
    if len(raw) > MAX_JSON:
        raise ValueError("Official API response exceeded the review size limit.")
    return json.loads(raw)

def fixture(path, filename):
    with (path / filename).open(encoding="utf-8") as f:
        return json.load(f)

def validate_baseline(baseline):
    if not isinstance(baseline, dict) or set(baseline) != {"repo", "tag", "commit"}:
        raise ValueError("Lock requires exactly repo, tag and commit.")
    if baseline["repo"] != REPO:
        raise ValueError("Lock repository must be the fixed official source.")
    if not isinstance(baseline["tag"], str) or not TAG.fullmatch(baseline["tag"]):
        raise ValueError("Lock tag must be stable vX.Y.Z.")
    if not isinstance(baseline["commit"], str) or not SHA.fullmatch(baseline["commit"]):
        raise ValueError("Lock commit must be a full lowercase 40-character SHA.")
    return baseline

def load_lock(path=LOCK_PATH):
    with Path(path).open(encoding="utf-8") as f:
        return validate_baseline(json.load(f))

def classify(path):
    p = path.lower()
    if p.startswith("backend/pkg/pluginapi/"):
        return "plugin-contract"
    if (p.startswith("backend/internal/") and "plugin" in p
        or p.startswith("frontend/src/views/admin/plugins")):
        return "plugin-host"
    if ("migration" in p or p.startswith("backend/ent/")):
        return "database"
    if (p.startswith("tests/") or "/__tests__/" in p or
        p.endswith(("_test.go", ".test.ts", ".spec.ts", ".test.js"))):
        return "tests"
    if p.startswith("frontend/"):
        return "frontend"
    if p.startswith("backend/"):
        return "backend-core"
    if p.startswith("deploy/") or p.startswith("docker"):
        return "deployment"
    if p.startswith(".github/") or p.startswith(".goreleaser") or p == "makefile":
        return "build-ci"
    if p.startswith("docs/") or p.endswith(".md"):
        return "docs"
    return "other"

def normalize_files(files):
    result = []
    for row in files:
        path = row["filename"]
        previous = row.get("previous_filename")
        if not isinstance(path, str) or not path or (previous is not None and not isinstance(previous, str)):
            raise ValueError("Invalid path metadata.")
        groups = sorted({classify(path)} | ({classify(previous)} if previous else set()))
        entry = {"path": path, "status": row.get("status", "unknown"), "categories": groups}
        if previous:
            entry["previous_path"] = previous
        result.append(entry)
    return result

def local_files(repo, base, target, verify_head=False):
    """Requires the official refs already fetched; never fetches or checks out."""
    def git(*args):
        return subprocess.check_output(["git","-C",str(repo),*args], timeout=60)
    remote = git("remote", "get-url", "origin").decode().strip()
    if remote not in ("https://github.com/Wei-Shaw/sub2api.git", "https://github.com/Wei-Shaw/sub2api"):
        raise ValueError("Local origin must be the official Sub2API HTTPS URL.")
    if verify_head and git("rev-parse", "HEAD^{commit}").decode().strip() != base:
        raise ValueError("Local upstream HEAD does not match the locked baseline.")
    for sha in (base,target):
        if not SHA.fullmatch(sha) or git("rev-parse", sha+"^{commit}").decode().strip()!=sha:
            raise ValueError("Missing pinned commit in the local clone.")
    git("merge-base", "--is-ancestor", base, target)
    raw = git("diff", "--no-ext-diff", "--no-textconv", "--name-status", "--no-renames", "-z", base, target, "--")
    tokens = raw.decode("utf-8", errors="replace").split("\0")
    if tokens[-1] == "":
        tokens.pop()
    if len(tokens) % 2:
        raise ValueError("Unexpected Git diff metadata.")
    statuses={"A":"added","D":"removed","M":"modified","T":"type_changed"}
    return [{"status":statuses.get(tokens[i],tokens[i]),"filename":tokens[i+1]}
            for i in range(0,len(tokens),2)]

def plan(release, commit, comparison, selected, local_repo=None, baseline=None):
    baseline = validate_baseline(baseline) if baseline is not None else load_lock()
    base_tag, base_sha = baseline["tag"], baseline["commit"]
    tag = release.get("tag_name", "")
    if not TAG.fullmatch(tag) or release.get("draft") or release.get("prerelease"):
        raise ValueError("Expected a stable official vX.Y.Z release.")
    target = commit.get("sha","")
    if not SHA.fullmatch(target):
        raise ValueError("Missing valid target commit.")
    if tuple(map(int,tag[1:].split("."))) < tuple(map(int,base_tag[1:].split("."))):
        raise ValueError("Release is older than the pinned baseline.")
    if tag == base_tag and target != base_sha:
        raise ValueError("Baseline tag points to an unexpected commit; review manually.")
    if target == base_sha:
        if local_repo:
            local_files(local_repo, base_sha, target, verify_head=True)
        files, complete, relation, source = [], True, "identical", "pinned baseline"
    else:
        if comparison.get("base_commit",{}).get("sha") != base_sha:
            raise ValueError("Comparison does not match the pinned baseline.")
        relation = comparison.get("status")
        if relation != "ahead" or comparison.get("merge_base_commit",{}).get("sha") != base_sha:
            raise ValueError("Target is not a verified descendant of the pinned baseline.")
        if local_repo:
            files, complete, source = local_files(local_repo, base_sha, target, verify_head=True), True, "local Git diff"
        else:
            files = comparison.get("files")
            if not isinstance(files,list):
                raise ValueError("Comparison has no file inventory.")
            complete = len(files) < 300
            source = "GitHub compare file metadata (up to 300 files)"
    entries = normalize_files(files)
    groups = {key:[r for r in entries if key in r["categories"]] for key in CATEGORIES}
    return {
        "upstream":REPO,"baseline":{"tag":base_tag,"commit":base_sha},
        "target":{"tag":tag,"commit":target,"published_at":release.get("published_at")},
        "relation":relation,"inventory_source":source,"inventory_complete":complete,
        "update_available":tag != base_tag or target != base_sha,
        "update_message":("Current version is "+base_tag+"; no newer release found."
            if tag == base_tag and target == base_sha else
            "New release "+tag+"; current version "+base_tag+
            (". Both tags refer to the same commit." if target == base_sha else ". Review the change inventory before approval.")),
        "comparison_url":"https://github.com/"+REPO+"/compare/"+base_sha+"..."+target,
        "unique_paths":len(entries),"modules":[{"name":key,"count":len(groups[key]),"paths":groups[key]}
                    for key in CATEGORIES if groups[key]],
        "selected_modules":list(dict.fromkeys(selected)),
        "selected_paths":[r for r in entries if set(r["categories"]) & set(selected)],
        "review_status":"no_changes_applied",
        "review_constraints":[
            "Module choices are review candidates, not independently deployable upstream patches.",
            "Official core updates require coherent release review, dependency checks, staging tests and data migration/rollback planning.",
            "Plugin contracts and host changes require independent compatibility tests; DIY files and plugin releases remain separate.",
            "An incomplete file inventory must be completed from a trusted local Git clone before approval.",
            "No downloads of executables, credentials, deployment, patch application or branch changes are performed."
        ]}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=LOCK_PATH, help="Explicit alternate local lock file (fixed official repository only).")
    parser.add_argument("--fixture-dir", type=Path, help="Offline release.json, commit.json and compare.json; never calls network.")
    parser.add_argument("--local-repo", type=Path, help="Optional existing official clone with both commits already fetched.")
    parser.add_argument("--select", action="append", choices=CATEGORIES, default=[], help="Choose candidate module for review. Repeat as needed.")
    args = parser.parse_args(argv)
    try:
        baseline=load_lock(args.lock)
        base_tag, base_sha = baseline["tag"], baseline["commit"]
        if args.fixture_dir:
            release=fixture(args.fixture_dir,"release.json")
            commit=fixture(args.fixture_dir,"commit.json")
            comparison=fixture(args.fixture_dir,"compare.json")
        else:
            locked_commit=api_json("/commits/"+base_tag)
            if locked_commit.get("sha") != base_sha:
                raise ValueError("Official baseline tag does not resolve to its locked commit.")
            release=api_json("/releases/latest")
            tag=release.get("tag_name","")
            if not TAG.fullmatch(tag) or release.get("draft") or release.get("prerelease"):
                raise ValueError("Unexpected release metadata.")
            commit=api_json("/commits/"+tag)
            target=commit.get("sha","")
            if not SHA.fullmatch(target):
                raise ValueError("Unexpected commit metadata.")
            comparison={} if target == base_sha else api_json("/compare/"+base_sha+"..."+target)
        result=plan(release,commit,comparison,args.select,args.local_repo,baseline)
        result["source_mode"]="offline_fixture" if args.fixture_dir else "official_public_api"
        print(json.dumps(result,ensure_ascii=True,indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError, urllib.error.URLError) as exc:
        print("Review failed: "+str(exc),file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
