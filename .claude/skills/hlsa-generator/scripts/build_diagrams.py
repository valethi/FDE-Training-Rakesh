#!/usr/bin/env python3
"""Build a multi-page draw.io file and matching Mermaid diagrams from one JSON spec.

One spec -> one .drawio file (one page per diagram) + one .mmd file per diagram,
so the visual (draw.io) and the engineering (Mermaid) views can never drift apart.

Usage:
    python build_diagrams.py SPEC.json --drawio OUT.drawio --mermaid-dir DIR [--doc HLSA.md]
    python build_diagrams.py SPEC.json --check        # validate the spec only

--doc replaces every line of the form  <!-- mermaid:PAGE_ID -->  in the given
Markdown file with a fenced mermaid block for that page (in place). Lines that
were already expanded (marker followed by a ```mermaid block) are refreshed.

Spec format: see references/spec-format.md. Standard library only.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# ----------------------------------------------------------------------------
# Layout constants (draw.io pixels)
# ----------------------------------------------------------------------------
MARGIN = 40
COL_W = 230          # grid column width
ROW_H = 150          # grid row height
NODE_W = 170
NODE_H = 70
GROUP_PAD = 22
GROUP_LABEL = 28
SEQ_COL = 210
SEQ_HEAD = 50
SEQ_FIRST = 90       # y offset of first message below header top
SEQ_STEP = 48

# type -> (drawio style, mermaid classDef fill, stroke, font colour)
NODE_TYPES = {
    "person":          ("shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fillColor=#dae8fc;strokeColor=#6c8ebf;", "#dae8fc", "#6c8ebf", "#000"),
    "system":          ("rounded=1;whiteSpace=wrap;html=1;fillColor=#1168bd;strokeColor=#0b4884;fontColor=#ffffff;fontStyle=1;", "#1168bd", "#0b4884", "#fff"),
    "external_system": ("rounded=1;whiteSpace=wrap;html=1;fillColor=#999999;strokeColor=#6b6b6b;fontColor=#ffffff;", "#999999", "#6b6b6b", "#fff"),
    "service":         ("rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;", "#dae8fc", "#6c8ebf", "#000"),
    "ui":              ("rounded=1;whiteSpace=wrap;html=1;fillColor=#ffe6cc;strokeColor=#d79b00;", "#ffe6cc", "#d79b00", "#000"),
    "ai":              ("shape=hexagon;perimeter=hexagonPerimeter2;whiteSpace=wrap;html=1;size=0.15;fillColor=#d5e8d4;strokeColor=#82b366;", "#d5e8d4", "#82b366", "#000"),
    "datastore":       ("shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=12;fillColor=#fff2cc;strokeColor=#d6b656;", "#fff2cc", "#d6b656", "#000"),
    "queue":           ("shape=process;whiteSpace=wrap;html=1;backgroundOutline=1;fillColor=#e1d5e7;strokeColor=#9673a6;", "#e1d5e7", "#9673a6", "#000"),
    "security":        ("rounded=1;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;", "#f8cecc", "#b85450", "#000"),
    "decision":        ("rhombus;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;", "#fff2cc", "#d6b656", "#000"),
    "note":            ("shape=note;whiteSpace=wrap;html=1;size=14;fillColor=#fffde7;strokeColor=#bdb76b;align=left;spacingLeft=6;", "#fffde7", "#bdb76b", "#000"),
    "entity":          ("rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacingLeft=6;fillColor=#f5f5f5;strokeColor=#666666;", "#f5f5f5", "#666666", "#000"),
    "state":           ("rounded=1;arcSize=40;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;", "#dae8fc", "#6c8ebf", "#000"),
    "start":           ("ellipse;html=1;fillColor=#000000;strokeColor=#000000;", "#000", "#000", "#fff"),
    "end":             ("ellipse;html=1;shape=doubleEllipse;fillColor=#000000;strokeColor=#000000;", "#000", "#000", "#fff"),
}

GROUP_STYLES = {
    "boundary": "rounded=1;whiteSpace=wrap;html=1;dashed=1;fillColor=none;strokeColor=#1168bd;verticalAlign=top;align=left;spacingLeft=8;fontStyle=1;fontColor=#1168bd;",
    "zone":     "rounded=0;whiteSpace=wrap;html=1;dashed=1;dashPattern=8 4;fillColor=#fff5f5;strokeColor=#b85450;verticalAlign=top;align=left;spacingLeft=8;fontStyle=1;fontColor=#b85450;",
    "cloud":    "rounded=1;whiteSpace=wrap;html=1;fillColor=#f5faff;strokeColor=#6c8ebf;verticalAlign=top;align=left;spacingLeft=8;fontStyle=1;",
    "network":  "rounded=0;whiteSpace=wrap;html=1;fillColor=#f9f9f9;strokeColor=#999999;verticalAlign=top;align=left;spacingLeft=8;fontStyle=1;",
    "layer":    "rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor=none;strokeColor=#999999;verticalAlign=top;align=left;spacingLeft=8;fontStyle=2;",
}

EDGE_STYLES = {
    "sync":  "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;",
    "async": "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=open;dashed=1;",
    "data":  "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=classic;strokeColor=#d6b656;",
    "bidi":  "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;startArrow=block;endFill=1;startFill=1;",
}

ER_LEFT = {"||": "ERmandOne", "|o": "ERzeroToOne", "}|": "ERoneToMany", "}o": "ERzeroToMany"}
ER_RIGHT = {"||": "ERmandOne", "o|": "ERzeroToOne", "|{": "ERoneToMany", "o{": "ERzeroToMany"}

RESERVED = {"end", "graph", "subgraph", "flowchart", "style", "class", "classdef", "click", "state", "note", "direction", "default"}
PAGE_KINDS = {"graph", "sequence", "er", "state"}
FRAGMENT_KINDS = {"alt", "opt", "loop", "par", "critical", "break"}


class SpecError(Exception):
    pass


# ----------------------------------------------------------------------------
# Validation
# ----------------------------------------------------------------------------
def validate(spec: dict) -> list[str]:
    errs: list[str] = []
    if not isinstance(spec.get("pages"), list) or not spec["pages"]:
        return ["spec.pages must be a non-empty list"]
    page_ids = set()
    for pi, page in enumerate(spec["pages"]):
        where = f"page[{pi}] ({page.get('id', '?')})"
        pid = page.get("id")
        if not pid or not re.fullmatch(r"[A-Za-z0-9_-]+", str(pid)):
            errs.append(f"{where}: id missing or not [A-Za-z0-9_-]")
        if pid in page_ids:
            errs.append(f"{where}: duplicate page id")
        page_ids.add(pid)
        if not page.get("name"):
            errs.append(f"{where}: name missing")
        kind = page.get("kind", "graph")
        if kind not in PAGE_KINDS:
            errs.append(f"{where}: kind must be one of {sorted(PAGE_KINDS)}")
            continue
        if kind == "sequence":
            parts = page.get("participants") or []
            ids = [p.get("id") for p in parts]
            if not parts:
                errs.append(f"{where}: sequence needs participants")
            if len(ids) != len(set(ids)):
                errs.append(f"{where}: duplicate participant ids")
            msgs = page.get("messages") or []
            if not msgs:
                errs.append(f"{where}: sequence needs messages")
            for mi, m in enumerate(msgs):
                for end in ("from", "to"):
                    if m.get(end) not in ids:
                        errs.append(f"{where}: message[{mi}].{end} '{m.get(end)}' is not a participant")
                if m.get("kind", "sync") not in {"sync", "async", "return"}:
                    errs.append(f"{where}: message[{mi}].kind must be sync|async|return")
            for fi, f in enumerate(page.get("fragments") or []):
                if f.get("kind") not in FRAGMENT_KINDS:
                    errs.append(f"{where}: fragment[{fi}].kind must be one of {sorted(FRAGMENT_KINDS)}")
                s, e = f.get("start"), f.get("end")
                if not (isinstance(s, int) and isinstance(e, int) and 0 <= s <= e < len(msgs)):
                    errs.append(f"{where}: fragment[{fi}] start/end must be message indexes with start<=end")
                for el in f.get("else") or []:
                    if not (isinstance(el.get("at"), int) and s is not None and e is not None and s < el["at"] <= e):
                        errs.append(f"{where}: fragment[{fi}].else.at must be inside (start, end]")
            fr = [f for f in (page.get("fragments") or []) if isinstance(f.get("start"), int) and isinstance(f.get("end"), int)]
            for a_i, a in enumerate(fr):
                for b in fr[a_i + 1:]:
                    disjoint = a["end"] < b["start"] or b["end"] < a["start"]
                    nested = (a["start"] <= b["start"] and b["end"] <= a["end"]) or (b["start"] <= a["start"] and a["end"] <= b["end"])
                    if not (disjoint or nested):
                        errs.append(f"{where}: fragments '{a.get('label', a.get('kind'))}' and '{b.get('label', b.get('kind'))}' "
                                    f"partly overlap; fragments must be disjoint or fully nested")
            for f in fr:
                for el in f.get("else") or []:
                    at = el.get("at")
                    for g in fr:
                        if g is not f and f["start"] <= g["start"] and g["end"] <= f["end"] and isinstance(at, int) and g["start"] < at <= g["end"]:
                            errs.append(f"{where}: else at message {at} of '{f.get('label', f['kind'])}' falls inside nested fragment "
                                        f"'{g.get('label', g['kind'])}'; end the nested fragment before the branch starts")
            for ni, n in enumerate(page.get("notes") or []):
                if not isinstance(n.get("at"), int) or not (0 <= n["at"] < len(msgs)):
                    errs.append(f"{where}: note[{ni}].at must be a message index")
                for o in n.get("over") or []:
                    if o not in ids:
                        errs.append(f"{where}: note[{ni}] over unknown participant '{o}'")
            continue
        nodes = page.get("nodes") or []
        if not nodes:
            errs.append(f"{where}: needs nodes")
        node_ids = [n.get("id") for n in nodes]
        if len(node_ids) != len(set(node_ids)):
            errs.append(f"{where}: duplicate node ids")
        group_ids = {g.get("id") for g in page.get("groups") or []}
        for g in page.get("groups") or []:
            if g.get("style", "boundary") not in GROUP_STYLES:
                errs.append(f"{where}: group '{g.get('id')}' style must be one of {sorted(GROUP_STYLES)}")
            if g.get("parent") and g["parent"] not in group_ids:
                errs.append(f"{where}: group '{g.get('id')}' parent '{g['parent']}' unknown")
        for n in nodes:
            t = n.get("type", "service")
            if t not in NODE_TYPES:
                errs.append(f"{where}: node '{n.get('id')}' type '{t}' unknown; use one of {sorted(NODE_TYPES)}")
            if not isinstance(n.get("row"), (int, float)) or not isinstance(n.get("col"), (int, float)):
                errs.append(f"{where}: node '{n.get('id')}' needs numeric row and col")
            if n.get("group") and n["group"] not in group_ids:
                errs.append(f"{where}: node '{n.get('id')}' group '{n['group']}' unknown")
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", str(n.get("id", ""))):
                errs.append(f"{where}: node id '{n.get('id')}' must match [A-Za-z][A-Za-z0-9_]*")
            if str(n.get("id", "")).lower() in RESERVED:
                errs.append(f"{where}: node id '{n.get('id')}' is a mermaid keyword; rename it")
        positions = [(n.get("row"), n.get("col")) for n in nodes]
        dupes = {p for p in positions if positions.count(p) > 1}
        if dupes:
            errs.append(f"{where}: nodes overlap at (row, col) {sorted(dupes)}")
        for ei, e in enumerate(page.get("edges") or []):
            for end in ("from", "to"):
                if e.get(end) not in node_ids:
                    errs.append(f"{where}: edge[{ei}].{end} '{e.get(end)}' is not a node")
            if kind == "er":
                card = e.get("cardinality", "||--o{")
                if len(card) != 6 or card[:2] not in ER_LEFT or card[-2:] not in ER_RIGHT or card[2:4] not in ("--", ".."):
                    errs.append(f"{where}: edge[{ei}].cardinality '{card}' is not a mermaid ER token like '||--o{{'")
            elif e.get("kind", "sync") not in EDGE_STYLES:
                errs.append(f"{where}: edge[{ei}].kind must be one of {sorted(EDGE_STYLES)}")
    return errs


# ----------------------------------------------------------------------------
# draw.io
# ----------------------------------------------------------------------------
def _html_label(text: str) -> str:
    return html.escape(str(text), quote=False).replace("\n", "<br>")


def _entity_label(node: dict) -> str:
    title = f"<b>{_html_label(node.get('label', node['id']))}</b>"
    rows = []
    for a in node.get("attributes") or []:
        if isinstance(a, str):
            rows.append(_html_label(a))
        else:
            key = f" <i>{_html_label(a['key'])}</i>" if a.get("key") else ""
            rows.append(f"{_html_label(a.get('name', ''))}: {_html_label(a.get('type', ''))}{key}")
    return title + ("<hr>" + "<br>".join(rows) if rows else "")


def _cell(root, cid, value="", style="", vertex=False, edge=False, parent="1", source=None, target=None):
    c = ET.SubElement(root, "mxCell", id=cid, value=value, style=style, parent=parent)
    if vertex:
        c.set("vertex", "1")
    if edge:
        c.set("edge", "1")
    if source:
        c.set("source", source)
    if target:
        c.set("target", target)
    return c


def _geom(cell, x, y, w, h):
    ET.SubElement(cell, "mxGeometry", x=f"{x:.0f}", y=f"{y:.0f}", width=f"{w:.0f}", height=f"{h:.0f}", **{"as": "geometry"})


def _node_box(n: dict):
    t = n.get("type", "service")
    w, h = n.get("w", NODE_W), n.get("h", NODE_H)
    if t == "person":
        w, h = n.get("w", 40), n.get("h", 70)
    elif t in ("start", "end"):
        w, h = 30, 30
    elif t == "decision":
        w, h = n.get("w", 140), n.get("h", 80)
    elif t == "entity":
        w = n.get("w", 210)
        h = n.get("h", 34 + 18 * len(n.get("attributes") or []))
    cx = MARGIN + n["col"] * COL_W + NODE_W / 2 + GROUP_PAD
    cy = MARGIN + n["row"] * ROW_H + NODE_H / 2 + GROUP_LABEL + GROUP_PAD
    return cx - w / 2, cy - h / 2, w, h


def _group_depth(groups: dict, gid: str) -> int:
    d, g = 0, groups[gid]
    while g.get("parent"):
        d, g = d + 1, groups[g["parent"]]
    return d


def _group_ancestors(groups: dict, gid) -> set:
    out = set()
    while gid:
        out.add(gid)
        gid = groups[gid].get("parent")
    return out


def _layout_graph(page: dict):
    """Compute node boxes and group boxes (x, y, w, h) for a graph/er/state page."""
    boxes = {n["id"]: _node_box(n) for n in page["nodes"]}
    groups = {g["id"]: g for g in page.get("groups") or []}

    def depth(gid):
        return _group_depth(groups, gid)

    gbox: dict[str, tuple] = {}
    for gid in sorted(groups, key=depth, reverse=True):
        members = [boxes[n["id"]] for n in page["nodes"] if n.get("group") == gid]
        members += [gbox[c] for c, g in groups.items() if g.get("parent") == gid and c in gbox]
        if not members:
            continue
        x0 = min(b[0] for b in members) - GROUP_PAD
        y0 = min(b[1] for b in members) - GROUP_PAD - GROUP_LABEL
        x1 = max(b[0] + b[2] for b in members) + GROUP_PAD
        y1 = max(b[1] + b[3] for b in members) + GROUP_PAD
        gbox[gid] = (x0, y0, x1 - x0, y1 - y0)

    # keep everything below the page title and inside the left margin
    all_boxes = list(boxes.values()) + list(gbox.values())
    dx = max(0, 20 - min(b[0] for b in all_boxes))
    dy = max(0, 60 - min(b[1] for b in all_boxes))
    if dx or dy:
        boxes = {k: (b[0] + dx, b[1] + dy, b[2], b[3]) for k, b in boxes.items()}
        gbox = {k: (b[0] + dx, b[1] + dy, b[2], b[3]) for k, b in gbox.items()}
    return boxes, gbox, groups


def _intersects(a, b, slack=2):
    return (min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > slack and
            min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > slack)


def layout_problems(spec: dict) -> tuple[list[str], list[str]]:
    """Errors: a group box drawn over a node or group that does not belong to it.
    Warnings: pages likely too crowded to read."""
    errs, warns = [], []
    for page in spec["pages"]:
        kind = page.get("kind", "graph")
        if kind == "sequence":
            if len(page["participants"]) > 8:
                warns.append(f"page '{page['id']}': {len(page['participants'])} participants; consider splitting the flow")
            continue
        boxes, gbox, groups = _layout_graph(page)
        for n in page["nodes"]:
            own = _group_ancestors(groups, n.get("group"))
            for gid, gb in gbox.items():
                if gid not in own and _intersects(boxes[n["id"]], gb):
                    errs.append(f"page '{page['id']}': group '{gid}' box covers node '{n['id']}' which is not in it; "
                                f"move the node outside the group's rows/cols or move the group's members together")
        ids = list(gbox)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                related = a in _group_ancestors(groups, b) or b in _group_ancestors(groups, a)
                if not related and _intersects(gbox[a], gbox[b]):
                    errs.append(f"page '{page['id']}': groups '{a}' and '{b}' overlap; leave an empty row or column between them")
        if kind == "graph" and len(page["nodes"]) > 20:
            warns.append(f"page '{page['id']}': {len(page['nodes'])} nodes; see 'Crowded pages' in spec-format.md")
    return errs, warns


def _build_graph_page(root, page, pfx):
    kind = page.get("kind", "graph")
    boxes, gbox, groups = _layout_graph(page)

    def depth(gid):
        return _group_depth(groups, gid)

    for gid in sorted(gbox, key=depth):  # outermost drawn first (behind)
        g = groups[gid]
        c = _cell(root, f"{pfx}g-{gid}", _html_label(g.get("label", gid)), GROUP_STYLES[g.get("style", "boundary")], vertex=True)
        _geom(c, *gbox[gid])

    for n in page["nodes"]:
        t = n.get("type", "service")
        label = _entity_label(n) if t == "entity" else _html_label(n.get("label", n["id"]) if t not in ("start", "end") else "")
        if n.get("tech") and t != "entity":
            label += f"<br><font style=\"font-size:10px\">[{_html_label(n['tech'])}]</font>"
        c = _cell(root, f"{pfx}n-{n['id']}", label, NODE_TYPES[t][0], vertex=True)
        _geom(c, *boxes[n["id"]])

    for i, e in enumerate(page.get("edges") or []):
        if kind == "er":
            card = e.get("cardinality", "||--o{")
            style = (f"edgeStyle=entityRelationEdgeStyle;html=1;fontSize=11;startArrow={ER_LEFT[card[:2]]};"
                     f"endArrow={ER_RIGHT[card[-2:]]};startFill=0;endFill=0;" + ("dashed=1;" if card[2:4] == ".." else ""))
        else:
            style = EDGE_STYLES[e.get("kind", "sync")] + "fontSize=11;labelBackgroundColor=#ffffff;"
        label = e.get("label", "")
        if e.get("tech"):
            label = f"{label}\n[{e['tech']}]" if label else f"[{e['tech']}]"
        c = _cell(root, f"{pfx}e{i}", _html_label(label), style, edge=True,
                  source=f"{pfx}n-{e['from']}", target=f"{pfx}n-{e['to']}")
        ET.SubElement(c, "mxGeometry", relative="1", **{"as": "geometry"})

    # legend of node types used (graph pages only)
    if kind == "graph" and page.get("legend", True):
        used = []
        for n in page["nodes"]:
            t = n.get("type", "service")
            if t not in used and t not in ("note",):
                used.append(t)
        right = max([b[0] + b[2] for b in boxes.values()] + [g[0] + g[2] for g in gbox.values()])
        top = MARGIN
        title = _cell(root, f"{pfx}legend", "<b>Legend</b>", "text;html=1;align=left;verticalAlign=top;", vertex=True)
        _geom(title, right + 60, top, 150, 20)
        for k, t in enumerate(used):
            style = NODE_TYPES[t][0]
            sw, sh = (20, 30) if t == "person" else (36, 22)
            c = _cell(root, f"{pfx}lg-{t}", "", style, vertex=True)
            _geom(c, right + 60, top + 28 + k * 34, sw, sh)
            lbl = _cell(root, f"{pfx}lgt-{t}", t.replace("_", " "), "text;html=1;align=left;verticalAlign=middle;fontSize=11;", vertex=True)
            _geom(lbl, right + 104, top + 28 + k * 34, 120, 22)


def _build_sequence_page(root, page, pfx):
    parts = page["participants"]
    msgs = page["messages"]
    xcenter = {p["id"]: MARGIN + 60 + i * SEQ_COL + 80 for i, p in enumerate(parts)}
    top = MARGIN + (40 if page.get("fragments") else 0)
    height = SEQ_FIRST + SEQ_STEP * (len(msgs) + 1)

    for p in parts:
        t = p.get("type", "service")
        fill = NODE_TYPES.get(t, NODE_TYPES["service"])
        style = (f"shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;html=1;container=1;collapsible=0;"
                 f"recursiveResize=0;outlineConnect=0;size={SEQ_HEAD};fillColor={fill[1]};strokeColor={fill[2]};fontColor={fill[3]};")
        if t == "person":
            style = (f"shape=umlLifeline;participant=umlActor;perimeter=lifelinePerimeter;whiteSpace=wrap;html=1;container=1;"
                     f"collapsible=0;recursiveResize=0;verticalAlign=top;spacingTop=36;outlineConnect=0;size={SEQ_HEAD};fillColor={fill[1]};strokeColor={fill[2]};")
        c = _cell(root, f"{pfx}p-{p['id']}", _html_label(p.get("label", p["id"])), style, vertex=True)
        w = 30 if t == "person" else 160
        _geom(c, xcenter[p["id"]] - w / 2, top, w, height)

    def msg_y(i):
        return top + SEQ_FIRST + i * SEQ_STEP

    left = min(xcenter.values()) - 100
    right = max(xcenter.values()) + 100
    for fi, f in enumerate(page.get("fragments") or []):
        # frames end before the next message's frame starts (SEQ_STEP=48 > 26 + 18)
        y0 = msg_y(f["start"]) - 26
        y1 = msg_y(f["end"]) + 18
        lab = f"{f['kind']}" + (f" [{f['label']}]" if f.get("label") else "")
        inset = 8 * f.get("depth", 0)
        c = _cell(root, f"{pfx}f{fi}", _html_label(lab),
                  "shape=umlFrame;whiteSpace=wrap;html=1;width=120;height=24;fillColor=none;strokeColor=#666666;fontSize=11;align=left;spacingLeft=4;",
                  vertex=True)
        _geom(c, left + inset, y0 + inset, right - left - 2 * inset, y1 - y0 - 2 * inset)
        for ei, el in enumerate(f.get("else") or []):
            ly = msg_y(el["at"]) - 26
            line = _cell(root, f"{pfx}f{fi}el{ei}", _html_label(f"[{el.get('label', 'else')}]"),
                         "endArrow=none;dashed=1;html=1;strokeColor=#666666;fontSize=11;align=left;verticalAlign=bottom;labelBackgroundColor=none;",
                         edge=True)
            g = ET.SubElement(line, "mxGeometry", relative="1", x="-0.9", **{"as": "geometry"})
            ET.SubElement(g, "mxPoint", x=f"{left:.0f}", y=f"{ly:.0f}", **{"as": "sourcePoint"})
            ET.SubElement(g, "mxPoint", x=f"{right:.0f}", y=f"{ly:.0f}", **{"as": "targetPoint"})

    for ni, n in enumerate(page.get("notes") or []):
        xs = [xcenter[o] for o in n["over"]]
        y = msg_y(n["at"]) - 24
        c = _cell(root, f"{pfx}nt{ni}", _html_label(n["text"]), NODE_TYPES["note"][0] + "fontSize=10;", vertex=True)
        _geom(c, min(xs) - 70, y - 4, max(xs) - min(xs) + 140, 22)

    for i, m in enumerate(msgs):
        k = m.get("kind", "sync")
        style = {"sync": "html=1;endArrow=block;endFill=1;",
                 "async": "html=1;endArrow=open;endFill=0;",
                 "return": "html=1;endArrow=open;dashed=1;endFill=0;"}[k]
        style += "fontSize=11;verticalAlign=bottom;labelBackgroundColor=#ffffff;"
        label = (f"{i + 1}. " if page.get("autonumber", True) else "") + str(m.get("label", ""))
        y = msg_y(i)
        x0, x1 = xcenter[m["from"]], xcenter[m["to"]]
        c = _cell(root, f"{pfx}m{i}", _html_label(label), style, edge=True)
        g = ET.SubElement(c, "mxGeometry", relative="1", **{"as": "geometry"})
        if m["from"] == m["to"]:
            ET.SubElement(g, "mxPoint", x=f"{x0:.0f}", y=f"{y - 8:.0f}", **{"as": "sourcePoint"})
            ET.SubElement(g, "mxPoint", x=f"{x0:.0f}", y=f"{y + 12:.0f}", **{"as": "targetPoint"})
            arr = ET.SubElement(g, "Array", **{"as": "points"})
            ET.SubElement(arr, "mxPoint", x=f"{x0 + 40:.0f}", y=f"{y - 8:.0f}")
            ET.SubElement(arr, "mxPoint", x=f"{x0 + 40:.0f}", y=f"{y + 12:.0f}")
        else:
            ET.SubElement(g, "mxPoint", x=f"{x0:.0f}", y=f"{y:.0f}", **{"as": "sourcePoint"})
            ET.SubElement(g, "mxPoint", x=f"{x1:.0f}", y=f"{y:.0f}", **{"as": "targetPoint"})


def build_drawio(spec: dict) -> str:
    mxfile = ET.Element("mxfile", host="app.diagrams.net", agent="hlsa-generator", type="device")
    for pi, page in enumerate(spec["pages"]):
        diagram = ET.SubElement(mxfile, "diagram", id=f"page-{page['id']}", name=page["name"])
        model = ET.SubElement(diagram, "mxGraphModel", dx="1400", dy="900", grid="1", gridSize="10", guides="1",
                              tooltips="1", connect="1", arrows="1", fold="1", page="1", pageScale="1",
                              pageWidth="1654", pageHeight="1169", math="0", shadow="0")
        root = ET.SubElement(model, "root")
        ET.SubElement(root, "mxCell", id="0")
        ET.SubElement(root, "mxCell", id="1", parent="0")
        pfx = f"p{pi}-"
        # page title
        t = _cell(root, f"{pfx}title", f"<b>{_html_label(page['name'])}</b>"
                  + (f"<br><font style=\"font-size:11px\">{_html_label(page['description'])}</font>" if page.get("description") else ""),
                  "text;html=1;align=left;verticalAlign=top;fontSize=16;", vertex=True)
        _geom(t, MARGIN, 0, 900, 40)
        if page.get("kind", "graph") == "sequence":
            _build_sequence_page(root, page, pfx)
        else:
            _build_graph_page(root, page, pfx)
    ET.indent(mxfile)
    return ET.tostring(mxfile, encoding="unicode")


# ----------------------------------------------------------------------------
# Mermaid
# ----------------------------------------------------------------------------
def _mq(text: str) -> str:
    """Quote a label for mermaid."""
    return '"' + str(text).replace('"', "#quot;").replace("\n", "<br/>") + '"'


MERMAID_SHAPES = {
    "person": ("([", "])"), "system": ("[", "]"), "external_system": ("[", "]"), "service": ("[", "]"),
    "ui": ("[", "]"), "ai": ("{{", "}}"), "datastore": ("[(", ")]"), "queue": ("[[", "]]"),
    "security": ("[", "]"), "decision": ("{", "}"), "note": (">", "]"), "entity": ("[", "]"),
    "state": ("(", ")"), "start": ("((", "))"), "end": ("(((", ")))"),
}


def _mermaid_graph(page: dict) -> str:
    direction = page.get("direction", "LR")
    lines = [f"flowchart {direction}"]
    groups = {g["id"]: g for g in page.get("groups") or []}
    by_group: dict = {}
    for n in page["nodes"]:
        by_group.setdefault(n.get("group"), []).append(n)

    def node_line(n, ind):
        t = n.get("type", "service")
        o, c = MERMAID_SHAPES[t]
        label = n.get("label", n["id"])
        if n.get("tech"):
            label += f"\n[{n['tech']}]"
        return f"{ind}{n['id']}{o}{_mq(label)}{c}:::t_{t}"

    def emit_group(gid, ind):
        g = groups[gid]
        lines.append(f"{ind}subgraph {gid}[{_mq(g.get('label', gid))}]")
        for child_id, child in groups.items():
            if child.get("parent") == gid:
                emit_group(child_id, ind + "  ")
        for n in by_group.get(gid, []):
            lines.append(node_line(n, ind + "  "))
        lines.append(f"{ind}end")

    for n in by_group.get(None, []):
        lines.append(node_line(n, "  "))
    for gid, g in groups.items():
        if not g.get("parent"):
            emit_group(gid, "  ")
    arrows = {"sync": "-->", "async": "-.->", "data": "==>", "bidi": "<-->"}
    for e in page.get("edges") or []:
        a = arrows[e.get("kind", "sync")]
        label = e.get("label", "")
        if e.get("tech"):
            label = f"{label} [{e['tech']}]".strip()
        lines.append(f"  {e['from']} {a}" + (f"|{_mq(label)}|" if label else "") + f" {e['to']}")
    used = sorted({n.get("type", "service") for n in page["nodes"]})
    for t in used:
        _, fill, stroke, font = NODE_TYPES[t]
        lines.append(f"  classDef t_{t} fill:{fill},stroke:{stroke},color:{font}")
    for gid, g in groups.items():
        if g.get("style") == "zone":
            lines.append(f"  style {gid} fill:#fff5f5,stroke:#b85450,stroke-dasharray:6 3")
    return "\n".join(lines)


def _mermaid_sequence(page: dict) -> str:
    lines = ["sequenceDiagram"]
    if page.get("autonumber", True):
        lines.append("  autonumber")
    for p in page["participants"]:
        kw = "actor" if p.get("type") == "person" else "participant"
        label = str(p.get("label", p["id"])).replace("\n", " ")
        lines.append(f"  {kw} {p['id']} as {label}")
    frags = page.get("fragments") or []
    notes = page.get("notes") or []
    arrows = {"sync": "->>", "async": "-)", "return": "-->>"}
    for i, m in enumerate(page["messages"]):
        # an enclosing fragment's else/and branch must be emitted before any fragment that opens at this message
        for f in frags:
            for el in f.get("else") or []:
                if el["at"] == i:
                    kw = "and" if f["kind"] == "par" else "else"
                    lines.append(f"  {kw} {el.get('label', '')}".rstrip())
        for f in sorted([f for f in frags if f["start"] == i], key=lambda f: f["end"], reverse=True):
            lines.append(f"  {f['kind']} {f.get('label', '')}".rstrip())
        for n in notes:
            if n["at"] == i:
                lines.append(f"  Note over {','.join(n['over'])}: {n['text']}")
        label = str(m.get("label", "")).replace("\n", " ").replace(";", ",")
        lines.append(f"  {m['from']}{arrows[m.get('kind', 'sync')]}{m['to']}: {label}")
        for f in sorted([f for f in frags if f["end"] == i], key=lambda f: f["start"], reverse=True):
            lines.append("  end")
    return "\n".join(lines)


def _mermaid_er(page: dict) -> str:
    lines = ["erDiagram"]
    for n in page["nodes"]:
        attrs = n.get("attributes") or []
        if not attrs:
            lines.append(f"  {n['id']}")
            continue
        lines.append(f"  {n['id']} {{")
        for a in attrs:
            if isinstance(a, str):
                parts = a.split()
                a = {"name": parts[0], "type": parts[1] if len(parts) > 1 else "string"}
            typ = re.sub(r"[^A-Za-z0-9_]", "_", str(a.get("type", "string"))) or "string"
            name = re.sub(r"[^A-Za-z0-9_]", "_", str(a.get("name", "field")))
            key = f" {a['key']}" if a.get("key") in ("PK", "FK", "UK") else ""
            lines.append(f"    {typ} {name}{key}")
        lines.append("  }")
    for e in page.get("edges") or []:
        lines.append(f"  {e['from']} {e.get('cardinality', '||--o{')} {e['to']} : {_mq(e.get('label', 'relates'))}")
    return "\n".join(lines)


def _mermaid_state(page: dict) -> str:
    lines = ["stateDiagram-v2"]
    ref = {}
    for n in page["nodes"]:
        t = n.get("type", "state")
        if t in ("start", "end"):
            ref[n["id"]] = "[*]"
        else:
            ref[n["id"]] = n["id"]
            lines.append(f"  state {_mq(n.get('label', n['id']))} as {n['id']}")
    for e in page.get("edges") or []:
        label = f" : {e['label']}" if e.get("label") else ""
        lines.append(f"  {ref[e['from']]} --> {ref[e['to']]}{label}")
    return "\n".join(lines)


def build_mermaid(page: dict) -> str:
    kind = page.get("kind", "graph")
    body = {"graph": _mermaid_graph, "sequence": _mermaid_sequence,
            "er": _mermaid_er, "state": _mermaid_state}[kind](page)
    return f"---\ntitle: {page['name']}\n---\n{body}\n"


def inject_doc(doc: Path, mermaid: dict[str, str]) -> tuple[list[str], list[str]]:
    """Replace <!-- mermaid:ID --> markers (and any block already under them)."""
    text = doc.read_text(encoding="utf-8")
    missing = []
    pattern = re.compile(r"<!-- mermaid:([A-Za-z0-9_-]+) -->(?:\r?\n```mermaid\r?\n.*?\r?\n```)?", re.S)

    def repl(m):
        pid = m.group(1)
        if pid not in mermaid:
            missing.append(pid)
            return m.group(0)
        return f"<!-- mermaid:{pid} -->\n```mermaid\n{mermaid[pid].rstrip()}\n```"

    doc.write_text(pattern.sub(repl, text), encoding="utf-8")
    found = set(pattern.findall(text))
    unused = [p for p in mermaid if p not in found]
    return missing, unused


def mermaid_check(mermaid: dict[str, str]) -> int:
    """Render each diagram with mermaid-cli in a temp dir; nothing is written next to the outputs."""
    import shutil
    import subprocess
    import tempfile
    npx = shutil.which("npx")
    if not npx:
        print("  Mermaid check skipped: Node.js/npx not found", file=sys.stderr)
        return 0
    print(f"Rendering {len(mermaid)} Mermaid diagrams with mermaid-cli "
          f"(the first run downloads it; expect 1-5 minutes, so allow a long timeout)...", flush=True)
    failed = []
    with tempfile.TemporaryDirectory() as tmp:
        # fast path: one mermaid-cli process renders every diagram embedded in a markdown file
        md = Path(tmp) / "all.md"
        md.write_text("\n\n".join(f"```mermaid\n{t}\n```" for t in mermaid.values()), encoding="utf-8")
        try:
            r = subprocess.run([npx, "-y", "@mermaid-js/mermaid-cli@11", "-q", "-i", str(md), "-o", str(Path(tmp) / "all-out.md")],
                               capture_output=True, text=True, timeout=600)
            if r.returncode == 0 and len(list(Path(tmp).glob("all-out-*.svg"))) == len(mermaid):
                print(f"Mermaid check: {len(mermaid)}/{len(mermaid)} diagrams render")
                return 0
        except (subprocess.TimeoutExpired, OSError):
            pass
        print("  batch render failed; checking diagrams one by one to find the culprit", flush=True)
        for pid, text in mermaid.items():
            src, out = Path(tmp) / f"{pid}.mmd", Path(tmp) / f"{pid}.svg"
            src.write_text(text, encoding="utf-8")
            try:
                r = subprocess.run([npx, "-y", "@mermaid-js/mermaid-cli@11", "-q", "-i", str(src), "-o", str(out)],
                                   capture_output=True, text=True, timeout=180)
                ok = r.returncode == 0 and out.exists()
                err = (r.stderr or r.stdout).strip().splitlines()[-3:] if not ok else []
            except (subprocess.TimeoutExpired, OSError) as e:
                ok, err = False, [str(e)]
            if not ok:
                failed.append(pid)
                print(f"  Mermaid FAIL {pid}: {' | '.join(err)}", file=sys.stderr)
    print(f"Mermaid check: {len(mermaid) - len(failed)}/{len(mermaid)} diagrams render")
    return 1 if failed else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--drawio")
    ap.add_argument("--mermaid-dir")
    ap.add_argument("--doc")
    ap.add_argument("--check", action="store_true", help="validate the spec and layout only")
    ap.add_argument("--mermaid-check", action="store_true",
                    help="also render every Mermaid diagram with mermaid-cli (via npx) in a temp folder to prove it parses")
    args = ap.parse_args(argv)

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    errs = validate(spec)
    if not errs:
        lerrs, warns = layout_problems(spec)
        errs += lerrs
        for w in warns:
            print(f"  WARNING: {w}", file=sys.stderr)
    if errs:
        print("Spec errors:", *errs, sep="\n  - ", file=sys.stderr)
        return 1
    print(f"Spec OK: {len(spec['pages'])} pages")
    if args.mermaid_check:
        rc = mermaid_check({p["id"]: build_mermaid(p) for p in spec["pages"]})
        if rc:
            return rc
    if args.check:
        if args.doc and Path(args.doc).exists():
            found = set(re.findall(r"<!-- mermaid:([A-Za-z0-9_-]+) -->", Path(args.doc).read_text(encoding="utf-8")))
            ids = [p["id"] for p in spec["pages"]]
            for m in sorted(found - set(ids)):
                print(f"  WARNING: doc marker '{m}' has no matching page", file=sys.stderr)
            for pid in ids:
                if pid not in found:
                    print(f"  WARNING: page '{pid}' has no <!-- mermaid:{pid} --> marker in the doc", file=sys.stderr)
        return 0

    mermaid = {p["id"]: build_mermaid(p) for p in spec["pages"]}
    if args.drawio:
        out = Path(args.drawio)
        out.parent.mkdir(parents=True, exist_ok=True)
        xml = build_drawio(spec)
        ET.fromstring(xml)  # sanity: well-formed
        out.write_text(xml, encoding="utf-8")
        print(f"Wrote {out} ({len(spec['pages'])} pages)")
    if args.mermaid_dir:
        d = Path(args.mermaid_dir)
        d.mkdir(parents=True, exist_ok=True)
        for i, p in enumerate(spec["pages"], 1):
            f = d / f"{i:02d}-{p['id']}.mmd"
            f.write_text(mermaid[p["id"]], encoding="utf-8")
        print(f"Wrote {len(mermaid)} .mmd files to {d}")
    if args.doc:
        missing, unused = inject_doc(Path(args.doc), mermaid)
        print(f"Injected mermaid into {args.doc}")
        if missing:
            print(f"  WARNING: markers with no matching page: {missing}", file=sys.stderr)
        if unused:
            print(f"  WARNING: pages not referenced in doc: {unused}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
