"""Opt-in CPU inference. Model files never come from submitted repositories."""

import hashlib
from functools import lru_cache
from pathlib import Path
from threading import Lock

import httpx

NAME = "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
REPO = "Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF"
REV = "f86cb2c1fa58255f8052cc32aeede1b7482d4361"
DEST = Path(__file__).resolve().parents[1] / ".local" / NAME
lock = Lock()


@lru_cache(maxsize=1)
def model():
    from llama_cpp import Llama

    return Llama(
        model_path=str(DEST),
        n_ctx=4096,
        n_threads=4,
        verbose=False,
        chat_format="chatml",
    )


def generate(messages):
    with lock:
        return model().create_chat_completion(
            messages=messages, max_tokens=175, temperature=0, repeat_penalty=1.15
        )


if __name__ == "__main__":
    DEST.parent.mkdir(exist_ok=True)
    with httpx.Client(follow_redirects=True, timeout=90) as client:
        expected = "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046"
        temp = DEST.with_suffix(".part")
        with (
            client.stream(
                "GET", f"https://huggingface.co/{REPO}/resolve/{REV}/{NAME}"
            ) as response,
            temp.open("wb") as out,
        ):
            if response.status_code != 200:
                raise RuntimeError(f"Download failed ({response.status_code})")
            for part in response.iter_bytes(1024 * 1024):
                out.write(part)
        with temp.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != expected:
                raise ValueError("Invalid model checksum")
        temp.replace(DEST)
        print("Verified", NAME)
