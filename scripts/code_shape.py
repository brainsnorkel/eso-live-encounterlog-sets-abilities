#!/usr/bin/env python3
"""Print the shape of the app's source: sizes, long functions, branching,
imports between its modules, and names nothing refers to (issues #328 and
#390, part 4). It reads and prints. It changes nothing.

Design: #328 took these figures on 2026-12-07 with a script that stayed in
an untracked folder of one machine, so nobody could take them again the same
way. This is that script, committed, with its definitions unchanged so that
its figures compare with #328's:

- A file's **code lines** are its lines less blank lines, lines that are only
  a comment, and docstring lines (the module's, each class's and each
  function's). A blank or ``#`` line inside a docstring is taken off twice,
  as #328 did, so code lines read low: by 688 lines on v0.53.0 (1.7%) and
  952 on 2026-12-21 (2.0%). Kept, so the figures compare with #328's.
- A function's **body** is its lines from ``def`` to its end, less its
  docstring. Nested functions are counted on their own and inside their
  parent.
- **Branches** are 1 plus every ``if``, loop, ``try``, ``with``, ``except``,
  boolean operator, conditional expression, comprehension and ``match`` in
  the function, nested functions included.
- **Nesting** is the deepest run of ``if``, loop, ``try``, ``with`` and
  ``match`` statements inside one another.
- **An import cycle** is a group of the app's modules that import one
  another, directly or through others, counting imports inside functions.
- **Never referred to** means the function's name appears once in all of
  ``src/``, ``tests/``, ``scripts/`` and ``esolog-tail.spec``: its own
  ``def``. **Tests or scripts only** means once in ``src/`` but more than
  once in all. Both are found by name, so they are candidates, not
  verdicts: a name reached through ``getattr``, a Qt override or a signal is
  used without being written twice.

It adds four counts #328 and #390 gave in their text: ``fields[<number>]``
in ``esolog_tail.py``, the lines that use the terminal colours (``Fore.``
and ``Style.``), ``_console(`` calls, and broad handlers (``except
Exception`` and a bare ``except``).

On v0.53.0 it prints what #328's own run printed (its ``shape.txt``),
including 9 functions never referred to and 31 referred to by tests or
scripts only; #328's text says six of the nine, having read them. Measured
on 2026-12-21, main 42e57ffb (v0.72.1), against v0.53.0: see the comment of
#390's part 4. Nesting counts an ``elif`` as one level deeper, as the
syntax tree has it, so a long ``elif`` chain reads as deep nesting
(``process_log_entry``, 25).
"""

from __future__ import annotations

import argparse
import ast
import collections
import hashlib
import os
import re
import sys

BRANCH = (
    ast.If, ast.For, ast.While, ast.Try, ast.With, ast.BoolOp, ast.IfExp,
    ast.ExceptHandler, ast.comprehension, ast.Match,
)
NESTING = (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.Match)
FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)
MEASURING = {"code_shape.py", "maintenance_facts.py", "test_maintenance_scripts.py"}
BUCKETS = ((0, 20), (21, 50), (51, 100), (101, 200), (201, 400), (401, None))


def py_files(top: str):
    """Every ``.py`` file under ``top``, sorted, skipping ``__pycache__``."""
    found = []
    for folder, dirs, files in os.walk(top):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        found.extend(os.path.join(folder, f) for f in files if f.endswith(".py"))
    return sorted(found)


