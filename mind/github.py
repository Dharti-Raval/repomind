import io
import json
import re
import stat
import time
import zipfile
import zlib
from collections import OrderedDict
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


class Limited(Problem):
    """REST quota exhausted. Never retry before GitHub's deadline."""


class Temporary(Problem):
    """An upstream service is temporarily unavailable."""


# Only the single import worker mutates this state. Never cache a branch lookup.
_rest_after = 0.0
_cache = OrderedDict()
MAX_ZIP = 12_000_000


def _quota(response):
    global _rest_after
    headers = response.headers
    exhausted = headers.get("x-ratelimit-remaining") == "0"
    limited = response.status_code == 429 or (
        response.status_code == 403 and (exhausted or "retry-after" in headers)
    )
    if response.status_code == 403 and not limited:
        # Secondary limits can be reported solely through the response message.
        fragment = next(response.iter_bytes(2048), b"").lower()
        limited = b"rate limit" in fragment
    if limited or exhausted:
        now = time.time()
        retry = headers.get("retry-after", "")
        reset = headers.get("x-ratelimit-reset", "")
        _rest_after = max(
            _rest_after,
            now + (int(retry) if retry.isdigit() and len(retry) < 10 else 60),
            int(reset) if exhausted and reset.isdigit() and len(reset) <= 11 else 0,
        )
    if limited:
        raise Limited("GitHub REST rate limit reached.")


def fetch(client, url, limit):
    deadline = time.monotonic() + 40
    with client.stream("GET", url) as r:
        if r.url.host == "api.github.com":
            _quota(r)
        if r.status_code in (403, 429):
            raise Problem(
                "GitHub denied access or applied a rate limit. Check the repository and retry later."
            )
        if r.status_code >= 500:
            raise Temporary("GitHub is temporarily unavailable.")
        if r.status_code != 200:
            raise Problem(
                f"GitHub returned {r.status_code}. Check the public repository URL and branch."
            )
        length = r.headers.get("content-length", "")
        if length.isdigit() and (len(length) > 12 or int(length) > limit):
            raise Problem("GitHub response exceeds the analysis limit.")
        data = bytearray()
        for part in r.iter_bytes(32768):
            if time.monotonic() > deadline:
                raise Temporary("GitHub response timed out.")
            if len(data) + len(part) > limit:
                raise Problem("GitHub response exceeds the analysis limit.")
            data.extend(part)
        return bytes(data)


def _head(client, repo):
    # Read the first Git smart-HTTP v0 ref, never download objects or run Git.
    url = f"https://github.com/{repo}.git/info/refs?service=git-upload-pack"
    with client.stream("GET", url) as r:
        if r.status_code != 200:
            return None
        prefix = next(r.iter_bytes(4096), b"")
    match = re.match(
        rb"[0-9a-f]{4}# service=git-upload-pack\n0000[0-9a-f]{4}([0-9a-f]{40}) HEAD\x00[^\n]*? symref=HEAD:refs/heads/([^\s\x00]+)",
        prefix,
    )
    if not match:
        return None
    return match[1].decode("ascii"), match[2].decode("utf8", errors="replace")


def _select(entries):
    def priority(i):
        p = i["path"]
        return (
            bool(re.search(r"(^|/)(tests?|examples?|docs?)/", p)),
            ["README", "Manifest", "Entry candidate", "Source", "Config", "Docs"].index(
                classify(p)[1]
            ),
            p.count("/"),
            p,
        )

    pool = sorted(filter(eligible, entries), key=priority)
    chosen = []
    total = 0
    for item in pool:
        if len(chosen) >= 75:
            break
        if total + item["size"] <= 650000:
            chosen.append(item)
            total += item["size"]
    return chosen, len(pool)


def _archive(client, repo, sha, status):
    status("Reading commit-pinned GitHub archive")
    raw = fetch(client, f"https://codeload.github.com/{repo}/zip/{sha}", MAX_ZIP)
    # GitHub produces a standard ZIP with the full commit as the end comment.
    # Reject ZIP64 and excessive directory sizes before allocating ZipInfo objects.
    end = raw[-62:]
    if (
        len(end) != 62
        or end[:4] != b"PK\x05\x06"
        or end[20:22] != b"\x28\x00"
        or end[22:] != sha.encode()
    ):
        raise Problem("Unverified archive revision.")
    if (
        int.from_bytes(end[10:12], "little") > 15001
        or int.from_bytes(end[12:16], "little") > 4_000_000
    ):
        raise Problem("Tree too large. Choose a smaller project.")
    with zipfile.ZipFile(io.BytesIO(raw), allowZip64=False) as z:
        members = z.infolist()
        if not members or len(members) > 15001 or z.comment != sha.encode():
            raise Problem("Invalid GitHub archive.")
        root = members[0].filename
        if root.lower() != repo.split("/")[1].lower() + "-" + sha + "/":
            raise Problem("Invalid GitHub archive root.")
        entries = []
        seen = set()
        for member in members[1:]:
            path = member.filename.removeprefix(root)
            mode = member.external_attr >> 16
            if (
                member.is_dir()
                or path == member.filename
                or member.orig_filename != member.filename
                or path in seen
                or stat.S_IFMT(mode) not in (0, stat.S_IFREG)
                or member.flag_bits & 1
                or member.compress_type
                not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            ):
                continue
            seen.add(path)
            entries.append(
                dict(path=path, mode="100644", size=member.file_size, member=member)
            )
        chosen, count = _select(entries)
        files = {}
        for i, item in enumerate(chosen, 1):
            status(f"Reading archive files · {i}/{len(chosen)}")
            with z.open(item["member"]) as stream:
                data = stream.read(item["size"] + 1)
            if len(data) != item["size"]:
                raise Problem("Invalid archive member.")
            source = clean(data)
            if source.strip():
                files[item["path"]] = source
        return dict(
            files=files,
            eligible=count,
            treeSize=len(members) - 1,
            source="GitHub archive",
        )


