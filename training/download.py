"""Download only the selected public archives, requiring the published hashes."""

import hashlib
import json
import sys
import time
from pathlib import Path

import httpx

ROOT = "https://huggingface.co/datasets/yadavsaurabh/indian-railways-runs/resolve"
REVISION = "d131017ee61b65681a1908025b93813169e8fb8f"


def download(folder):
    sources = json.loads(Path(__file__).with_name("sources.json").read_text())
    folder.mkdir(exist_ok=True, parents=True)
    with httpx.Client(follow_redirects=True, timeout=60) as client:
        for name, meta in sources.items():
            target = folder / name
            for attempt in range(4):
                try:
                    if target.exists():
                        data = target.read_bytes()
                    else:
                        response = client.get(f"{ROOT}/{REVISION}/trains/{name}")
                        response.raise_for_status()
                        data = response.content
                    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
                        raise ValueError(f"Checksum mismatch in {name}")
                    if not target.exists():
                        target.with_suffix(".part").write_bytes(data)
                        target.with_suffix(".part").replace(target)
                        time.sleep(0.4)
                    print(name, "verified")
                    break
                except httpx.HTTPError:
                    if attempt == 3:
                        raise
                    time.sleep(2**attempt)


if __name__ == "__main__":
    download(Path(sys.argv[1]))
