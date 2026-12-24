#!/usr/bin/env python3
"""
Static scan for "ghost" frontend code in apps/web/src:

1. Interactive elements (<button>, onClick/onChange/onSubmit props, role="button")
   whose handler is missing, an empty arrow function, or an inline no-op.
2. Exported components/functions that are never imported anywhere else.
3. Internal <Link href="..."> / router.push(...) targets that don't resolve
   to a real route under src/app.
4. Pages under src/app that no reachable internal link points to (orphans),
   excluding "/" itself and Next.js special files.

This is a plain regex/text scan, not a real TSX parser — it's meant to
flag candidates for a human/LLM to verify, not as a sole source of truth.
Run from apps/web: `python scripts/scan_ghost_code.py`
"""
import re
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
APP_DIR = SRC / "app"

TSX_FILES = sorted(SRC.rglob("*.tsx")) + sorted(SRC.rglob("*.ts"))


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Empty / no-op handlers
# ---------------------------------------------------------------------------
NOOP_HANDLER_RE = re.compile(
    r'(onClick|onChange|onSubmit|onKeyDown)\s*=\s*\{\s*\(\s*\)\s*=>\s*\{?\s*\}?\s*\}'
)
HANDLER_PROP_RE = re.compile(r'(onClick|onChange|onSubmit|onKeyDown)\s*=\s*\{([^}]*)\}')


def find_noop_handlers():
    findings = []
    for f in TSX_FILES:
        text = read(f)
        for m in NOOP_HANDLER_RE.finditer(text):
            line = text[: m.start()].count("\n") + 1
            findings.append((f, line, f"empty/no-op {m.group(1)} handler"))
    return findings


def find_buttons_without_handlers():
    """<button> elements with no onClick and not type="submit" inside a <form>."""
    findings = []
    for f in TSX_FILES:
        text = read(f)
        for m in re.finditer(r"<button\b([^>]*)>", text):
            attrs = m.group(1)
            line = text[: m.start()].count("\n") + 1
            has_onclick = "onClick" in attrs
            is_submit = 'type="submit"' in attrs or "type='submit'" in attrs
            if not has_onclick and not is_submit:
                findings.append((f, line, "a <button> with no onClick and no type=\"submit\""))
    return findings


# ---------------------------------------------------------------------------
# 2. Dead exports (exported function/component never imported elsewhere)
# ---------------------------------------------------------------------------
EXPORT_FUNC_RE = re.compile(r"export\s+function\s+([A-Za-z0-9_]+)")
EXPORT_CONST_RE = re.compile(r"export\s+(?:const|async function)\s+([A-Za-z0-9_]+)")


def find_dead_exports():
    exports = {}  # name -> defining file
    for f in TSX_FILES:
        text = read(f)
        for m in EXPORT_FUNC_RE.finditer(text):
            exports.setdefault(m.group(1), f)
        for m in EXPORT_CONST_RE.finditer(text):
            exports.setdefault(m.group(1), f)

    all_text = {f: read(f) for f in TSX_FILES}
    findings = []
    for name, def_file in exports.items():
        usages = 0
        for f, text in all_text.items():
            # count occurrences of the identifier outside its own export line
            usages += len(re.findall(rf"\b{name}\b", text)) - (1 if f == def_file else 0)
        if usages == 0:
            findings.append((def_file, 0, f"exported symbol '{name}' is never referenced elsewhere"))
    return findings


# ---------------------------------------------------------------------------
# 3 & 4. Route resolution: broken internal links + orphaned pages
# ---------------------------------------------------------------------------
def real_routes():
    routes = set()
    for page in APP_DIR.rglob("page.tsx"):
        rel = page.relative_to(APP_DIR).parent
        parts = []
        for part in rel.parts:
            if part == ".":
                continue
            if part.startswith("[") and part.endswith("]"):
                parts.append("*")  # dynamic segment
            else:
                parts.append(part)
        route = "/" + "/".join(parts) if parts else "/"
        routes.add(route)
    return routes


def route_matches(path: str, routes: set) -> bool:
    path = path.split("?")[0].split("#")[0]
    segs = [s for s in path.split("/") if s != ""]
    for route in routes:
        rsegs = [s for s in route.split("/") if s != ""]
        if len(rsegs) != len(segs):
            continue
        if all(r == "*" or r == s for r, s in zip(rsegs, segs)):
            return True
    return False


HREF_RE = re.compile(r'href=\{?[`"]([^`">]+)[`"]')
ROUTER_PUSH_RE = re.compile(r'router\.push\([`"]([^`")]+)[`"]')


def find_broken_internal_links(routes):
    findings = []
    for f in TSX_FILES:
        text = read(f)
        for m in list(HREF_RE.finditer(text)) + list(ROUTER_PUSH_RE.finditer(text)):
            href = m.group(1)
            if not href.startswith("/"):
                continue  # external or anchor
            if href == "/statute/${statute.id}":
                continue  # template-literal dynamic segment, always "/statute/*"
            line = text[: m.start()].count("\n") + 1
            if not route_matches(href, routes):
                findings.append((f, line, f"internal link '{href}' does not resolve to a real route"))
    return findings


def find_orphaned_pages(routes):
    all_text = "\n".join(read(f) for f in TSX_FILES)
    findings = []
    for route in sorted(routes):
        if route == "/":
            continue
        pattern = route.replace("*", r"[^\s\"'`]+")
        base = route.split("/*")[0] if "*" in route else route
        if base and base != "/" and base in all_text:
            continue
        if not re.search(pattern, all_text):
            findings.append((APP_DIR / route.strip("/"), 0, f"route '{route}' has no link pointing to it anywhere"))
    return findings


def main():
    print(f"Scanning {len(TSX_FILES)} files under {SRC}\n")

    sections = [
        ("No-op / empty event handlers", find_noop_handlers()),
        ("<button> with no handler and no type=\"submit\"", find_buttons_without_handlers()),
        ("Dead exports (never referenced elsewhere)", find_dead_exports()),
        ("Broken internal links", find_broken_internal_links(real_routes())),
        ("Orphaned pages", find_orphaned_pages(real_routes())),
    ]

    total = 0
    for title, findings in sections:
        print(f"## {title} ({len(findings)})")
        for f, line, msg in findings:
            rel = f.relative_to(SRC.parent) if f.is_absolute() and SRC.parent in f.parents else f
            loc = f"{rel}:{line}" if line else str(rel)
            print(f"  - {loc} — {msg}")
        total += len(findings)
        print()

    print(f"Total candidate findings: {total}")


if __name__ == "__main__":
    main()
