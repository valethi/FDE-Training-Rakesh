"""Check an OpenAPI 3.1 YAML spec against the api-spec-generator standards.

Usage:
    python check_openapi.py <spec.yaml> [--requirements <req.md>] [--hlsa <hlsa.md>]

Needs PyYAML. If `openapi-spec-validator` is installed it also runs full
OpenAPI schema validation; otherwise that check is reported as SKIP.

Checks:
  1. Valid YAML; `openapi: 3.1.x`; info (title, version, description); servers.
  2. Every local $ref resolves.
  3. Operations: unique lowerCamelCase operationId, summary, defined tag,
     x-requirements, declared path parameters.
  4. Paths: lower-case kebab segments or {param}.
  5. Responses: a 2xx; operations that take input or need auth also declare
     4xx/5xx; every 4xx/5xx uses application/problem+json.
  6. Security: schemes defined and applied (globally or per operation).
  7. Examples on every request body and every response with content.
  8. Coverage: every endpoint named in an FR or user-story row of the
     requirements (and any inbound endpoint in the HLSA) is in the spec.
  9. Full OpenAPI validation (when openapi-spec-validator is installed).
Exit code 1 if any check fails.
"""

import argparse
import re
import sys
from pathlib import Path

import yaml

METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")
ENDPOINT = re.compile(r"\b(GET|PUT|POST|DELETE|PATCH|HEAD|OPTIONS)\s+`?(/[A-Za-z0-9_\-/{}.]*)")
OP_ID = re.compile(r"^[a-z][a-zA-Z0-9]*$")
SEGMENT = re.compile(r"^([a-z0-9]+(-[a-z0-9]+)*|\{[a-zA-Z][a-zA-Z0-9]*\}|v\d+)$")


def resolve(doc, ref):
    if not ref.startswith("#/"):
        return True  # external refs are not checked here
    node = doc
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def walk_refs(node, out):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "$ref" and isinstance(v, str):
                out.append(v)
            else:
                walk_refs(v, out)
    elif isinstance(node, list):
        for v in node:
            walk_refs(v, out)


def deref(doc, node):
    seen = 0
    while isinstance(node, dict) and "$ref" in node and seen < 10:
        ref = node["$ref"]
        if not ref.startswith("#/"):
            return node
        cur = doc
        for part in ref[2:].split("/"):
            cur = cur.get(part.replace("~1", "/").replace("~0", "~"), {}) if isinstance(cur, dict) else {}
        node, seen = cur, seen + 1
    return node


def has_example(media):
    if "example" in media or "examples" in media:
        return True
    schema = media.get("schema") or {}
    return "example" in schema or "examples" in schema


