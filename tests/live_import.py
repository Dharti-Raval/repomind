"""Check repeated public imports and source alignment on a running instance."""

import os
import time

import httpx


def run(client, repo):
    started = time.monotonic()
    job = (
        client.post("/api/jobs", json={"url": "https://github.com/" + repo})
        .raise_for_status()
        .json()
    )
    path = "/api/jobs/" + job["id"]
    while time.monotonic() - started < 120:
        state = client.get(path).raise_for_status().json()
        if state["state"] == "error":
            raise AssertionError(state["status"])
        if state["state"] == "ready":
            d = state["result"]
            print(
                repo,
                d["source"],
                d["sha"],
                len(d["files"]),
                "cache",
                d["cached"],
                "metadata",
                d["stars"] is not None,
                round(time.monotonic() - started, 2),
                flush=True,
            )
            assert d["repo"].lower() == repo.lower()
            assert d["files"]
            if os.getenv("NO_REST"):
                assert d["stars"] is None and d["source"] == "GitHub archive"
            return path, d
        time.sleep(0.8)
    raise TimeoutError(repo)


if __name__ == "__main__":
    with httpx.Client(
        base_url=os.getenv("BASE_URL", "http://127.0.0.1:8765"), timeout=90
    ) as client:
        assert client.post("/api/jobs", json={"url": "invalid"}).status_code == 422
        repo = "pallets/itsdangerous"
        path, first = run(client, repo)
        repeat, second = run(client, repo)
        assert repeat != path
        if first["sha"] == second["sha"] and first["source"] == "GitHub archive":
            assert second["cached"] and second["files"] == first["files"]
        run(client, "psf/requests")
        answer = (
            client.post(
                repeat + "/ask", json={"question": "Where does Signer sign a value?"}
            )
            .raise_for_status()
            .json()
        )
        ref = answer["refs"][0]
        assert ref["sha"] == second["sha"] and ref["repo"] == repo
        assert ref["path"] == "src/itsdangerous/signer.py"
        raw = httpx.get(
            f"https://raw.githubusercontent.com/{repo}/{ref['sha']}/{ref['path']}",
            timeout=30,
        ).raise_for_status()
        assert ref["text"] == "\n".join(
            raw.content.decode("utf8").splitlines()[ref["start"] - 1 : ref["end"]]
        )
        print("Verified GitHub citation", ref["path"], ref["start"], ref["end"])