def docstring_lines(node) -> int:
    """Lines of the docstring that opens ``node``'s body, or 0."""
    body = getattr(node, "body", None)
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(getattr(body[0], "value", None), ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        return body[0].end_lineno - body[0].lineno + 1
    return 0


def branches(node) -> int:
    return 1 + sum(1 for sub in ast.walk(node) if isinstance(sub, BRANCH))


def nesting(node, depth: int = 0) -> int:
    best = depth
    for child in ast.iter_child_nodes(node):
        step = 1 if isinstance(child, NESTING) else 0
        best = max(best, nesting(child, depth + step))
    return best


def measure_file(rel: str, text: str) -> dict:
    """The sizes of one file, its functions and its classes."""
    tree = ast.parse(text)
    lines = text.splitlines()
    blank = sum(1 for line in lines if not line.strip())
    comment = sum(1 for line in lines if line.strip().startswith("#"))
    doc = docstring_lines(tree)
    functions = []
    classes = []
    for node in ast.walk(tree):
        if isinstance(node, FUNCTION):
            own = docstring_lines(node)
            doc += own
            length = node.end_lineno - node.lineno + 1
            functions.append({
                "file": rel, "name": node.name, "line": node.lineno, "body": length - own,
                "branches": branches(node), "nesting": nesting(node),
                "args": len(node.args.args) + len(node.args.kwonlyargs),
            })
        elif isinstance(node, ast.ClassDef):
            doc += docstring_lines(node)
            methods = [n for n in node.body if isinstance(n, FUNCTION)]
            classes.append({
                "file": rel, "name": node.name,
                "lines": node.end_lineno - node.lineno + 1, "methods": len(methods),
            })
    return {
        "file": rel, "tree": tree, "text": text, "lines": len(lines), "blank": blank,
        "comment": comment, "doc": doc, "functions": functions, "classes": classes,
        "code": len(lines) - blank - comment - doc,
    }


def module_name(rel: str) -> str:
    """``gui/fight_view.py`` is ``gui.fight_view``; ``gui/__init__.py`` is
    ``gui``, the name ``import gui`` and ``from gui import x`` use."""
    name = rel[:-3].replace("/", ".")
    return name[: -len(".__init__")] if name.endswith(".__init__") else ("" if name == "__init__" else name)


def _in_function(tree) -> set:
    """The ids of every node inside a function's body."""
    inside = set()
    for node in ast.walk(tree):
        if isinstance(node, FUNCTION):
            for child in node.body:
                inside.update(id(n) for n in ast.walk(child))
    return inside


def import_graph(files: dict) -> tuple:
    """Imports between the app's own modules: ``(graph, lazy)``, each a map
    from a module to the modules it imports; ``lazy`` holds those imported
    inside a function. An import under ``try`` or ``if`` at module level is
    not lazy: it runs when the module loads."""
    names = {module_name(rel) for rel in files}
    graph = collections.defaultdict(set)
    lazy = collections.defaultdict(set)
    for rel, facts in files.items():
        mod = module_name(rel)
        tree = facts["tree"]
        inside = _in_function(tree)
        # a package's __init__ imports relative to the package itself
        package_of = mod if rel.endswith("__init__.py") else ".".join(mod.split(".")[:-1])
        for node in ast.walk(tree):
            targets = []
            if isinstance(node, ast.Import):
                targets = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    parts = package_of.split(".") if package_of else []
                    package = ".".join(parts[: len(parts) - (node.level - 1)])
                    base = ".".join(p for p in (package, base) if p)
                targets = [base] + [f"{base}.{a.name}" if base else a.name for a in node.names]
            for target in targets:
                if target in names and target != mod:
                    graph[mod].add(target)
                    if id(node) in inside:
                        lazy[mod].add(target)
    return graph, lazy


def cycles(graph: dict) -> list:
    """Groups of modules that import one another (Tarjan's strongly
    connected components of more than one module), each sorted."""
    index: dict = {}
    low: dict = {}
    stack: list = []
    on_stack: set = set()
    found = []
    counter = [0]

    def strong(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on_stack.add(v)
        for w in sorted(graph.get(v, ())):
            if w not in index:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            group = []
            while True:
                w = stack.pop()
                on_stack.discard(w)
                group.append(w)
                if w == v:
                    break
            if len(group) > 1:
                found.append(sorted(group))

    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(limit, 10000))
    try:
        for v in sorted(set(graph) | {w for ws in graph.values() for w in ws}):
            if v not in index:
                strong(v)
    finally:
        sys.setrecursionlimit(limit)
    return sorted(found)


WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def unreferenced(functions: list, src_texts: list, other_texts: list) -> tuple:
    """``(never, tests_only)``: functions whose name is written once in all
    the texts, and those written once in ``src/`` but more than once in all."""
    everywhere = collections.Counter()
    in_src = collections.Counter()
    for text in src_texts:
        words = WORD.findall(text)
        in_src.update(words)
        everywhere.update(words)
    for text in other_texts:
        everywhere.update(WORD.findall(text))
    never, tests_only = [], []
    for f in functions:
        name = f["name"]
        if name.startswith("__") and name.endswith("__"):
            continue
        if everywhere[name] == 1:
            never.append(f)
        elif in_src[name] == 1:
            tests_only.append(f)
    return never, tests_only


def repeated_bodies(files: dict, shortest: int = 6) -> list:
    """Groups of functions of ``shortest`` body lines or more whose bodies
    are the same, word for word (compared as syntax trees)."""
    seen = collections.defaultdict(list)
    for rel, facts in files.items():
        for node in ast.walk(facts["tree"]):
            if not isinstance(node, FUNCTION):
                continue
            own = docstring_lines(node)
            body = node.body[1:] if own else node.body
            length = node.end_lineno - node.lineno + 1 - own
            if length < shortest or not body:
                continue
            key = hashlib.sha1("".join(ast.dump(b) for b in body).encode()).hexdigest()
            seen[key].append({"file": rel, "name": node.name, "line": node.lineno, "body": length})
    return [group for group in seen.values() if len(group) > 1]


def text_counts(files: dict) -> dict:
    """The counts #328 and #390 gave in their text, taken the same way: on
    v0.53.0 these give 275 (#328 said 274), 107 and 104, and on v0.58.0
    #390's 41 broad handlers. ``fields[`` is matched with no word boundary
    before it, as #328 counted (``row_fields[3]`` counts too)."""
    engine = files.get("esolog_tail.py", {}).get("text", "")
    every = "\n".join(f["text"] for f in files.values())
    return {
        "fields[<number>] in esolog_tail.py": len(re.findall(r"fields\[-?\d+\]", engine)),
        "lines using the terminal colours (Fore. and Style.)": sum(
            1 for line in every.splitlines() if re.search(r"\b(?:Fore|Style)\.", line)
        ),
        "_console( calls": len(re.findall(r"\b_console\(", every)),
        "broad handlers (except Exception, bare except)": len(
            re.findall(r"^\s*except\s*(?:Exception\b|:)", every, re.MULTILINE)
        ),
    }


def measure(root: str) -> dict:
    src = os.path.join(root, "src")
    files = {}
    for path in py_files(src):
        rel = os.path.relpath(path, src).replace("\\", "/")
        with open(path, encoding="utf-8") as handle:
            files[rel] = measure_file(rel, handle.read())
    functions = [f for facts in files.values() for f in facts["functions"]]
    classes = [c for facts in files.values() for c in facts["classes"]]
    others = []
    for top in ("tests", "scripts"):
        for path in py_files(os.path.join(root, top)):
            # the measuring scripts' own words (report, line, main, ...)
            # would mask a function of the same name in src/
            if os.path.basename(path) in MEASURING:
                continue
            with open(path, encoding="utf-8") as handle:
                others.append(handle.read())
    spec = os.path.join(root, "esolog-tail.spec")
    if os.path.exists(spec):
        with open(spec, encoding="utf-8") as handle:
            others.append(handle.read())
    graph, lazy = import_graph(files)
    never, tests_only = unreferenced(
        functions, [f["text"] for f in files.values()], others,
    )
    return {
        "files": files, "functions": functions, "classes": classes, "graph": graph,
        "lazy": lazy, "cycles": cycles(graph), "never": never, "tests_only": tests_only,
        "repeated": repeated_bodies(files), "counts": text_counts(files),
    }


def _sum(files, keys=("lines", "code", "doc", "comment", "blank")):
    total = collections.Counter()
    for facts in files:
        total.update({k: facts[k] for k in keys})
        total["functions"] += len(facts["functions"])
    return total


def report(shape: dict, out, top: int = 25) -> None:
    files = shape["files"]
    functions = shape["functions"]
    total = _sum(files.values())
    print("== totals over src/ ==", file=out)
    print(
        f"files {len(files)}  lines {total['lines']}  code {total['code']}  "
        f"docstring {total['doc']}  comment {total['comment']}  blank {total['blank']}  "
        f"functions {total['functions']}  classes {len(shape['classes'])}",
        file=out,
    )
    gui = _sum(f for rel, f in files.items() if rel.startswith("gui/"))
    rest = _sum(f for rel, f in files.items() if not rel.startswith("gui/"))
    print(
        f"gui/: lines {gui['lines']} code {gui['code']} doc {gui['doc']}   "
        f"outside gui/: lines {rest['lines']} code {rest['code']} doc {rest['doc']}",
        file=out,
    )

    print(f"\n== files by code lines (top {top}) ==", file=out)
    for rel, f in sorted(files.items(), key=lambda kv: (-kv[1]["code"], kv[0]))[:top]:
        print(
            f"{f['code']:6d} code {f['doc']:6d} doc {f['lines']:6d} lines "
            f"{len(f['functions']):4d} funcs  {rel}",
            file=out,
        )

    print("\n== function length (body lines without docstring) ==", file=out)
    for lo, hi in BUCKETS:
        chosen = [f for f in functions if f["body"] >= lo and (hi is None or f["body"] <= hi)]
        label = f"{lo}-{hi}" if hi is not None else f"{lo}-up"
        print(
            f"{label:>8}: {len(chosen):5d} functions, {sum(f['body'] for f in chosen):6d} lines",
            file=out,
        )

    def line(f):
        return f"{f['file']}:{f['line']} {f['name']}"

    print(f"\n== longest functions (top {top + 15}) ==", file=out)
    for f in sorted(functions, key=lambda f: (-f["body"], f["file"], f["line"]))[: top + 15]:
        print(
            f"{f['body']:5d} body {f['branches']:4d} branches nesting {f['nesting']:2d} "
            f"args {f['args']:2d}  {line(f)}",
            file=out,
        )

    print(f"\n== most branches (top {top}) ==", file=out)
    for f in sorted(functions, key=lambda f: (-f["branches"], f["file"], f["line"]))[:top]:
        print(f"{f['branches']:4d} branches {f['body']:5d} body nesting {f['nesting']:2d}  {line(f)}", file=out)

    print("\n== deepest nesting (7 or more) ==", file=out)
    for f in sorted(functions, key=lambda f: (-f["nesting"], f["file"], f["line"])):
        if f["nesting"] >= 7:
            print(f"nesting {f['nesting']:2d} {f['body']:5d} body  {line(f)}", file=out)

    print("\n== largest classes (top 20) ==", file=out)
    for c in sorted(shape["classes"], key=lambda c: (-c["lines"], c["file"]))[:20]:
        print(f"{c['lines']:6d} lines {c['methods']:4d} methods  {c['file']} {c['name']}", file=out)

    graph, lazy = shape["graph"], shape["lazy"]
    fan_in = collections.Counter(t for targets in graph.values() for t in targets)
    print("\n== imports between the app's modules ==", file=out)
    print("most imported: " + ", ".join(f"{m}({n})" for m, n in sorted(fan_in.items(), key=lambda kv: (-kv[1], kv[0]))[:15]), file=out)
    gui_up = sorted(
        (m, t) for m, targets in graph.items() if not m.startswith("gui.")
        for t in targets if t.startswith("gui.") or t == "gui"
    )
    print(f"modules outside gui/ importing a gui module: {gui_up or 'none'}", file=out)
    qt = sorted(
        module_name(rel) for rel, f in files.items()
        if not rel.startswith("gui/") and re.search(r"^\s*(from|import) PySide6", f["text"], re.MULTILINE)
    )
    print(f"modules outside gui/ importing PySide6: {qt or 'none'}", file=out)
    print(
        "imports inside functions: "
        + ", ".join(f"{m}({len(t)})" for m, t in sorted(lazy.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:15]),
        file=out,
    )
    print(f"import cycles: {shape['cycles'] or 'none'}", file=out)

    for title, chosen in (
        ("functions never referred to", shape["never"]),
        ("functions referred to by tests or scripts only", shape["tests_only"]),
    ):
        print(
            f"\n== {title}: {len(chosen)}, {sum(f['body'] for f in chosen)} body lines ==",
            file=out,
        )
        for f in sorted(chosen, key=lambda f: (-f["body"], f["file"], f["line"]))[:40]:
            print(f"{f['body']:5d} body  {line(f)}", file=out)

    repeated = shape["repeated"]
    print(f"\n== bodies of 6 lines or more repeated word for word: {len(repeated)} groups ==", file=out)
    for group in sorted(repeated, key=lambda g: (-g[0]["body"], g[0]["file"]))[:25]:
        print("  " + " | ".join(f"{g['file']}:{g['line']} {g['name']} ({g['body']})" for g in group), file=out)

    print("\n== counts ==", file=out)
    for label, n in shape["counts"].items():
        print(f"{n:6d}  {label}", file=out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "root", nargs="?", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        help="the repository's root (default: this checkout)",
    )
    parser.add_argument("--top", type=int, default=25, help="rows in each top list (default 25)")
    args = parser.parse_args(argv)
    if args.top < 1:
        print("code_shape: --top must be 1 or more", file=sys.stderr)
        return 2
    if not os.path.isdir(os.path.join(args.root, "src")):
        print(f"code_shape: no src folder in {args.root}", file=sys.stderr)
        return 2
    report(measure(args.root), sys.stdout, args.top)
    return 0


if __name__ == "__main__":
    sys.exit(main())
