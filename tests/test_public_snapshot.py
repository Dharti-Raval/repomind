import io
import stat
import time
import zipfile
from collections import OrderedDict

import httpx
import pytest

from mind import github

URL = "https://github.com/demo/example"
SHA = "a" * 40


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(github, "_rest_after", 0)
    monkeypatch.setattr(github, "_cache", OrderedDict())


def head(sha=SHA):
    advertisement = f"001e# service=git-upload-pack\n00000159{sha} HEAD\0multi_ack symref=HEAD:refs/heads/release/live object-format=sha1\n"
    return httpx.Response(200, content=advertisement.encode())


def archive(sha=SHA, comment=None, name="example"):
    buffer = io.BytesIO()
    root = f"{name}-{sha}/"
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.comment = (comment or sha).encode()
        z.writestr(root, b"")
        z.writestr(root + "main.py", f"# {sha}\r\nprint('public')\r\n")
        z.writestr(root + "../unsafe.py", "skip")
        z.writestr(root + "/absolute.py", "skip")
        z.writestr(root + "large.py", "a" * 80001)
        z.writestr(root + "binary.py", b"\x00")
        z.writestr(root + ".env", "skip")
        z.writestr("other/file.py", "skip")
        link = zipfile.ZipInfo(root + "link.py")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        z.writestr(link, "target.py")
    return httpx.Response(200, content=buffer.getvalue())


def run(handler, url=URL):
    return github.ingest(url, lambda _: None, httpx.MockTransport(handler))


@pytest.mark.parametrize(
    ("code", "headers", "body"),
    [
        (429, {"Retry-After": "125"}, ""),
        (
            403,
            {
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(int(time.time()) + 130),
            },
            "",
        ),
        (403, {}, "You have exceeded a secondary rate limit"),
        (503, {}, "Temporary outage"),
    ],
)
def test_missing_metadata_does_not_block_source(code, headers, body):
    calls = []

    def respond(request):
        assert "authorization" not in request.headers
        calls.append(request.url.host)
        if request.url.host == "github.com":
            return head()
        if request.url.host == "api.github.com":
            return httpx.Response(code, headers=headers, text=body)
        assert str(request.url) == f"https://codeload.github.com/demo/example/zip/{SHA}"
        return archive()

    d = run(respond)
    assert d["sha"] == SHA and d["branch"] == "release/live" and d["stars"] is None
    assert d["files"] == {"main.py": f"# {SHA}\nprint('public')\n"}
    assert not d["cached"]
    assert run(respond)["cached"]
    assert calls == [
        "github.com",
        "api.github.com",
        "codeload.github.com",
        "github.com",
    ]
    if code != 503:
        assert github._rest_after > time.time() + (100 if headers else 50)


def test_cache_never_skips_public_check_or_mixes_revisions():
    current = SHA

    def respond(request):
        if request.url.host == "github.com":
            return head(current)
        if request.url.host == "api.github.com":
            return httpx.Response(429, headers={"Retry-After": "120"})
        return archive(current, name=request.url.path.split("/")[2])

    first = run(respond)
    current = "b" * 40
    second = run(respond)
    assert not second["cached"] and first["files"] != second["files"]
    assert not run(respond, URL + "2")["cached"]
    with pytest.raises(github.Problem):
        run(lambda r: httpx.Response(404))


def test_cooldown_skips_rest_until_reset(monkeypatch):
    start = now = 1_700_000_000
    monkeypatch.setattr(github.time, "time", lambda: now)
    api_calls = []

    def respond(request):
        if request.url.host == "github.com":
            return head()
        if request.url.host == "api.github.com":
            api_calls.append(now)
            return httpx.Response(429, headers={"Retry-After": "120"})
        return archive(name=request.url.path.split("/")[2])

    for n in range(7):
        run(respond, URL + str(n))
    assert api_calls == [start]
    assert len(github._cache) == 5
    now += 121
    run(respond, URL + "8")
    assert api_calls == [start, start + 121]


@pytest.mark.parametrize("status", [403, 404, 451, 301])
def test_access_denial_is_not_quota(status):
    def respond(request):
        if request.url.host == "github.com":
            return head()
        assert request.url.host == "api.github.com"
        return httpx.Response(status)

    with pytest.raises(github.Problem):
        run(respond)
    assert github._rest_after == 0


def test_archive_mismatch_uses_tree_at_verified_commit():
    def respond(request):
        if request.url.host == "github.com":
            return head()
        if request.url.host == "codeload.github.com":
            return archive(comment="b" * 40)
        if request.url.host == "raw.githubusercontent.com":
            assert request.url.path.endswith("/" + SHA + "/readme.md")
            return httpx.Response(200, content=b"hello")
        if "/git/trees/" in request.url.path:
            assert request.url.path.endswith(SHA)
            return httpx.Response(
                200,
                json={
                    "truncated": False,
                    "tree": [{"path": "readme.md", "mode": "100644", "size": 5}],
                },
            )
        return httpx.Response(200, json={"private": False, "stargazers_count": 7})

    d = run(respond)
    assert d["files"] == {"readme.md": "hello"} and d["stars"] == 7


def test_oversize_archive_during_cooldown(monkeypatch):
    monkeypatch.setattr(github, "MAX_ZIP", 50)

    def respond(request):
        if request.url.host == "github.com":
            return head()
        if request.url.host == "api.github.com":
            return httpx.Response(429)
        return archive()

    with pytest.raises(github.Problem, match="resets in"):
        run(respond)
    assert not github._cache


def test_scope_separates_archive_cache():
    def respond(request):
        if request.url.host == "github.com":
            return head()
        if request.url.host == "api.github.com":
            return httpx.Response(429)
        return archive()

    transport = httpx.MockTransport(respond)
    assert not run(respond)["cached"]
    assert not github.ingest(URL, lambda _: None, transport, scope="main.py")["cached"]
    assert github.ingest(URL, lambda _: None, transport, scope="main.py")["cached"]
    with pytest.raises(github.Problem, match="No readable"):
        github.ingest(URL, lambda _: None, transport, scope="link.py")
