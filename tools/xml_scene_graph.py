#!/usr/bin/env python3
"""Conservative XML resource resolver for Teardown map scene graphs.

Only literal XML resource references are resolved. It never evaluates Lua,
guesses built-ins, or computes scene transforms.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET

from scene_transform_inventory import parse_source

PATH_ATTRIBUTES = {"file", "path", "instance", "vox", "model", "script"}
XML_SUFFIXES = {".xml"}


def _safe_relative(value: str):
    value = value.strip().replace("\\", "/")
    if not value:
        return None
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value) or value.startswith("/"):
        return None
    if re.match(r"^[a-zA-Z]:/", value):
        return None
    while value.startswith("./"):
        value = value[2:]
    parts = [p for p in value.split("/") if p not in ("", ".")]
    return "/".join(parts)


def _classify_special(value: str):
    upper = value.strip().replace("\\", "/").upper()
    if upper.startswith(("BUILT-IN:", "BUILTIN:", "BUILT-IN/", "BUILTIN/")):
        return "builtin_unavailable"
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value.strip()) or value.strip().startswith("/"):
        return "absolute_external_unresolved"
    if re.match(r"^[a-zA-Z]:[/\\\\]", value.strip()):
        return "absolute_external_unresolved"
    return None


def resolve_xml_graph(root_dir: Path, entrypoint: str):
    root_dir = root_dir.resolve()
    all_files = sorted(p for p in root_dir.rglob("*") if p.is_file())
    exact = {p.relative_to(root_dir).as_posix(): p for p in all_files}
    folded = {}
    for rel, path in exact.items():
        folded.setdefault(rel.casefold(), []).append(path)

    def resolve(value: str, source: Path):
        special = _classify_special(value)
        if special:
            return {"status": special, "requested": value, "resolved": None}
        rel = _safe_relative(value)
        if rel is None:
            return {"status": "unsafe_or_unresolved_path", "requested": value, "resolved": None}
        candidates = [rel]
        try:
            local_path = (source.parent / rel).resolve()
            local = local_path.relative_to(root_dir).as_posix()
            if local not in candidates:
                candidates.append(local)
        except ValueError:
            return {"status": "unsafe_or_unresolved_path", "requested": value, "resolved": None}
        for candidate in candidates:
            if candidate in exact:
                return {"status": "present", "requested": value,
                        "resolved": candidate, "case_mismatch": False}
            matches = folded.get(candidate.casefold(), [])
            if len(matches) == 1:
                return {"status": "case_mismatch", "requested": value,
                        "resolved": matches[0].relative_to(root_dir).as_posix(),
                        "case_mismatch": True}
            if len(matches) > 1:
                return {"status": "ambiguous_casefold_match", "requested": value,
                        "resolved": [p.relative_to(root_dir).as_posix() for p in matches]}
        return {"status": "missing", "requested": value, "resolved": None}

    entry = _safe_relative(entrypoint)
    if entry is None or ".." in entry.split("/"):
        raise ValueError(f"Unsafe XML entrypoint: {entrypoint}")
    entry_result = resolve(entry, root_dir / "__entry__.xml")
    if entry_result["status"] != "present":
        raise FileNotFoundError(f"XML entrypoint {entrypoint!r} did not resolve: {entry_result}")

    visited = set()
    active = []
    cycles = []
    rows = []
    counts = {}

    def walk(rel: str):
        if rel in active:
            cycles.append(active[active.index(rel):] + [rel])
            return
        if rel in visited:
            return
        visited.add(rel)
        active.append(rel)
        path = exact[rel]
        try:
            parsed, renamed = parse_source(path)
        except Exception as exc:
            head = path.read_bytes()[:32]
            kind = "rtf_mislabeled_as_xml" if head.lstrip().startswith(b"{\\rtf") else "xml_parse_error"
            rows.append({"source_file": rel, "parse_status": kind,
                         "error_type": type(exc).__name__, "error": str(exc)[:500],
                         "references": []})
            active.pop()
            return
        refs = []
        for node in parsed.iter():
            attrs = {renamed.get(k, k): v for k, v in node.attrib.items()}
            for attr, value in attrs.items():
                if attr.lower() not in PATH_ATTRIBUTES or not value.strip():
                    continue
                resolved = resolve(value, path)
                ref = {"element": str(node.tag), "attribute": attr, **resolved}
                refs.append(ref)
                counts[resolved["status"]] = counts.get(resolved["status"], 0) + 1
                target = resolved.get("resolved")
                if resolved["status"] in ("present", "case_mismatch") and isinstance(target, str) and Path(target).suffix.lower() in XML_SUFFIXES:
                    walk(target)
        rows.append({"source_file": rel, "parse_status": "parsed", "references": refs})
        active.pop()

    walk(entry_result["resolved"])
    return {
        "schema_version": 1,
        "entrypoint": entry_result["resolved"],
        "reachable_xml_count": len(visited),
        "xml_files_visited": sorted(visited),
        "dependency_reference_count": sum(counts.values()),
        "dependency_status_counts": counts,
        "cycles": cycles,
        "sources": rows,
        "policy": {
            "literal_paths_only": True,
            "lua_evaluated": False,
            "builtins_resolved": False,
            "world_transforms_computed": False,
            "casefold_matches_are_warnings": True
        }
    }


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--entrypoint", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    report = resolve_xml_graph(Path(args.root), args.entrypoint)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"XML graph: {report['reachable_xml_count']} reachable XML, "
          f"{report['dependency_reference_count']} refs, cycles={len(report['cycles'])}")
    print(json.dumps(report["dependency_status_counts"], sort_keys=True))


if __name__ == "__main__":
    main()
