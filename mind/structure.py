import ast
import posixpath
import re
from collections import Counter
from pathlib import PurePosixPath as Path

import tree_sitter_javascript as js
import tree_sitter_typescript as ts
from tree_sitter import Language, Parser

from .github import classify
from .packages import dependencies


def python(s, report):
    tree = ast.parse(s)
    nodes = list(ast.walk(tree))
    used = {n.id for n in nodes if isinstance(n, ast.Name)}
    used.update(
        n.value
        for n in nodes
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    )
    symbols, imports, calls = [], [], []
    for n in nodes:
        if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            kind = "class" if isinstance(n, ast.ClassDef) else "function"
            start = min([n.lineno] + [d.lineno for d in n.decorator_list])
            symbols.append(
                dict(name=n.name[:160], start=start, end=n.end_lineno, kind=kind)
            )
            if not n.name.startswith("_") and not ast.get_docstring(n):
                report(
                    n.lineno,
                    "Missing documentation",
                    f"{n.name[:160]} has no docstring. Describe its contract and exceptions.",
                )
            if kind == "function":
                branches = sum(
                    isinstance(
                        x,
                        (
                            ast.If,
                            ast.For,
                            ast.While,
                            ast.ExceptHandler,
                            ast.BoolOp,
                            ast.IfExp,
                        ),
                    )
                    for x in ast.walk(n)
                )
                if branches >= 9 or n.end_lineno - n.lineno > 80:
                    report(
                        n.lineno,
                        "Complex function",
                        f"{n.name[:160]} spans {n.end_lineno - n.lineno + 1} lines with {branches} branch constructs. Extract smaller decisions.",
                        "medium",
                    )
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                name = a.asname or a.name.split(".")[0]
                if isinstance(n, ast.ImportFrom):
                    base = "." * n.level + (n.module or "")
                    imports.append(
                        (base + ("." if n.module else "") + a.name, n.lineno)
                    )
                    if n.module:
                        imports.append((base, n.lineno))
                else:
                    imports.append((a.name, n.lineno))
                if (
                    name not in used
                    and name != "*"
                    and getattr(n, "module", None) != "__future__"
                ):
                    report(
                        n.lineno,
                        "Possibly unused import",
                        f"No direct reference to {name[:160]}. Check re-exports and side effects before removal.",
                    )
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            calls.append((n.func.id, n.lineno))
        if isinstance(n, ast.ExceptHandler) and not n.type:
            report(
                n.lineno,
                "Bare exception handler",
                "May suppress interrupts. Catch the expected exceptions.",
                "medium",
            )
    return symbols, imports, calls


def web(s, suffix):
    parser = Parser(
        Language(
            {".ts": ts.language_typescript, ".tsx": ts.language_tsx}.get(
                suffix, js.language
            )()
        )
    )
    stack = [parser.parse(s.encode()).root_node]
    symbols, imports, calls = [], [], []
    while stack:
        node = stack.pop()
        stack.extend(node.named_children)
        name = node.child_by_field_name("name")
        start = node.start_point.row + 1
        value = node.child_by_field_name("value")
        if name and (
            node.type
            in (
                "function_declaration",
                "method_definition",
                "class_declaration",
                "interface_declaration",
            )
            or (value and value.type in ("arrow_function", "function_expression"))
        ):
            symbols.append(
                dict(
                    name=name.text.decode()[:120],
                    kind=node.type,
                    start=start,
                    end=node.end_point.row + 1,
                )
            )
        source = node.child_by_field_name("source")
        if source and node.type in ("import_statement", "export_statement"):
            imports.append((source.text.decode()[1:-1], start))
        if node.type == "call_expression":
            f = node.child_by_field_name("function")
            if f and f.type == "identifier":
                calls.append((f.text.decode(), start))
    return symbols, imports, calls


