import json
import re


def guide(d, onboard=False):
    f = d["facts"]
    out = [
        "# " + d["repo"] + (" • Onboarding" if onboard else " • Technical reference"),
        d["intro"],
        "Commit " + d["sha"],
        "Only part of the repository tree was inspected."
        if d.get("treePartial")
        else "Eligibility excludes unsupported paths and oversized files.",
        "Scope · " + (d.get("scope") or "repository"),
        "Static inventory limited. Search covers all imported text."
        if d.get("staticPartial")
        else "Search covers all imported text.",
        f"Coverage · {len(f)} of {d['eligible']} eligible files in the inspected tree. Static candidates require review.",
    ]

    def section(title, items):
        out.extend(
            [
                "## " + title,
                "\n".join("- " + str(i) for i in items)
                or "No evidence in the imported files.",
            ]
        )

    if onboard:
        section(
            "Read in order",
            [
                f"{i}. {p} — {f[p]['kind']}. "
                + (
                    "Trace references to "
                    + ", ".join(x["target"] for x in d["links"] if x["source"] == p)
                    if any(x["source"] == p for x in d["links"])
                    else "Review "
                    + (
                        ", ".join(x["name"] for x in f[p]["symbols"][:4])
                        or "its declarations"
                    )
                )
                for i, p in enumerate(d["focus"][:6], 1)
            ],
        )
    section(
        "Stack",
        [", ".join(d["languages"])]
        + [
            r["name"] + " " + r["version"] + " in " + r["path"]
            for r in d["packages"][:25]
        ],
    )
    install = []
    workflow = []
    for p, s in d["files"].items():
        if p == "requirements.txt":
            install.append(
                "Review requirements.txt before using python -m pip install -r requirements.txt in an isolated environment."
            )
        if p == "package.json":
            try:
                obj = json.loads(s)
                if isinstance(obj, dict) and obj.get(
                    "packageManager", "npm"
                ).startswith("npm"):
                    install.append(
                        "Review package.json and lifecycle scripts before npm install."
                    )
                    for name in ("dev", "start", "test", "build"):
                        if name in obj.get("scripts", {}):
                            workflow.append(
                                f"npm run {name} is declared in package.json."
                            )
            except (ValueError, TypeError, AttributeError, RecursionError):
                pass
        if f[p]["kind"] == "README":
            for n, line in enumerate(s.split("\n"), 1):
                if (
                    re.match(
                        r"^\s*[$> ]*(?:python3?|pip3?|npm|uv|pytest|poetry|yarn|pnpm|make) ",
                        line,
                    )
                    and len(workflow) < 10
                ):
                    workflow.append(
                        f"Untrusted README excerpt ({p} L{n}) · {line[:160]}"
                    )
        if f[p]["language"] == "Python" and "__main__" in s and "if __name__" in s:
            workflow.append(
                f"Review the main guard in {p} for invocation requirements."
            )
    section(
        "Installation and configuration",
        install + [p for p in f if f[p]["kind"] in ("Config", "Manifest")],
    )
    section("Execution and development • review before running", workflow)
    section("Directories", [f"{p} ({n} files)" for p, n in d["directories"].items()])
    section(
        "Architecture • static paths",
        [
            f"{e['source']} L{e['line']} → {e['target']} ({e['kind']})"
            for e in d["links"][:80]
        ],
    )
    section(
        "Modules and symbols"
        if onboard
        else "Modules and symbols · first 25 declarations per file",
        [
            p
            + " · "
            + f[p]["kind"]
            + " "
            + ", ".join(f"{x['name']} L{x['start']}" for x in f[p]["symbols"][:25])
            for p in d["focus"][: 12 if onboard else None]
        ],
    )
    section(
        "API candidates",
        [
            f"{r['method']} {r['url']} — {p} L{r['line']}"
            for p in f
            for r in f[p]["routes"]
        ],
    )
    section(
        "Further investigation",
        [d["audit"]] + [i["title"] + " in " + i["path"] for i in d["issues"][:5]],
    )

    # Escape repository markup in exported Markdown, keeping only our headings.
    def escape(x):
        return re.sub(r"([\\<>*_\[\]~!#|\x60])", r"\\\1", x)

    return "\n\n".join(
        (x[:3] + escape(x[3:]) if x.startswith(("# ", "## ")) else escape(x))
        for x in out
    )
