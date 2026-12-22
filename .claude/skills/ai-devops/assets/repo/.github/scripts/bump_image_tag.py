#!/usr/bin/env python3
"""Set (or copy) an app's image tag in an environment's values file, for promotion PRs.

Implements: T-046, SC-39

  python .github/scripts/bump_image_tag.py --app invoice-extraction-service --env dev --tag <git-sha>
  python .github/scripts/bump_image_tag.py --app invoice-extraction-service --env prod --from-env pre-prod

Edits only the `tag:` line inside the top-level `image:` block of
deploy/<env>/apps/<app>/values.yaml, keeping comments and layout, so the promotion PR diff is one
line. Accepts the same tags as the Helm chart (a 7-40 character git SHA or a sha256 digest).
Prints `changed=true|false` and `tag=<tag>`, also to $GITHUB_OUTPUT when set. Standard library only.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

ENVS = ("dev", "test", "pre-prod", "prod")
TAG = re.compile(r"^(?:[0-9a-f]{7,40}|sha256:[0-9a-f]{64})$")
APP = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
TAG_LINE = re.compile(r'^(?P<lead>\s+tag:\s*)(?P<value>"[^"]*"|\'[^\']*\'|[^\s#]*)(?P<rest>\s*(#.*)?)$')


class BumpError(Exception):
    pass


def values_file(root: Path, env: str, app: str) -> Path:
    if env not in ENVS:
        raise BumpError(f"unknown environment {env!r}; expected one of {', '.join(ENVS)}")
    if not APP.match(app):
        raise BumpError(f"invalid app name {app!r}")
    path = root / "deploy" / env / "apps" / app / "values.yaml"
    if not path.is_file():
        raise BumpError(f"{path} does not exist")
    return path


def _tag_line_index(lines: list[str]) -> int:
    in_image = False
    for i, line in enumerate(lines):
        if re.match(r"^image:\s*(#.*)?$", line):
            in_image = True
        elif in_image and line and not line[0].isspace() and not line.startswith("#"):
            break
        elif in_image and TAG_LINE.match(line):
            return i
    raise BumpError("no `tag:` line inside the top-level `image:` block")


def read_tag(path: Path) -> str:
    lines = path.read_text(encoding="utf-8").splitlines()
    m = TAG_LINE.match(lines[_tag_line_index(lines)])
    assert m is not None  # noqa: S101 - guaranteed by _tag_line_index
    return m.group("value").strip("\"'")


def set_tag(path: Path, tag: str) -> bool:
    if not TAG.match(tag):
        raise BumpError(f"tag {tag!r} must be a git commit SHA or a sha256 digest")
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    i = _tag_line_index([line.rstrip("\r\n") for line in lines])
    ending = lines[i][len(lines[i].rstrip("\r\n")) :]
    m = TAG_LINE.match(lines[i].rstrip("\r\n"))
    assert m is not None  # noqa: S101
    new = f'{m.group("lead")}"{tag}"{m.group("rest")}{ending}'
    if new == lines[i]:
        return False
    lines[i] = new
    path.write_text("".join(lines), encoding="utf-8")
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--app", required=True)
    ap.add_argument("--env", required=True, help="environment to change")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--tag", help="image tag (git SHA or sha256 digest)")
    src.add_argument("--from-env", help="copy the tag currently deployed to this environment")
    ap.add_argument("--root", type=Path, default=Path.cwd())
    args = ap.parse_args(argv)
    try:
        tag = args.tag or read_tag(values_file(args.root, args.from_env, args.app))
        if args.from_env and ENVS.index(args.from_env) >= ENVS.index(args.env):
            raise BumpError(f"promotion goes forward only: {args.from_env} -> {args.env} is not allowed")
        changed = set_tag(values_file(args.root, args.env, args.app), tag)
    except BumpError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    lines = [f"changed={str(changed).lower()}", f"tag={tag}"]
    print("\n".join(lines))
    if out := os.environ.get("GITHUB_OUTPUT"):
        with open(out, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
