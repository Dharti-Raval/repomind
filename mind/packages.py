import json
import os
import re
import tomllib
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import httpx
from packaging.requirements import Requirement
from packaging.version import Version


def dependencies(d):
    rows = []

    def add(name, v, eco, exact, line=None):
        if len(rows) >= 150 or not re.fullmatch(r"(?:@[\w.-]+/)?[\w.-]{1,120}", name):
            return
        pattern = re.compile(
            r"""['"]"""
            + re.escape(name)
            + (r"""['"]\s*:""" if eco == "npm" else r"""(?=[\s'"\[<>=!~;])"""),
            re.I,
        )
        loc = line or next(
            (i for i, x in enumerate(s.split("\n"), 1) if pattern.search(x)), None
        )
        rows.append(
            dict(
                name=name, version=v[:90], ecosystem=eco, exact=exact, path=p, line=loc
            )
        )
        if not exact:
            d["issues"].append(
                dict(
                    path=p,
                    line=loc,
                    title="Version range or missing pin",
                    detail=f"{name} has no exact version here. Check the resolved lockfile for reproducibility.",
                    severity="info",
                )
            )

    for p, s in d["files"].items():
        file = p.lower().split("/")[-1]
        try:
            if file == "package.json":
                obj = json.loads(s)
                for k in ("dependencies", "devDependencies"):
                    for name, v in obj.get(k, {}).items():
                        add(name, v, "npm", bool(re.fullmatch(r"\d+\.\d+\.\d+", v)))
            elif file in ("pyproject.toml", "requirements.txt"):
                specs = (
                    tomllib.loads(s).get("project", {}).get("dependencies", [])
                    if file == "pyproject.toml"
                    else s.split("\n")
                )
                for n, spec in enumerate(specs, 1):
                    try:
                        req = Requirement(spec.split("#")[0].strip())
                    except ValueError:
                        continue
                    v = str(req.specifier)
                    add(
                        req.name,
                        v,
                        "PyPI",
                        bool(re.fullmatch(r"==[\w.+-]+", v)),
                        n if file == "requirements.txt" else None,
                    )
        except (TypeError, AttributeError, RecursionError, ValueError):
            d["issues"].append(
                dict(
                    path=p,
                    line=1,
                    title="Manifest unreadable",
                    detail="Inspect the manifest manually. Coverage is partial.",
                    severity="medium",
                )
            )
    d["packages"] = rows
    d["audit"] = "Online checks disabled"
    if os.getenv("CHECK_PACKAGES") == "1":
        exact = [r for r in rows if r["exact"]][:10]
        with httpx.Client(timeout=4) as client, ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda r: check(r, client), exact))
        for findings, _ in results:
            d["issues"].extend(findings)
        d["audit"] = (
            f"{sum(ok for _, ok in results)} of {len(rows)} declarations checked with both registry and OSV (first 10 exact pins only)"
        )
    d["issues"].sort(
        key=lambda x: ["high", "medium", "low", "info"].index(x["severity"])
    )


def check(r, client):
    findings = []
    name, version = r["name"], r["version"].removeprefix("==")

    def flag(title, detail, severity):
        findings.append(
            dict(
                path=r["path"],
                line=r["line"],
                title=title,
                detail=detail,
                severity=severity,
            )
        )

    count = 0
    try:
        resp = (
            client.post(
                "https://api.osv.dev/v1/query",
                json={
                    "version": version,
                    "package": {"name": name, "ecosystem": r["ecosystem"]},
                },
            )
            .raise_for_status()
            .json()
        )
        for v in resp.get("vulns", [])[:10]:
            flag(
                "OSV advisory match",
                f"{name} {version} · {v['id']}. Review the advisory and upgrade to a tested fixed release. Applicability needs review.",
                "high",
            )
        count += 1
    except (httpx.HTTPError, ValueError, KeyError):
        pass
    try:
        pkg = quote(name, safe="")
        if r["ecosystem"] == "npm":
            latest = (
                client.get("https://registry.npmjs.org/" + pkg + "/latest")
                .raise_for_status()
                .json()["version"]
            )
        else:
            latest = (
                client.get("https://pypi.org/pypi/" + pkg + "/json")
                .raise_for_status()
                .json()["info"]["version"]
            )
        if Version(version) < Version(latest):
            flag(
                "Newer release available",
                f"{name} {version} → {latest}. Review compatibility and test before upgrading.",
                "medium",
            )
        count += 1
    except (httpx.HTTPError, ValueError, KeyError):
        pass
    return findings, count == 2