def analyze(d):
    files = d["files"]
    facts, issues, links, blocks = {}, [], [], {}
    routes = {}
    aliases = {}
    symbol_budget = 12000
    route_budget = 1200
    partial = False
    for p in files:
        base = posixpath.splitext(p)[0]
        for key in {
            p,
            base,
            base.removesuffix("/__init__"),
            base.removesuffix("/index"),
        }:
            aliases[key] = p
            if key.startswith("src/"):
                aliases.setdefault(key[4:], p)
    for p, s in files.items():
        lang, kind = classify(p)

        def report(line, title, detail, severity="low", path=p):
            if len(issues) < 500:
                issues.append(
                    dict(
                        path=path,
                        line=line,
                        title=title,
                        detail=detail,
                        severity=severity,
                    )
                )

        symbols, imports, calls = [], [], []
        try:
            if lang == "Python":
                symbols, imports, calls = python(s, report)
                if re.search(r"""(?m)^if __name__\s*==\s*['"]__main__""", s):
                    kind = "Entry candidate"
            elif lang in ("JavaScript", "TypeScript"):
                symbols, imports, calls = web(s, Path(p).suffix)
        except (SyntaxError, ValueError, RecursionError, OverflowError):
            report(
                1,
                "Incomplete parse",
                "Check language version or redacted syntax. Text search is still available.",
            )
        lines = s.split("\n")
        endpoints = []
        for i, line in enumerate(lines, 1):
            m = re.search(
                r"""(?:@\w+|app|router)\.(get|post|put|patch|delete|route)\(\s*['"](/[^'"]*)""",
                line,
            )
            if m and lang in ("Python", "JavaScript", "TypeScript"):
                routes[m[2]] = p
                endpoints.append(dict(method=m[1].upper(), url=m[2], line=i))
            if i % 6 == 1 and lang in (
                "Python",
                "JavaScript",
                "TypeScript",
                "Java",
                "Go",
            ):
                block = "\n".join(x.strip() for x in lines[i - 1 : i + 5])
                if len(block) > 180 and block in blocks:
                    report(
                        i,
                        "Repeated block",
                        f"Six lines match {blocks[block]}. Check whether a helper would reduce duplication.",
                    )
                blocks[block] = f"{p}:{i}"
        names = {x["name"] for x in symbols}
        symbol_limit = min(300, symbol_budget)
        route_limit = min(100, route_budget)
        partial |= len(symbols) > symbol_limit or len(endpoints) > route_limit
        symbol_budget -= min(len(symbols), symbol_limit)
        route_budget -= min(len(endpoints), route_limit)
        facts[p] = dict(
            language=lang,
            kind=kind,
            symbols=sorted(symbols, key=lambda x: x["start"])[:symbol_limit],
            routes=endpoints[:route_limit],
            calls=[dict(name=n, line=i) for n, i in calls if n in names][:100],
            database=bool(
                re.search(
                    r"\b(sqlalchemy|sqlite3?|psycopg|prisma|mongoose|sequelize|pymongo|postgresql)\b",
                    s,
                    re.IGNORECASE,
                )
            ),
            imports=list(dict.fromkeys(x for x, _ in imports))[:100],
        )
        seen = set()
        for module, i in imports:
            if len(links) >= 4000:
                partial = True
                break
            target = module
            if lang == "Python":
                dots = len(module) - len(module.lstrip("."))
                target = module[dots:].replace(".", "/")
                if dots:
                    target = posixpath.normpath(
                        posixpath.join(posixpath.dirname(p), "../" * (dots - 1), target)
                    )
            elif module.startswith("."):
                target = posixpath.normpath(
                    posixpath.join(posixpath.dirname(p), module)
                )
            else:
                continue
            dest = aliases.get(target)
            if dest and dest != p and dest not in seen:
                links.append(dict(source=p, target=dest, line=i, kind="import"))
                seen.add(dest)
    for p, s in files.items():
        if facts[p]["language"] in ("TypeScript", "JavaScript", "HTML"):
            for m in re.finditer(r"""(?:fetch|axios\.\w+)\(\s*['"]([^'"]+)""", s):
                if len(links) >= 4500:
                    partial = True
                    break
                if m[1] in routes and routes[m[1]] != p:
                    links.append(
                        dict(
                            source=p,
                            target=routes[m[1]],
                            line=s.count("\n", 0, m.start()) + 1,
                            kind="HTTP candidate",
                        )
                    )
    degree = Counter(e["target"] for e in links)
    focus = sorted(
        files,
        key=lambda p: (
            facts[p]["kind"] != "Entry candidate",
            -degree[p],
            facts[p]["kind"] != "Source",
            len(p),
        ),
    )
    readme = next((s for p, s in files.items() if facts[p]["kind"] == "README"), "")
    intro = next(
        (
            x.strip()[:400]
            for x in readme.split("\n")
            if len(x) > 28 and x[0].isalpha() and not x.startswith("http")
        ),
        "",
    )
    d.update(
        facts=facts,
        staticPartial=partial or len(issues) >= 500,
        issues=issues,
        links=links,
        focus=focus,
        intro=d["description"] or intro or "No purpose statement found.",
        languages=dict(Counter(f["language"] for f in facts.values())),
        directories=dict(
            Counter(p.split("/")[0] if "/" in p else "(root)" for p in files)
        ),
    )
    dependencies(d)