def _tree(client, repo, sha, tree_sha, api, status):
    status("Inspecting GitHub file tree")
    tree = api("/git/trees/" + tree_sha + "?recursive=1")
    if tree["truncated"] or len(tree["tree"]) > 15000:
        raise Problem("Tree too large. Choose a smaller project.")
    chosen, count = _select(tree["tree"])
    start = time.monotonic()

    def read(item):
        if time.monotonic() - start > 80:
            raise Problem("Import timed out.")
        try:
            return clean(
                fetch(
                    client,
                    f"https://raw.githubusercontent.com/{repo}/{sha}/"
                    + quote(item["path"]),
                    item["size"],
                )
            )
        except (Problem, httpx.HTTPError):
            return ""

    files = {}
    with ThreadPoolExecutor(5) as executor:
        for n, (item, s) in enumerate(
            zip(chosen, executor.map(read, chosen), strict=True), 1
        ):
            status(f"Reading files · {n}/{len(chosen)}")
            if s.strip():
                files[item["path"]] = s
    return dict(
        files=files, eligible=count, treeSize=len(tree["tree"]), source="GitHub tree"
    )


def ingest(url, status, transport=None):
    repo = validate(url)
    with httpx.Client(
        timeout=10,
        transport=transport,
        headers={"User-Agent": "RepoMind/1", "Accept-Encoding": "identity"},
    ) as client:

        def api(path):
            if time.time() < _rest_after:
                raise Limited("GitHub REST rate limit reached.")
            return json.loads(
                fetch(client, f"https://api.github.com/repos/{repo}" + path, 6000000)
            )

        status("Checking the public default branch")
        try:
            head = _head(client, repo)
        except httpx.HTTPError:
            head = None
        if head:
            sha, branch = head
            key = (repo.lower(), sha)
            if key in _cache:
                status("Reusing verified source files")
                _cache.move_to_end(key)
                return dict(
                    _cache[key],
                    branch=branch,
                    cached=True,
                    files=_cache[key]["files"].copy(),
                )
        status("Reading public metadata")
        try:
            info = api("")
        except (Limited, Temporary, httpx.HTTPError, json.JSONDecodeError):
            if not head:
                raise Problem(
                    "Cannot resolve the public branch. Check the URL or retry later."
                ) from None
            info = None
        if info is not None and info["private"]:
            raise Problem("Only public repositories are supported.")
        if head:
            tree_sha = sha
        else:
            branch = info["default_branch"]
            commit = api("/commits/" + quote(branch, safe=""))
            sha = commit["sha"]
            tree_sha = commit["commit"]["tree"]["sha"]
        if not all(re.fullmatch("[a-f0-9]{40}", v) for v in (sha, tree_sha)):
            raise Problem("Invalid commit.")
        try:
            snapshot = _archive(client, repo, sha, status)
        except (
            Problem,
            httpx.HTTPError,
            zipfile.BadZipFile,
            ValueError,
            zlib.error,
        ) as error:
            try:
                snapshot = _tree(client, repo, sha, tree_sha, api, status)
            except Limited:
                wait = max(1, int(_rest_after - time.time()) + 1)
                raise Problem(
                    f"Public archive unavailable or too large. GitHub REST rate limit resets in about {wait} seconds."
                ) from error
        if not snapshot["files"]:
            raise Problem(
                "No readable sources. Check file limits and GitHub availability."
            )
        result = dict(
            snapshot,
            repo=repo,
            sha=sha,
            branch=branch,
            description=clean(((info or {}).get("description") or "").encode()),
            stars=(info or {}).get("stargazers_count"),
            cached=False,
        )
        if snapshot["source"] == "GitHub archive":
            _cache[(repo.lower(), sha)] = dict(result, files=result["files"].copy())
            if len(_cache) > 5:
                _cache.popitem(last=False)
        return result
