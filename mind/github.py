import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath as Path
from urllib.parse import quote

import httpx


class Problem(Exception):
    pass


def validate(url):
    m = re.fullmatch(
        r"https://github\.com/([a-z0-9][a-z0-9-]{0,38})/([a-z0-9_.-]{1,100})/?",
        url.strip(),
        re.IGNORECASE | re.ASCII,
    )
    if not m:
        raise Problem(
            "Use https://github.com/owner/repository without branch or query."
        )
    repo = m[2].removesuffix(".git")
    if not repo.strip("."):
        raise Problem("Invalid repository name.")
    return f"{m[1]}/{repo}"


LANG = dict(
    zip(
        [
            "py",
            "js",
            "jsx",
            "mjs",
            "ts",
            "tsx",
            "go",
            "rs",
            "java",
            "rb",
            "php",
            "c",
            "h",
            "cpp",
            "cs",
            "swift",
            "kt",
            "html",
            "css",
            "sql",
            "sh",
            "md",
            "rst",
            "txt",
            "json",
            "yml",
            "yaml",
            "toml",
            "ini",
            "vue",
            "svelte",
        ],
        [
            "Python",
            "JavaScript",
            "JavaScript",
            "JavaScript",
            "TypeScript",
            "TypeScript",
            "Go",
            "Rust",
            "Java",
            "Ruby",
            "PHP",
            "C",
            "C",
            "C++",
            "C#",
            "Swift",
            "Kotlin",
            "HTML",
            "CSS",
            "SQL",
            "Shell",
            "Markdown",
            "reST",
            "Text",
            "JSON",
            "YAML",
            "YAML",
            "TOML",
            "INI",
            "Vue",
            "Svelte",
        ],
        strict=False,
    )
)
MANIFEST = {
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    "go.mod",
    "cargo.toml",
    "pom.xml",
    "gemfile",
    "setup.py",
}
ENTRY = {
    "main",
    "index",
    "app",
    "server",
    "cli",
    "__main__",
    "manage",
    "run",
    "start",
    "wsgi",
    "asgi",
}
SKIP = set(
    [
        "dist",
        "build",
        "vendor",
        "node_modules",
        "coverage",
        "target",
        "out",
        "generated",
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".next",
        ".idea",
    ]
)


def classify(p):
    path = Path(p.lower())
    name = path.name
    kind = "Source"
    if name.startswith("readme"):
        kind = "README"
    elif name in MANIFEST:
        kind = "Manifest"
    elif (
        name in ("dockerfile", "makefile", "procfile")
        or path.suffix in (".toml", ".ini", ".yml", ".yaml", ".json")
        or ".config." in name
    ):
        kind = "Config"
    elif path.stem in ENTRY:
        kind = "Entry candidate"
    elif path.suffix in (".md", ".rst", ".txt"):
        kind = "Docs"
    return LANG.get(path.suffix[1:], "Text"), kind


def eligible(item):
    p = item["path"]
    path = Path(p.lower())
    return (
        item.get("mode") in ("100644", "100755")
        and 0 < item.get("size", 0) <= 80000
        and len(p) <= 240
        and not any(c in p for c in "\r\n\t\\")
        and not path.is_absolute()
        and ".." not in p.split("/")
        and not SKIP.intersection(path.parts)
        and not re.search(
            r"(\.min\.|lock\.json|\.generated\.|secret|credential|\.env|private.key)",
            p,
            re.IGNORECASE,
        )
        and (
            path.suffix[1:] in LANG or (not path.suffix and classify(p)[1] != "Source")
        )
    )


def clean(raw):
    if b"\0" in raw:
        return ""
    try:
        s = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeError:
        return ""
    if max(map(len, s.split("\n"))) > 2500 or s.count("\n") > 3500:
        return ""
    s = re.sub(
        r"-----BEGIN (?:[A-Z0-9-]+ )*PRIVATE KEY-----.*?(?:-----END (?:[A-Z0-9-]+ )*PRIVATE KEY-----|\Z)",
        lambda m: "[redacted]" + "\n" * m[0].count("\n"),
        s,
        flags=re.DOTALL,
    )
    return re.sub(
        r"(?im)^.*(?:gh[pousr]_\w{20}|github_pat_\w{10}|AKIA[A-Z0-9]{16}|sk-[\w-]{20}|(?:password|api[_-]?key|token|secret)['\"]?[ \t]*[:=][ \t]*['\"]\S+).*$",
        "[redacted]",
        s,
    )


def fetch(client, url, limit):
    with client.stream("GET", url) as r:
        if r.status_code in (403, 429):
            raise Problem("GitHub rate limit or access restriction. Retry later.")
        if r.status_code != 200:
            raise Problem(
                f"GitHub returned {r.status_code}. Check the public repository URL and branch."
            )
        data = bytearray()
        for part in r.iter_bytes(32768):
            data.extend(part)
            if len(data) > limit:
                raise Problem("GitHub response exceeds the analysis limit.")
        return bytes(data)


def ingest(url, status, transport=None):
    import json

    repo = validate(url)
    start = time.monotonic()
    with httpx.Client(
        timeout=10, transport=transport, headers={"User-Agent": "RepoMind/1"}
    ) as client:

        def api(path):
            return json.loads(
                fetch(client, f"https://api.github.com/repos/{repo}" + path, 6000000)
            )

        status("Reading public metadata")
        info = api("")
        if info["private"]:
            raise Problem("Only public repositories are supported.")
        branch = info["default_branch"]
        commit = api("/commits/" + quote(branch, safe=""))
        sha = commit["sha"]
        if not re.fullmatch("[a-f0-9]{40}", sha):
            raise Problem("Invalid commit.")
        status("Inspecting file tree")
        tree = api("/git/trees/" + commit["commit"]["tree"]["sha"] + "?recursive=1")
        if tree["truncated"] or len(tree["tree"]) > 15000:
            raise Problem("Tree too large. Choose a smaller project.")

        def priority(i):
            p = i["path"]
            return (
                bool(re.search(r"(^|/)(tests?|examples?|docs?)/", p)),
                [
                    "README",
                    "Manifest",
                    "Entry candidate",
                    "Source",
                    "Config",
                    "Docs",
                ].index(classify(p)[1]),
                p.count("/"),
                p,
            )

        pool = sorted(filter(eligible, tree["tree"]), key=priority)
        chosen = []
        total = 0
        for i in pool:
            if len(chosen) >= 75:
                break
            if total + i["size"] <= 650000:
                total += i["size"]
                chosen.append(i)

        def read(i):
            if time.monotonic() - start > 80:
                raise Problem("Import timed out.")
            try:
                return clean(
                    fetch(
                        client,
                        f"https://raw.githubusercontent.com/{repo}/{sha}/"
                        + quote(i["path"]),
                        i["size"],
                    )
                )
            except (Problem, httpx.HTTPError):
                return ""

        files = {}
        with ThreadPoolExecutor(5) as executor:
            for n, (item, s) in enumerate(
                zip(chosen, executor.map(read, chosen), strict=False), 1
            ):
                status(f"Reading files · {n}/{len(chosen)}")
                if s.strip():
                    files[item["path"]] = s
        if not files:
            raise Problem(
                "No readable sources. Check file limits and GitHub availability."
            )
        return dict(
            repo=repo,
            sha=sha,
            branch=branch,
            description=clean((info.get("description") or "").encode()),
            stars=info["stargazers_count"],
            eligible=len(pool),
            treeSize=len(tree["tree"]),
            files=files,
        )