def endpoints_in(text, must_rows):
    found = {}
    for line in text.splitlines():
        if "| Out |" in line or "| out |" in line:
            continue  # outbound integration: someone else's API
        is_must = bool(re.match(r"\s*\|\s*(FR-|US-)", line)) if must_rows else False
        for m, p in ENDPOINT.findall(line):
            key = (m.lower(), p.rstrip("`.,"))
            found[key] = found.get(key, False) or is_must
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--requirements")
    ap.add_argument("--hlsa")
    a = ap.parse_args()
    results = []

    def check(name, ok, detail):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")

    try:
        doc = yaml.safe_load(Path(a.spec).read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        print(f"FAIL  1 YAML parse: {exc}")
        return 1

    info = doc.get("info") or {}
    problems = []
    if not str(doc.get("openapi", "")).startswith("3.1"):
        problems.append(f"openapi is {doc.get('openapi')!r}, expected 3.1.x")
    for k in ("title", "version", "description"):
        if not info.get(k):
            problems.append(f"info.{k} missing")
    if not re.match(r"^\d+\.\d+\.\d+", str(info.get("version", ""))):
        problems.append("info.version is not SemVer")
    if not doc.get("servers"):
        problems.append("servers missing")
    check("1 document structure", not problems, "; ".join(problems) or "openapi 3.1, info, servers present")

    refs = []
    walk_refs(doc, refs)
    bad = sorted({r for r in refs if not resolve(doc, r)})
    check("2 $refs resolve", not bad, f"{len(refs)} refs; unresolved: {bad or 'none'}")

    paths = doc.get("paths") or {}
    tags = {t.get("name") for t in doc.get("tags") or []}
    global_sec = doc.get("security")
    schemes = (doc.get("components") or {}).get("securitySchemes") or {}
    op_problems, path_problems, resp_problems, ex_problems, sec_problems = [], [], [], [], []
    op_ids, ops = [], set()

    for path, item in paths.items():
        segs = [s for s in path.split("/") if s]
        for s in segs:
            if not SEGMENT.match(s):
                path_problems.append(f"{path}: segment '{s}'")
        path_params = set(re.findall(r"\{([^}]+)\}", path))
        shared = item.get("parameters", [])
        for method in METHODS:
            op = item.get(method)
            if not op:
                continue
            ops.add((method, path))
            where = f"{method.upper()} {path}"
            oid = op.get("operationId")
            if not oid or not OP_ID.match(oid):
                op_problems.append(f"{where}: operationId {oid!r}")
            op_ids.append(oid)
            if not op.get("summary"):
                op_problems.append(f"{where}: no summary")
            if not op.get("tags") or not set(op["tags"]) <= tags:
                op_problems.append(f"{where}: tags {op.get('tags')} not defined at top level")
            if not op.get("x-requirements"):
                op_problems.append(f"{where}: no x-requirements")
            declared = {deref(doc, p).get("name") for p in shared + op.get("parameters", []) if deref(doc, p).get("in") == "path"}
            if path_params - declared:
                op_problems.append(f"{where}: path params not declared: {sorted(path_params - declared)}")

            security = op.get("security", global_sec)
            if security is None:
                sec_problems.append(f"{where}: no security requirement (set security: [] if public)")
            for req in security or []:
                for name in req:
                    if name not in schemes:
                        sec_problems.append(f"{where}: unknown scheme {name}")

            responses = op.get("responses") or {}
            codes = [str(c) for c in responses]
            if not any(c.startswith("2") for c in codes):
                resp_problems.append(f"{where}: no 2xx")
            takes_input = bool(op.get("requestBody") or op.get("parameters") or security)
            if takes_input and not any(c[0] in "45" for c in codes):
                resp_problems.append(f"{where}: no 4xx/5xx responses")
            for code, r in responses.items():
                r = deref(doc, r)
                content = r.get("content") or {}
                if str(code)[0] in "45" and "application/problem+json" not in content:
                    resp_problems.append(f"{where} {code}: not application/problem+json")
                for mt, media in content.items():
                    if not has_example(media):
                        ex_problems.append(f"{where} {code} {mt}")
            body = deref(doc, op.get("requestBody") or {})
            for mt, media in (body.get("content") or {}).items():
                if not has_example(media) and "multipart" not in mt:
                    ex_problems.append(f"{where} request {mt}")

    dupes = sorted({o for o in op_ids if o and op_ids.count(o) > 1})
    if dupes:
        op_problems.append(f"duplicate operationIds {dupes}")
    check("3 operations complete", bool(ops) and not op_problems, f"{len(ops)} operations; issues: {op_problems or 'none'}")
    check("4 path naming", not path_problems, f"issues: {path_problems or 'none'}")
    check("5 responses and problem+json errors", not resp_problems, f"issues: {resp_problems or 'none'}")
    check("6 security applied", bool(schemes) and not sec_problems,
          f"{len(schemes)} scheme(s); issues: {sec_problems or 'none'}")
    check("7 examples present", not ex_problems, f"missing: {ex_problems or 'none'}")

    wanted = {}
    if a.requirements:
        wanted.update(endpoints_in(Path(a.requirements).read_text(encoding="utf-8"), must_rows=True))
    if a.hlsa:
        for k, v in endpoints_in(Path(a.hlsa).read_text(encoding="utf-8"), must_rows=False).items():
            wanted.setdefault(k, v)
    if wanted:
        norm = lambda p: re.sub(r"\{[^}]+\}", "{}", p.rstrip("/"))
        have = {(m, norm(p)) for m, p in ops}
        missing_must = sorted(f"{m.upper()} {p}" for (m, p), must in wanted.items() if must and (m, norm(p)) not in have)
        missing_other = sorted(f"{m.upper()} {p}" for (m, p), must in wanted.items() if not must and (m, norm(p)) not in have)
        check("8 endpoint coverage", not missing_must,
              f"{len(wanted)} endpoints mentioned; missing from FR/US rows: {missing_must or 'none'}"
              + (f"; mentioned elsewhere, not specified (check they are inbound): {missing_other}" if missing_other else ""))
    else:
        print("SKIP  8 endpoint coverage: no --requirements/--hlsa given or no endpoints found")

    try:
        from openapi_spec_validator import validate
        try:
            validate(doc)
            check("9 OpenAPI schema validation", True, "valid")
        except Exception as exc:  # noqa: BLE001
            check("9 OpenAPI schema validation", False, str(exc).splitlines()[0][:300])
    except ImportError:
        print("SKIP  9 OpenAPI schema validation: pip install openapi-spec-validator to enable")

    print(f"\n{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
