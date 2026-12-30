"""Fetch a pinned, data-only encoder into the project cache."""

from functools import lru_cache
from pathlib import Path

import httpx

DIR = Path(__file__).resolve().parents[1] / ".local" / "potion"
REV = "bf8b056651a2c21b8d2565580b8569da283cab23"


@lru_cache(maxsize=1)
def encoder():
    if not (DIR / "model.safetensors").exists():
        return None
    from model2vec import StaticModel

    return StaticModel.from_pretrained(str(DIR))


if __name__ == "__main__":
    DIR.mkdir(parents=True, exist_ok=True)
    for name in (
        "config.json",
        "tokenizer.json",
        "modules.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "model.safetensors",
    ):
        url = f"https://huggingface.co/minishlab/potion-base-8M/resolve/{REV}/{name}"
        data = (
            httpx.get(url, follow_redirects=True, timeout=60).raise_for_status().content
        )
        (DIR / name).write_bytes(data)
    print(encoder().encode(["local semantic search"]).shape)
