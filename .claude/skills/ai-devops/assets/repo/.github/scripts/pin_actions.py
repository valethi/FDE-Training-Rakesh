#!/usr/bin/env python3
"""Pin GitHub Actions to full commit SHAs, keeping the version as a comment.

  uses: actions/checkout@v4            ->  uses: actions/checkout@<40-hex sha> # v4.2.2
  uses: actions/checkout@<sha> # v4.2.2   (already pinned: left alone unless --refresh)

Usage:
  python pin_actions.py .github                 # pin every workflow and composite action in place
  python pin_actions.py .github --check         # exit 1 if anything is unpinned (CI gate)
  python pin_actions.py --latest actions/checkout docker/build-push-action   # show newest releases

A ref like `v4` resolves to the newest `v4.x.y` tag; `v4.2` to the newest `v4.2.y`. Tags are read
with `git ls-remote` (no API token, no rate limit); annotated tags are peeled to their commit.
Local actions (`./...`) and `docker://` images are skipped. Standard library only.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from functools import cache
from pathlib import Path

USES = re.compile(
    r"^(?P<indent>\s*-?\s*uses:\s*)"
    r"(?P<action>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)(?P<path>/[^@\s]*)?"
    r"@(?P<ref>[^\s#]+)(?P<comment>\s*#.*)?$"
)
SHA = re.compile(r"^[0-9a-f]{40}$")
SEMVER = re.compile(r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?$")


@cache
def tags(repo: str) -> dict[str, str]:
    """tag -> commit sha (peeled) for github.com/<repo>."""
    out = subprocess.run(  # noqa: S603
        ["git", "ls-remote", "--tags", f"https://github.com/{repo}"],  # noqa: S607
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    ).stdout
    result: dict[str, str] = {}
    for line in out.splitlines():
        sha, ref = line.split("\t")
        name = ref.removeprefix("refs/tags/")
        if name.endswith("^{}"):
            result[name[:-3]] = sha  # peeled commit wins
        else:
            result.setdefault(name, sha)
    return result


def version_key(tag: str) -> tuple[int, int, int] | None:
    m = SEMVER.match(tag)
    if not m:
        return None
    return tuple(int(g) if g else -1 for g in m.groups())  # type: ignore[return-value]


def resolve(repo: str, ref: str) -> tuple[str, str]:
    """(sha, exact tag) for a ref such as v4, v4.2 or v4.2.2; 'latest' picks the newest release."""
    available = {t: s for t, s in tags(repo).items() if version_key(t) and version_key(t)[2] >= 0}  # type: ignore[index]
    if ref == "latest":
        candidates = list(available)
    else:
        want = version_key(ref)
        if want is None:
            raise ValueError(f"{repo}@{ref}: not a version tag; pin it by hand")
        candidates = [t for t in available if all(w < 0 or w == g for w, g in zip(want, version_key(t), strict=True))]  # type: ignore[arg-type]
    if not candidates:
        raise ValueError(f"{repo}@{ref}: no matching release tag")
    best = max(candidates, key=lambda t: version_key(t))  # type: ignore[arg-type,return-value]
    return available[best], best


def pin_file(path: Path, check: bool, refresh: bool) -> list[str]:
    changes: list[str] = []
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    for i, line in enumerate(lines):
        m = USES.match(line.rstrip("\r\n"))
        if not m or m["action"].startswith(".") or "docker://" in line:
            continue
        ref, comment = m["ref"], (m["comment"] or "").strip()
        if SHA.match(ref) and not refresh:
            continue
        wanted = comment.lstrip("# ").split()[0] if SHA.match(ref) and comment else ref
        if check:
            changes.append(f"{path}:{i + 1}: {m['action']}@{ref} is not pinned to a commit SHA")
            continue
        sha, tag = resolve(m["action"], wanted)
        new = f"{m['indent']}{m['action']}{m['path'] or ''}@{sha} # {tag}"
        if new != line.rstrip("\r\n"):
            lines[i] = new + ("\n" if line.endswith("\n") else "")
            changes.append(f"{path}:{i + 1}: {m['action']}@{ref} -> {tag}")
    if changes and not check:
        path.write_text("".join(lines), encoding="utf-8")
    return changes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", type=Path)
    ap.add_argument("--check", action="store_true", help="report unpinned actions; change nothing")
    ap.add_argument("--refresh", action="store_true", help="re-resolve pinned actions from their version comment")
    ap.add_argument("--latest", nargs="+", metavar="OWNER/REPO", help="print the newest release of each action")
    a = ap.parse_args()
    if a.latest:
        for repo in a.latest:
            sha, tag = resolve(repo, "latest")
            print(f"{repo}@{sha} # {tag}")
        return 0
    files = [f for p in a.paths for f in ([p] if p.is_file() else sorted(p.rglob("*.y*ml")))]
    changes = [c for f in files for c in pin_file(f, a.check, a.refresh)]
    for c in changes:
        print(c)
    if a.check:
        print(f"{len(changes)} unpinned" if changes else "all actions pinned to commit SHAs")
        return 1 if changes else 0
    print(f"pinned {len(changes)} references" if changes else "nothing to pin")
    return 0


if __name__ == "__main__":
    sys.exit(main())
